"""Encrypted One-Time Self-Destructing Secret Vault for Project Handover Credentials.

Security guarantees (MP §9, §31.8):
- Plaintext passwords/credentials are NEVER stored in Project records, Handover Docs,
  system_events logs, or Firestore plaintext fields.
- Split-key authenticated encryption (Encrypt-then-MAC using HMAC-SHA256 + SHA-256 CTR):
  * Random 256-bit `unlock_key` is returned ONLY in the URL fragment (`#k=...`) once on creation.
  * Because `#k=...` is a URL fragment, browsers never transmit it in HTTP GET requests or server logs.
  * Firestore stores only ciphertext, salt, nonce, MAC tag, and non-sensitive metadata.
- Crawler/link-preview immune:
  * `GET /handover-secret/{id}` NEVER burns or reveals the secret (Zalo/Messenger/Gmail previews
    cannot accidentally consume the link).
  * Client must explicitly click "Mở xem 1 lần" to submit `POST /handover-secret/{id}/reveal`
    with `unlock_key` from `window.location.hash`.
- Atomic burn-on-first-read:
  * On first valid reveal, `ciphertext`, `mac`, `salt`, and `nonce` are permanently wiped from
    storage (leaving only a non-sensitive audit tombstone `{status: "consumed", consumed_at}`).
  * Unread secrets also auto-expire after `ttl_hours` (default 24h, max 72h) and can be revoked
    immediately by the Founder from the CRM.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field

from .engine import NotFoundError, PermissionDeniedError, StateConflictError
from .models import utc_now_iso
from .store import StateStore

REVEAL_RATE_LIMIT_MAX_FAILS = 8
REVEAL_RATE_LIMIT_WINDOW_SECONDS = 15 * 60


def _b64u_enc(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_dec(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def _derive_keys(server_pepper: bytes, salt: bytes, unlock_key: bytes) -> tuple[bytes, bytes]:
    master = hmac.new(server_pepper, salt, hashlib.sha256).digest()
    enc_key = hmac.new(master, unlock_key + b"|tkv-secret-enc-v1", hashlib.sha256).digest()
    mac_key = hmac.new(master, unlock_key + b"|tkv-secret-mac-v1", hashlib.sha256).digest()
    return enc_key, mac_key


def _ctr_xor(enc_key: bytes, nonce: bytes, data: bytes) -> bytes:
    out = bytearray(len(data))
    offset = 0
    counter = 0
    while offset < len(data):
        ks = hmac.new(enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        chunk = data[offset : offset + len(ks)]
        for i, b in enumerate(chunk):
            out[offset + i] = b ^ ks[i]
        offset += len(chunk)
        counter += 1
    return bytes(out)


def encrypt_secret_payload(payload: dict[str, Any], server_pepper: bytes) -> tuple[dict[str, str], str]:
    """Encrypt JSON payload with a fresh 256-bit unlock_key; returns (stored_crypto_dict, unlock_key_str)."""
    unlock_key_bytes = secrets.token_bytes(32)
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(server_pepper, salt, unlock_key_bytes)
    plaintext = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ciphertext = _ctr_xor(enc_key, nonce, plaintext)
    mac = hmac.new(mac_key, b"tkv-secret-v1|" + salt + nonce + ciphertext, hashlib.sha256).digest()
    return (
        {
            "alg": "tkv-hmac-sha256-ctr-v1",
            "salt": _b64u_enc(salt),
            "nonce": _b64u_enc(nonce),
            "ciphertext": _b64u_enc(ciphertext),
            "mac": _b64u_enc(mac),
        },
        _b64u_enc(unlock_key_bytes),
    )


def decrypt_secret_payload(crypto_dict: dict[str, Any], unlock_key_str: str, server_pepper: bytes) -> dict[str, Any]:
    """Verify MAC in constant time and decrypt payload; raises ValueError on invalid key or tamper."""
    if not unlock_key_str or not crypto_dict.get("ciphertext"):
        raise ValueError("Thiếu khóa giải mã hợp lệ.")
    try:
        unlock_key_bytes = _b64u_dec(unlock_key_str.strip())
        salt = _b64u_dec(str(crypto_dict["salt"]))
        nonce = _b64u_dec(str(crypto_dict["nonce"]))
        ciphertext = _b64u_dec(str(crypto_dict["ciphertext"]))
        stored_mac = _b64u_dec(str(crypto_dict["mac"]))
    except Exception as exc:
        raise ValueError("Khóa giải mã không đúng định dạng.") from exc

    enc_key, mac_key = _derive_keys(server_pepper, salt, unlock_key_bytes)
    expected_mac = hmac.new(mac_key, b"tkv-secret-v1|" + salt + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(expected_mac, stored_mac):
        raise ValueError("Khóa giải mã không khớp hoặc đường dẫn bị thiếu phần sau dấu #.")

    plaintext = _ctr_xor(enc_key, nonce, ciphertext)
    data = json.loads(plaintext.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu giải mã không hợp lệ.")
    return data


class HandoverSecretCreateRequest(BaseModel):
    admin_login_url: str = Field(default="", max_length=500)
    admin_username: str = Field(default="", max_length=200)
    admin_password: str = Field(default="", max_length=300)
    hosting_credentials: str = Field(default="", max_length=2000)
    domain_credentials: str = Field(default="", max_length=2000)
    extra_notes: str = Field(default="", max_length=2000)
    ttl_hours: int = Field(default=24, ge=1, le=72)


class HandoverSecretRevealRequest(BaseModel):
    unlock_key: str = Field(min_length=16, max_length=256)


class HandoverSecretService:
    def __init__(self, store: StateStore, server_pepper: str | None = None) -> None:
        self.store = store
        raw_pepper = (server_pepper or "").strip()
        if not raw_pepper:
            # Deterministic fallback for local auth_mode=off tests; production always injects TKV_SIGNING_SECRET
            raw_pepper = "tkv-local-dev-handover-vault-pepper-only"
        self._pepper = raw_pepper.encode("utf-8")
        self._failed_attempts: dict[str, deque[float]] = defaultdict(deque)

    def _ip_bucket_key(self, client_ip: str) -> str:
        return hashlib.sha256(f"secret_reveal:{client_ip}".encode("utf-8")).hexdigest()[:16]

    def _load_persisted_failures(self, client_ip: str, now: float) -> list[float]:
        doc = self.store.get_security_config("rate_limits_secret_reveal") or {}
        raw = doc.get(self._ip_bucket_key(client_ip))
        if not isinstance(raw, list):
            return []
        return [float(ts) for ts in raw if isinstance(ts, (int, float)) and (now - float(ts)) <= REVEAL_RATE_LIMIT_WINDOW_SECONDS]

    def _save_persisted_failures(self, client_ip: str, timestamps: list[float], now: float) -> None:
        doc = dict(self.store.get_security_config("rate_limits_secret_reveal") or {})
        cleaned: dict[str, list[float]] = {}
        for k, vals in doc.items():
            if not isinstance(vals, list):
                continue
            fresh = [float(t) for t in vals if isinstance(t, (int, float)) and (now - float(t)) <= REVEAL_RATE_LIMIT_WINDOW_SECONDS]
            if fresh:
                cleaned[k] = fresh[-20:]
        bk = self._ip_bucket_key(client_ip)
        if timestamps:
            cleaned[bk] = timestamps[-20:]
        else:
            cleaned.pop(bk, None)
        self.store.put_security_config("rate_limits_secret_reveal", cleaned)

    def _check_rate_limit(self, client_ip: str) -> tuple[bool, int]:
        now = time.time()
        q = self._failed_attempts[client_ip]
        while q and (now - q[0]) > REVEAL_RATE_LIMIT_WINDOW_SECONDS:
            q.popleft()
        persisted = self._load_persisted_failures(client_ip, now)
        merged = sorted(set([*q, *persisted]))
        merged = [t for t in merged if (now - t) <= REVEAL_RATE_LIMIT_WINDOW_SECONDS]
        if len(merged) >= REVEAL_RATE_LIMIT_MAX_FAILS:
            retry = max(1, int(REVEAL_RATE_LIMIT_WINDOW_SECONDS - (now - merged[0])))
            return False, retry
        return True, 0

    def _record_failure(self, client_ip: str) -> None:
        now = time.time()
        self._failed_attempts[client_ip].append(now)
        persisted = self._load_persisted_failures(client_ip, now)
        persisted.append(now)
        self._save_persisted_failures(client_ip, persisted, now)

    def _clear_failures(self, client_ip: str) -> None:
        had_mem = client_ip in self._failed_attempts
        self._failed_attempts.pop(client_ip, None)
        now = time.time()
        if had_mem or self._load_persisted_failures(client_ip, now):
            self._save_persisted_failures(client_ip, [], now)

    def _effective_status(self, doc: dict[str, Any]) -> str:
        status = str(doc.get("status") or "active")
        if status != "active":
            return status
        exp = _parse_iso(doc.get("expires_at"))
        if exp is not None and datetime.now(timezone.utc) >= exp:
            return "expired"
        return "active"

    def _sanitize_meta(self, doc: dict[str, Any]) -> dict[str, Any]:
        """Return safe non-secret metadata only (NEVER includes ciphertext/salt/nonce/mac)."""
        return {
            "id": doc.get("id"),
            "project_id": doc.get("project_id"),
            "domain": doc.get("domain"),
            "customer_name": doc.get("customer_name"),
            "implementation_type": doc.get("implementation_type", "wordpress"),
            "status": self._effective_status(doc),
            "ttl_hours": doc.get("ttl_hours", 24),
            "created_at": doc.get("created_at"),
            "expires_at": doc.get("expires_at"),
            "consumed_at": doc.get("consumed_at"),
            "revoked_at": doc.get("revoked_at"),
            "has_admin_password": bool(doc.get("has_admin_password")),
            "has_hosting_credentials": bool(doc.get("has_hosting_credentials")),
            "has_domain_credentials": bool(doc.get("has_domain_credentials")),
            "is_simulation": bool(doc.get("is_simulation")),
        }

    def create_secret(
        self,
        *,
        project_id: str,
        domain: str,
        customer_name: str,
        implementation_type: str,
        is_simulation: bool,
        req: HandoverSecretCreateRequest,
        actor: str = "founder",
    ) -> dict[str, Any]:
        payload = {
            "admin_login_url": req.admin_login_url.strip(),
            "admin_username": req.admin_username.strip(),
            "admin_password": req.admin_password.strip(),
            "hosting_credentials": req.hosting_credentials.strip(),
            "domain_credentials": req.domain_credentials.strip(),
            "extra_notes": req.extra_notes.strip(),
        }
        if not any(payload.values()):
            raise ValueError("Vui lòng nhập ít nhất 1 thông tin đăng nhập hoặc ghi chú bảo mật trước khi tạo link tự hủy.")

        crypto, unlock_key = encrypt_secret_payload(payload, self._pepper)
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        exp_iso = (now_dt + timedelta(hours=req.ttl_hours)).isoformat()
        secret_id = f"SEC-{secrets.token_hex(8)}"

        record: dict[str, Any] = {
            "id": secret_id,
            "project_id": project_id,
            "domain": domain,
            "customer_name": customer_name,
            "implementation_type": implementation_type,
            "is_simulation": bool(is_simulation),
            "status": "active",
            "ttl_hours": req.ttl_hours,
            "created_by": actor,
            "created_at": now_iso,
            "expires_at": exp_iso,
            "consumed_at": None,
            "revoked_at": None,
            "has_admin_password": bool(payload["admin_password"]),
            "has_hosting_credentials": bool(payload["hosting_credentials"]),
            "has_domain_credentials": bool(payload["domain_credentials"]),
            "crypto": crypto,
        }
        self.store.put_handover_secret(secret_id, record)
        self.store.append_event({
            "timestamp": now_iso,
            "type": "handover_secret.created",
            "severity": "info",
            "actor": actor,
            "target_ref": project_id,
            "details": f"secret_id={secret_id}, ttl_hours={req.ttl_hours}, sim={bool(is_simulation)}",
        })

        share_path = f"/handover-secret/{secret_id}#k={unlock_key}"
        return {
            "secret": self._sanitize_meta(record),
            "share_path": share_path,
            "secret_id": secret_id,
            "expires_at": exp_iso,
        }

    def list_for_project(self, project_id: str) -> list[dict[str, Any]]:
        docs = self.store.list_handover_secrets_for_project(project_id)
        metas = [self._sanitize_meta(d) for d in docs]
        return sorted(metas, key=lambda x: str(x.get("created_at") or ""), reverse=True)

    def group_all_by_project(self) -> dict[str, list[dict[str, Any]]]:
        """Batch group all handover secret summaries by project_id in 1 store read (no N+1)."""
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for doc in self.store.all_handover_secrets_summary():
            pid = str(doc.get("project_id") or "")
            if pid:
                grouped[pid].append(self._sanitize_meta(doc))
        for pid in grouped:
            grouped[pid].sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        return dict(grouped)

    def get_public_status(self, secret_id: str) -> dict[str, Any]:
        doc = self.store.get_handover_secret(secret_id)
        if not doc:
            raise NotFoundError("Đường dẫn bảo mật không tồn tại hoặc đã bị xóa vĩnh viễn.")
        meta = self._sanitize_meta(doc)
        # If expired, opportunistically scrub ciphertext so expired secrets never linger
        if meta["status"] == "expired" and doc.get("crypto"):
            doc["status"] = "expired"
            doc["crypto"] = None
            self.store.put_handover_secret(secret_id, doc)
        return {
            "id": meta["id"],
            "domain": meta["domain"],
            "customer_name": (meta["customer_name"] or "").replace("[SIMULATION]", "").strip(),
            "implementation_type": meta["implementation_type"],
            "status": meta["status"],
            "expires_at": meta["expires_at"],
            "consumed_at": meta["consumed_at"],
            "is_simulation": meta["is_simulation"],
        }

    def reveal_once(self, secret_id: str, unlock_key: str, *, client_ip: str = "unknown") -> dict[str, Any]:
        allowed, retry_after = self._check_rate_limit(client_ip)
        if not allowed:
            mins = max(1, (retry_after + 59) // 60)
            raise PermissionDeniedError(
                f"Thử mở khóa sai quá nhiều lần. Vui lòng thử lại sau khoảng {mins} phút."
            )

        now_iso = utc_now_iso()

        def _verify_and_decrypt(doc: dict[str, Any]) -> dict[str, Any]:
            eff = self._effective_status(doc)
            if eff == "consumed":
                raise StateConflictError(
                    "Đường dẫn bảo mật này đã được mở xem 1 lần và tự hủy vĩnh viễn trước đó."
                )
            if eff == "revoked":
                raise StateConflictError(
                    "Đường dẫn bảo mật này đã được THIETKEVIP thu hồi."
                )
            if eff == "expired":
                raise StateConflictError(
                    "Đường dẫn bảo mật này đã hết hạn tự hủy. Vui lòng liên hệ THIETKEVIP để cấp đường dẫn mới."
                )
            crypto = doc.get("crypto")
            if not isinstance(crypto, dict):
                raise StateConflictError("Dữ liệu mã hóa đã được xóa vĩnh viễn.")
            try:
                return decrypt_secret_payload(crypto, unlock_key, self._pepper)
            except ValueError as exc:
                self._record_failure(client_ip)
                raise PermissionDeniedError(str(exc)) from exc

        result = self.store.consume_handover_secret(secret_id, now_iso=now_iso, decrypt_fn=_verify_and_decrypt)
        if result is None:
            self._record_failure(client_ip)
            raise NotFoundError("Đường dẫn bảo mật không tồn tại hoặc đã bị xóa vĩnh viễn.")

        doc_meta, plaintext = result
        self._clear_failures(client_ip)
        self.store.append_event({
            "timestamp": now_iso,
            "type": "handover_secret.revealed",
            "severity": "info",
            "actor": "client",
            "target_ref": str(doc_meta.get("project_id") or secret_id),
            "details": f"secret_id={secret_id} revealed once & permanently wiped (ip={client_ip})",
        })
        return {
            "id": secret_id,
            "domain": doc_meta.get("domain"),
            "customer_name": (doc_meta.get("customer_name") or "").replace("[SIMULATION]", "").strip(),
            "implementation_type": doc_meta.get("implementation_type", "wordpress"),
            "is_simulation": bool(doc_meta.get("is_simulation")),
            "consumed_at": now_iso,
            "credentials": plaintext,
        }

    def revoke_secret(self, project_id: str, secret_id: str, *, actor: str = "founder") -> dict[str, Any]:
        doc = self.store.get_handover_secret(secret_id)
        if not doc or doc.get("project_id") != project_id:
            raise NotFoundError(f"Không tìm thấy đường dẫn bảo mật '{secret_id}' của dự án {project_id}.")
        eff = self._effective_status(doc)
        if eff == "consumed":
            raise StateConflictError("Đường dẫn này đã được khách mở xem và tự hủy rồi.")
        now_iso = utc_now_iso()
        doc["status"] = "revoked"
        doc["revoked_at"] = now_iso
        doc["crypto"] = None
        self.store.put_handover_secret(secret_id, doc)
        self.store.append_event({
            "timestamp": now_iso,
            "type": "handover_secret.revoked",
            "severity": "info",
            "actor": actor,
            "target_ref": project_id,
            "details": f"secret_id={secret_id} revoked and ciphertext wiped",
        })
        return self._sanitize_meta(doc)
