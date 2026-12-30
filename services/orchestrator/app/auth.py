"""Fail-closed Founder Authentication & Session Security for THIETKEVIP CRM.

Activation:
- `TKV_AUTH_MODE=app_auth` enables strict fail-closed authentication across all UI & API routes.
- Default (`off` / unset) keeps local unit tests fast without requiring cookies unless explicitly tested.

Security properties:
- Passwords hashed with PBKDF2-HMAC-SHA256 (310,000 iterations, random 128-bit salt).
- Stateless HMAC-SHA256 signed `HttpOnly; SameSite=Lax` session cookie (`Secure` on HTTPS),
  bound to `session_epoch` stored in Firestore `security_config/founder_auth` for instant revocation.
- Only emails in `TKV_FOUNDER_EMAILS` (default: `vanhoai@gmail.com`) can authenticate.
- First-time password setup (`POST /auth/setup-password`) permanently locks itself (`403`)
  the moment a password hash is stored.
- Per-IP sliding-window brute-force rate limiting (5 failed attempts / 15 minutes -> 429).
- CSRF Origin/Referer host verification on cookie-authenticated state-changing requests.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict, deque
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from .models import utc_now_iso
from .store import StateStore

SESSION_COOKIE_NAME = "tkv_session"
SECURITY_DOC_ID = "founder_auth"
PBKDF2_ITERATIONS = 310_000
DEFAULT_TTL_SECONDS = 12 * 3600       # 12 hours
REMEMBER_TTL_SECONDS = 7 * 24 * 3600  # 7 days
RATE_LIMIT_MAX_FAILS = 5
RATE_LIMIT_WINDOW_SECONDS = 15 * 60   # 15 minutes


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_s, salt_hex, dk_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        if iterations < 100_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def validate_password_strength(password: str) -> str | None:
    if not password or len(password) < 10:
        return "Mật khẩu quản trị cần tối thiểu 10 ký tự."
    if len(password) > 128:
        return "Mật khẩu không được vượt quá 128 ký tự."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        return "Mật khẩu cần có ít nhất 1 chữ cái và 1 chữ số."
    return None


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = True


class SetupPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)


class FounderAuthManager:
    def __init__(
        self,
        store: StateStore,
        *,
        auth_mode: str | None = None,
        allowed_emails: str | None = None,
        signing_secret: str | None = None,
        founder_api_key: str | None = None,
        env_password_hash: str | None = None,
        scheduler_service_accounts: str | None = None,
        scheduler_oidc_audience: str | None = None,
        oidc_verifier: Any | None = None,
    ) -> None:
        self.store = store
        raw_mode = auth_mode if auth_mode is not None else os.getenv("TKV_AUTH_MODE", "off")
        self.mode = raw_mode.strip().lower()
        self.enabled = self.mode == "app_auth"

        raw_emails = allowed_emails if allowed_emails is not None else os.getenv("TKV_FOUNDER_EMAILS", "vanhoai@gmail.com")
        self.allowed_emails = frozenset(
            e.strip().lower() for e in raw_emails.split(",") if e.strip()
        ) or frozenset({"vanhoai@gmail.com"})

        raw_sched_sas = (
            scheduler_service_accounts
            if scheduler_service_accounts is not None
            else os.getenv("TKV_SCHEDULER_SA_EMAILS", "sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com")
        )
        self.allowed_scheduler_sas = frozenset(
            e.strip().lower() for e in raw_sched_sas.split(",") if e.strip()
        )
        self.scheduler_oidc_audience = (
            scheduler_oidc_audience
            if scheduler_oidc_audience is not None
            else os.getenv("TKV_SCHEDULER_OIDC_AUDIENCE", "https://tkv-orchestrator-493249363486.asia-southeast1.run.app")
        ).strip().rstrip("/")
        self._oidc_verifier = oidc_verifier

        self._signing_secret = (signing_secret if signing_secret is not None else os.getenv("TKV_SIGNING_SECRET", "")).strip()
        self._founder_api_key = (founder_api_key if founder_api_key is not None else os.getenv("TKV_FOUNDER_API_KEY", "")).strip()
        self._env_password_hash = (env_password_hash if env_password_hash is not None else os.getenv("TKV_FOUNDER_PASSWORD_HASH", "")).strip()

        if self.enabled and len(self._signing_secret) < 16:
            raise RuntimeError("TKV_SIGNING_SECRET (>= 16 chars) is mandatory when TKV_AUTH_MODE=app_auth")

        self._failed_attempts: dict[str, deque[float]] = defaultdict(deque)

    def _get_config(self) -> dict[str, Any]:
        return self.store.get_security_config(SECURITY_DOC_ID) or {}

    def is_password_configured(self) -> bool:
        cfg = self._get_config()
        return bool(cfg.get("password_hash") or self._env_password_hash)

    def _current_password_hash(self) -> str:
        cfg = self._get_config()
        return str(cfg.get("password_hash") or self._env_password_hash or "")

    def _current_session_epoch(self) -> int:
        cfg = self._get_config()
        try:
            return int(cfg.get("session_epoch") or 1)
        except (TypeError, ValueError):
            return 1

    def is_allowed_email(self, email: str) -> bool:
        return (email or "").strip().lower() in self.allowed_emails

    def _ip_bucket_key(self, client_ip: str) -> str:
        return hashlib.sha256(f"login:{client_ip}".encode("utf-8")).hexdigest()[:16]

    def _load_persisted_failures(self, client_ip: str, now: float) -> list[float]:
        doc = self.store.get_security_config("rate_limits_login") or {}
        raw = doc.get(self._ip_bucket_key(client_ip))
        if not isinstance(raw, list):
            return []
        return [float(ts) for ts in raw if isinstance(ts, (int, float)) and (now - float(ts)) <= RATE_LIMIT_WINDOW_SECONDS]

    def _save_persisted_failures(self, client_ip: str, timestamps: list[float], now: float) -> None:
        doc = dict(self.store.get_security_config("rate_limits_login") or {})
        # Prune stale keys opportunistically so doc stays tiny (< 5 KB)
        cleaned: dict[str, list[float]] = {}
        for k, vals in doc.items():
            if not isinstance(vals, list):
                continue
            fresh = [float(t) for t in vals if isinstance(t, (int, float)) and (now - float(t)) <= RATE_LIMIT_WINDOW_SECONDS]
            if fresh:
                cleaned[k] = fresh[-20:]
        bk = self._ip_bucket_key(client_ip)
        if timestamps:
            cleaned[bk] = timestamps[-20:]
        else:
            cleaned.pop(bk, None)
        self.store.put_security_config("rate_limits_login", cleaned)

    def check_rate_limit(self, client_ip: str) -> tuple[bool, int]:
        now = time.time()
        q = self._failed_attempts[client_ip]
        while q and (now - q[0]) > RATE_LIMIT_WINDOW_SECONDS:
            q.popleft()
        persisted = self._load_persisted_failures(client_ip, now)
        merged = sorted(set([*q, *persisted]))
        merged = [t for t in merged if (now - t) <= RATE_LIMIT_WINDOW_SECONDS]
        if len(merged) >= RATE_LIMIT_MAX_FAILS:
            retry_after = max(1, int(RATE_LIMIT_WINDOW_SECONDS - (now - merged[0])))
            return False, retry_after
        return True, 0

    def record_login_failure(self, client_ip: str) -> None:
        now = time.time()
        self._failed_attempts[client_ip].append(now)
        persisted = self._load_persisted_failures(client_ip, now)
        persisted.append(now)
        self._save_persisted_failures(client_ip, persisted, now)

    def clear_login_failures(self, client_ip: str) -> None:
        had_mem = client_ip in self._failed_attempts
        self._failed_attempts.pop(client_ip, None)
        now = time.time()
        if had_mem or self._load_persisted_failures(client_ip, now):
            self._save_persisted_failures(client_ip, [], now)

    def setup_initial_password(self, email: str, password: str, confirm_password: str) -> dict[str, Any]:
        if self.is_password_configured():
            raise PermissionError("Mật khẩu quản trị đã được thiết lập trước đó. Vui lòng đăng nhập bình thường.")
        norm_email = (email or "").strip().lower()
        if not self.is_allowed_email(norm_email):
            raise PermissionError("Email này không nằm trong danh sách Giám đốc được phép thiết lập hệ thống.")
        if password != confirm_password:
            raise ValueError("Mật khẩu xác nhận không khớp.")
        err = validate_password_strength(password)
        if err:
            raise ValueError(err)

        now = utc_now_iso()
        cfg = {
            "email": norm_email,
            "password_hash": hash_password(password),
            "session_epoch": 1,
            "initialized_at": now,
            "updated_at": now,
        }
        self.store.put_security_config(SECURITY_DOC_ID, cfg)
        self.store.append_event({
            "timestamp": now,
            "type": "auth.password_initialized",
            "severity": "high",
            "actor": "founder",
            "target_ref": SECURITY_DOC_ID,
            "details": f"Founder initial admin password configured for {norm_email}",
        })
        return {"email": norm_email, "session_epoch": 1}

    def authenticate_credentials(self, email: str, password: str, client_ip: str) -> tuple[bool, str, int]:
        allowed, retry_after = self.check_rate_limit(client_ip)
        if not allowed:
            mins = max(1, (retry_after + 59) // 60)
            return False, f"Bạn nhập sai quá {RATE_LIMIT_MAX_FAILS} lần. Vui lòng thử lại sau khoảng {mins} phút.", 429

        norm_email = (email or "").strip().lower()
        stored_hash = self._current_password_hash()
        if not stored_hash:
            return False, "Chưa thiết lập mật khẩu quản trị lần đầu. Vui lòng thiết lập mật khẩu trước khi đăng nhập.", 403

        ok = self.is_allowed_email(norm_email) and verify_password(password, stored_hash)
        if not ok:
            self.record_login_failure(client_ip)
            self.store.append_event({
                "timestamp": utc_now_iso(),
                "type": "auth.login_failed",
                "severity": "high",
                "actor": "anonymous",
                "target_ref": norm_email or "unknown",
                "details": f"Invalid credentials from ip={client_ip}",
            })
            return False, "Email hoặc mật khẩu quản trị không đúng.", 401

        self.clear_login_failures(client_ip)
        self.store.append_event({
            "timestamp": utc_now_iso(),
            "type": "auth.login_success",
            "severity": "info",
            "actor": "founder",
            "target_ref": norm_email,
            "details": f"Founder signed in via web session (ip={client_ip})",
        })
        return True, norm_email, 200

    def change_password(self, email: str, current_password: str, new_password: str, confirm_password: str) -> int:
        stored_hash = self._current_password_hash()
        if not stored_hash or not verify_password(current_password, stored_hash):
            raise PermissionError("Mật khẩu hiện tại không đúng.")
        if new_password != confirm_password:
            raise ValueError("Mật khẩu mới và xác nhận mật khẩu không khớp.")
        if new_password == current_password:
            raise ValueError("Mật khẩu mới cần khác mật khẩu hiện tại.")
        err = validate_password_strength(new_password)
        if err:
            raise ValueError(err)

        cfg = self._get_config()
        new_epoch = self._current_session_epoch() + 1
        now = utc_now_iso()
        cfg.update({
            "email": email,
            "password_hash": hash_password(new_password),
            "session_epoch": new_epoch,
            "updated_at": now,
        })
        cfg.setdefault("initialized_at", now)
        self.store.put_security_config(SECURITY_DOC_ID, cfg)
        self.store.append_event({
            "timestamp": now,
            "type": "auth.password_changed",
            "severity": "high",
            "actor": "founder",
            "target_ref": email,
            "details": f"Founder rotated admin password; session_epoch={new_epoch} (all older sessions revoked)",
        })
        return new_epoch

    def sign_session(self, email: str, ttl_seconds: int = DEFAULT_TTL_SECONDS, epoch: int | None = None) -> str:
        now = int(time.time())
        payload = {
            "sub": email.strip().lower(),
            "iat": now,
            "exp": now + int(ttl_seconds),
            "epoch": epoch if epoch is not None else self._current_session_epoch(),
            "nonce": secrets.token_hex(8),
        }
        body = _b64u_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        sig = hmac.new(self._signing_secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
        return f"{body}.{_b64u_encode(sig)}"

    def verify_session(self, token: str | None) -> dict[str, Any] | None:
        if not token or "." not in token or not self._signing_secret:
            return None
        try:
            body, sig_b64 = token.split(".", 1)
            expected_sig = hmac.new(self._signing_secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
            actual_sig = _b64u_decode(sig_b64)
            if not hmac.compare_digest(expected_sig, actual_sig):
                return None
            payload = json.loads(_b64u_decode(body).decode("utf-8"))
            if not isinstance(payload, dict):
                return None
            if int(payload.get("exp", 0)) <= int(time.time()):
                return None
            sub = str(payload.get("sub") or "").strip().lower()
            if not self.is_allowed_email(sub):
                return None
            if int(payload.get("epoch", 0)) != self._current_session_epoch():
                return None
            return payload
        except Exception:
            return None

    def verify_api_key(self, candidate: str | None) -> bool:
        if not candidate or not self._founder_api_key:
            return False
        return hmac.compare_digest(candidate.strip().encode("utf-8"), self._founder_api_key.encode("utf-8"))

    def verify_scheduler_oidc(self, auth_header: str | None) -> str | None:
        """Verify a Google-signed Cloud Scheduler OIDC Bearer token; returns SA email or None."""
        if not auth_header or not self.allowed_scheduler_sas or not self.scheduler_oidc_audience:
            return None
        parts = auth_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            return None
        token = parts[1].strip()
        try:
            if self._oidc_verifier is not None:
                claims = self._oidc_verifier(token, self.scheduler_oidc_audience)
            else:
                from google.auth.transport import requests as google_requests
                from google.oauth2 import id_token

                claims = id_token.verify_oauth2_token(
                    token,
                    google_requests.Request(),
                    audience=self.scheduler_oidc_audience,
                )
            if not isinstance(claims, dict):
                return None
            iss = str(claims.get("iss") or "")
            if iss not in ("https://accounts.google.com", "accounts.google.com"):
                return None
            if claims.get("email_verified") is not True:
                return None
            email = str(claims.get("email") or "").strip().lower()
            if email not in self.allowed_scheduler_sas:
                return None
            return email
        except Exception:
            return None


def is_local_proxy_origin(origin_header: str | None, referer_header: str | None = None) -> bool:
    """Detect browser requests coming through local `gcloud run services proxy` (127.0.0.1 / localhost)."""
    source = (origin_header or referer_header or "").strip()
    if not source:
        return False
    parsed = urlparse(source)
    return parsed.scheme == "http" and (parsed.hostname or "").lower() in ("127.0.0.1", "localhost")


def is_same_origin_request(
    origin_header: str | None,
    referer_header: str | None,
    expected_host: str | None,
    extra_allowed_hosts: tuple[str, ...] = (),
) -> bool:
    """Validate Origin/Referer host against request Host (plus local gcloud proxy & configured public origin)."""
    source = (origin_header or referer_header or "").strip()
    if not source:
        # Non-browser or same-origin callers without Origin/Referer rely on SameSite=Lax + JSON content-type
        return True
    parsed = urlparse(source)
    if not parsed.netloc:
        return False
    if is_local_proxy_origin(source):
        return True
    allowed = {h.strip().lower() for h in (expected_host or "", *extra_allowed_hosts) if h and h.strip()}
    if not allowed:
        return False
    return parsed.netloc.lower() in allowed
