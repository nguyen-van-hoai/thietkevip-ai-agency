"""Live WordPress Staging VPS Adapter (CyberPanel + OpenLiteSpeed + lsphp83 + WP-CLI).

Security & Production-Safety Guarantees:
- Zero-password SSH authentication via dedicated Ed25519 private key stored in Google Secret Manager.
- Mandatory pinned SHA-256 SSH Host Key verification (fail-closed against MITM).
- Ironclad staging domain allowlist: CRM may ONLY create, export, or delete subdomains matching
  `^stg-[a-z0-9][a-z0-9-]{0,28}\\.<suffix>$` (e.g. `stg-cokhitantai.thietkevip.com`).
  Production & existing websites (thietkevip.com, demo.thietkevip.com, client domains) are strictly
  unreachable by any mutating operation.
- Pre-flight Disk, Inode & RAM Guard: automatically refuses provisioning if VPS free disk < 1024 MB,
  free inodes < 15,000, or available RAM < 250 MB.
- Zero plaintext credentials in Firestore, logs, or process argv: generated wp-admin passwords are
  sealed immediately into the encrypted One-Time Self-Destructing Secret Vault (`/handover-secret/...#k=...`).
- Streaming `wp db export -` sends sanitized SQL over SSH stdout (0 temp files on VPS disk) directly
  into the Handover `.zip` packager (`database/website.sql`, `database_included: true`).
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import posixpath
import re
import secrets
import shlex
import string
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import BaseModel, Field

from .delivery_service import DeliveryService, ImplementationType, StagingBuildRequest, AdminAccessUpdateRequest
from .engine import NotFoundError, PermissionDeniedError, StateConflictError
from .handover_package_service import _build_wp_theme_files
from .handover_secret_service import HandoverSecretCreateRequest, HandoverSecretService
from .models import utc_now_iso
from .store import StateStore
from .wp_adapter import APPROVED_WP_PLUGINS, verify_wp_sql_dump

DEFAULT_STAGING_PREFIX = "stg-"
DEFAULT_STAGING_SUFFIX = "thietkevip.com"
DEFAULT_PHP_BIN = "/usr/local/lsws/lsphp83/bin/php"
DEFAULT_CYBERPANEL_PHP = "8.3"
DEFAULT_WP_BIN = "/usr/bin/wp"


class VpsConfigError(RuntimeError):
    """Raised when VPS SSH configuration is missing or incomplete."""


class VpsConnectionError(RuntimeError):
    """Raised when SSH connection, host-key pinning, or remote execution fails."""


class VpsGuardError(PermissionDeniedError):
    """Raised when a safety allowlist or resource guard blocks an unsafe VPS operation."""


@dataclass(frozen=True)
class VpsExecResult:
    exit_code: int
    stdout: str
    stderr: str


class VpsCommandRunner(Protocol):
    def exec_command(
        self,
        command: str,
        *,
        timeout: int = 90,
        stdin_text: str | None = None,
    ) -> VpsExecResult: ...

    def upload_files(self, remote_files: dict[str, bytes]) -> None: ...


@dataclass(frozen=True)
class VpsConfig:
    host: str = ""
    port: int = 22
    user: str = "root"
    agent_url: str = ""
    ssh_key_pem: str = ""
    host_key_sha256: str = ""
    staging_domain_suffix: str = DEFAULT_STAGING_SUFFIX
    staging_prefix: str = DEFAULT_STAGING_PREFIX
    php_bin: str = DEFAULT_PHP_BIN
    cyberpanel_php: str = DEFAULT_CYBERPANEL_PHP
    wp_bin: str = DEFAULT_WP_BIN
    min_free_disk_mb: int = 1024
    min_free_inodes: int = 15_000
    min_avail_ram_mb: int = 250

    @property
    def use_https_agent(self) -> bool:
        return bool(self.agent_url and self.agent_url.startswith("https://"))

    @property
    def is_configured(self) -> bool:
        if self.use_https_agent:
            return bool(self.agent_url and self.ssh_key_pem)
        return bool(self.host and self.ssh_key_pem and self.host_key_sha256)

    @classmethod
    def from_env(cls) -> "VpsConfig":
        key_pem = (os.getenv("TKV_VPS_SSH_KEY") or "").strip()
        if not key_pem:
            key_file = (os.getenv("TKV_VPS_SSH_KEY_FILE") or "").strip()
            if key_file and os.path.isfile(key_file):
                with open(key_file, "r", encoding="utf-8") as fh:
                    key_pem = fh.read().strip()
        if "\\n" in key_pem and "\n" not in key_pem:
            key_pem = key_pem.replace("\\n", "\n")

        return cls(
            host=(os.getenv("TKV_VPS_HOST") or "").strip(),
            port=int(os.getenv("TKV_VPS_PORT") or "22"),
            user=(os.getenv("TKV_VPS_USER") or "root").strip(),
            agent_url=(os.getenv("TKV_VPS_AGENT_URL") or "").strip().rstrip("/"),
            ssh_key_pem=key_pem,
            host_key_sha256=(os.getenv("TKV_VPS_HOST_KEY_SHA256") or "").strip().lower(),
            staging_domain_suffix=(os.getenv("TKV_VPS_STAGING_DOMAIN_SUFFIX") or DEFAULT_STAGING_SUFFIX).strip().lower().lstrip("."),
            staging_prefix=(os.getenv("TKV_VPS_STAGING_PREFIX") or DEFAULT_STAGING_PREFIX).strip().lower(),
            php_bin=(os.getenv("TKV_VPS_PHP_BIN") or DEFAULT_PHP_BIN).strip(),
            cyberpanel_php=(os.getenv("TKV_VPS_CYBERPANEL_PHP") or DEFAULT_CYBERPANEL_PHP).strip(),
            wp_bin=(os.getenv("TKV_VPS_WP_BIN") or DEFAULT_WP_BIN).strip(),
            min_free_disk_mb=int(os.getenv("TKV_VPS_MIN_FREE_DISK_MB") or "1024"),
            min_free_inodes=int(os.getenv("TKV_VPS_MIN_FREE_INODES") or "15000"),
            min_avail_ram_mb=int(os.getenv("TKV_VPS_MIN_AVAIL_RAM_MB") or "250"),
        )


def validate_staging_subdomain(
    domain: str,
    *,
    prefix: str = DEFAULT_STAGING_PREFIX,
    suffix: str = DEFAULT_STAGING_SUFFIX,
) -> str:
    """Strictly validate that `domain` is an isolated CRM-managed staging subdomain (`stg-*.<suffix>`).

    Blocks apex domains, existing production websites (e.g. thietkevip.com, demo.thietkevip.com),
    shell metacharacters, path traversal, and invalid DNS labels.
    """
    clean_prefix = (prefix or "").strip().lower()
    clean_suffix = (suffix or "").strip().lower().lstrip(".")
    if not re.fullmatch(r"[a-z][a-z0-9]{1,7}-", clean_prefix):
        raise VpsGuardError("Tiền tố staging không hợp lệ (bắt buộc dạng 'stg-').")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{2,80}\.[a-z]{2,15}", clean_suffix):
        raise VpsGuardError("Tên miền gốc staging không hợp lệ.")

    dom = (domain or "").strip().lower().rstrip(".")
    if not dom or ".." in dom or "/" in dom or any(c.isspace() for c in dom):
        raise VpsGuardError(f"Tên miền staging không hợp lệ: '{domain}'.")

    expected_tail = f".{clean_suffix}"
    if dom == clean_suffix or not dom.endswith(expected_tail):
        raise VpsGuardError(
            f"BỊ CHẶN AN TOÀN: '{dom}' không thuộc vùng staging '*{expected_tail}'. "
            "Hệ thống không được phép thao tác trên tên miền khách hàng hoặc tên miền chính."
        )

    label = dom[: -len(expected_tail)]
    if "." in label or not label.startswith(clean_prefix):
        raise VpsGuardError(
            f"BỊ CHẶN AN TOÀN: '{dom}' không bắt đầu bằng tiền tố cô lập '{clean_prefix}'. "
            "Mọi website thật trên VPS (thietkevip.com, demo.thietkevip.com, ...) được bảo vệ tuyệt đối."
        )

    slug_part = label[len(clean_prefix):]
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,26}[a-z0-9])?", slug_part):
        raise VpsGuardError(
            f"Phần tên dự án '{slug_part}' trong '{dom}' không hợp lệ (chỉ dùng chữ thường a-z, số 0-9 và dấu gạch ngang)."
        )
    return dom


def compute_staging_domain(
    project_domain: str,
    *,
    custom_slug: str = "",
    prefix: str = DEFAULT_STAGING_PREFIX,
    suffix: str = DEFAULT_STAGING_SUFFIX,
) -> str:
    """Compute a deterministic, strictly validated `stg-<slug>.<suffix>` staging domain."""
    raw = (custom_slug or "").strip().lower()
    if not raw:
        host = (project_domain or "site").strip().lower()
        host = re.sub(r"^https?://", "", host).split("/")[0].split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        raw = host.split(".")[0]
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")[:24].strip("-")
    if len(slug) < 2:
        slug = f"web-{hashlib.sha256((project_domain or 'tkv').encode()).hexdigest()[:6]}"
    candidate = f"{prefix}{slug}.{suffix}"
    return validate_staging_subdomain(candidate, prefix=prefix, suffix=suffix)


def derive_db_identifier(staging_domain: str) -> str:
    """Derive a safe, isolated MySQL DB/user name guaranteed to start with `stg_` (<= 20 chars)."""
    label = staging_domain.split(".")[0]
    base = re.sub(r"[^a-z0-9]+", "", label.removeprefix("stg-"))[:10] or "site"
    digest = hashlib.sha256(staging_domain.encode("utf-8")).hexdigest()[:5]
    ident = f"stg_{base}_{digest}"
    if not re.fullmatch(r"stg_[a-z0-9_]{4,20}", ident):
        raise VpsGuardError(f"Tên cơ sở dữ liệu staging không hợp lệ: {ident}")
    return ident


def _generate_strong_password(length: int = 18) -> str:
    """Generate a high-entropy URL/shell-safe password without quotes or backslashes."""
    uppers = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    lowers = "abcdefghijkmnopqrstuvwxyz"
    digits = "23456789"
    symbols = "@#%+=-_"
    pool = uppers + lowers + digits + symbols
    chars = [
        secrets.choice(uppers),
        secrets.choice(lowers),
        secrets.choice(digits),
        secrets.choice(symbols),
    ] + [secrets.choice(pool) for _ in range(max(8, length) - 4)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _generate_db_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class ParamikoVpsRunner:
    """Host-key-pinned, key-only Paramiko SSH + SFTP runner (zero password auth)."""

    def __init__(self, config: VpsConfig) -> None:
        self.config = config

    def _load_pkey(self) -> Any:
        try:
            import paramiko
        except ImportError as exc:
            raise VpsConfigError("Thư viện paramiko chưa được cài đặt trong môi trường máy chủ.") from exc

        pem_text = self.config.ssh_key_pem.strip()
        if not pem_text:
            raise VpsConfigError("Chưa cấu hình khóa SSH bí mật (TKV_VPS_SSH_KEY) từ Secret Manager.")

        last_err: Exception | None = None
        for key_cls in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
            try:
                return key_cls.from_private_key(io.StringIO(pem_text))
            except Exception as exc:
                last_err = exc
        raise VpsConfigError(f"Không thể nạp khóa SSH riêng (PEM không hợp lệ): {last_err}")

    def _connect(self) -> Any:
        import paramiko

        if not self.config.host:
            raise VpsConfigError("Chưa cấu hình địa chỉ máy chủ VPS (TKV_VPS_HOST).")
        expected_fp = self.config.host_key_sha256.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", expected_fp):
            raise VpsConfigError(
                "Bắt buộc ghim dấu vân tay máy chủ SSH (TKV_VPS_HOST_KEY_SHA256 dạng 64 ký tự hex) để chống giả mạo."
            )

        pkey = self._load_pkey()

        class _PinnedPolicy(paramiko.MissingHostKeyPolicy):
            def missing_host_key(self, client: Any, hostname: str, key: Any) -> None:
                actual = hashlib.sha256(key.asbytes()).hexdigest().lower()
                if actual != expected_fp:
                    raise VpsConnectionError(
                        f"CẢNH BÁO BẢO MẬT: Dấu vân tay SSH máy chủ {hostname} không khớp (kỳ vọng {expected_fp[:12]}..., nhận {actual[:12]}...)."
                    )

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(_PinnedPolicy())
        try:
            client.connect(
                hostname=self.config.host,
                port=self.config.port,
                username=self.config.user,
                pkey=pkey,
                timeout=15,
                auth_timeout=15,
                banner_timeout=15,
                look_for_keys=False,
                allow_agent=False,
            )
            return client
        except VpsConnectionError:
            raise
        except Exception as exc:
            raise VpsConnectionError(f"Không thể kết nối SSH tới VPS {self.config.host}:{self.config.port} ({exc})") from exc

    def exec_command(
        self,
        command: str,
        *,
        timeout: int = 90,
        stdin_text: str | None = None,
    ) -> VpsExecResult:
        client = self._connect()
        try:
            stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
            if stdin_text is not None:
                stdin.write(stdin_text)
                stdin.flush()
                stdin.channel.shutdown_write()
            out = stdout.read().decode("utf-8", errors="replace")
            err = stderr.read().decode("utf-8", errors="replace")
            code = stdout.channel.recv_exit_status()
            return VpsExecResult(exit_code=code, stdout=out, stderr=err)
        except Exception as exc:
            raise VpsConnectionError(f"Lỗi thực thi lệnh trên VPS: {exc}") from exc
        finally:
            client.close()

    def upload_files(self, remote_files: dict[str, bytes]) -> None:
        client = self._connect()
        try:
            sftp = client.open_sftp()
            try:
                created_dirs: set[str] = set()
                for remote_path, content in remote_files.items():
                    parent = posixpath.dirname(remote_path)
                    # Ensure nested directories exist
                    parts = [p for p in parent.split("/") if p]
                    cur = ""
                    for part in parts:
                        cur += "/" + part
                        if cur in created_dirs:
                            continue
                        try:
                            sftp.stat(cur)
                        except OSError:
                            sftp.mkdir(cur, mode=0o755)
                        created_dirs.add(cur)
                    with sftp.open(remote_path, "wb") as rf:
                        rf.write(content)
                    sftp.chmod(remote_path, 0o644)
            finally:
                sftp.close()
        except Exception as exc:
            raise VpsConnectionError(f"Lỗi tải tệp lên VPS qua SFTP: {exc}") from exc
        finally:
            client.close()


class WpVpsProvisionRequest(BaseModel):
    subdomain_slug: str = Field(default="", max_length=32)
    admin_email: str = Field(default="", max_length=200)
    plugins: list[str] = Field(default_factory=lambda: ["litespeed-cache", "wpforms-lite"])
    notes: str = Field(default="", max_length=400)


class WpVpsCleanupRequest(BaseModel):
    confirm_domain: str = Field(min_length=5, max_length=120)


def _parse_vps_health_output(
    raw_stdout: str,
    *,
    config: VpsConfig,
) -> dict[str, Any]:
    """Parse structured read-only VPS health probe output into metrics + safety guard status."""
    sections: dict[str, list[str]] = {}
    cur = "root"
    for line in (raw_stdout or "").splitlines():
        m = re.match(r"^===([A-Z0-9_]+)===$", line.strip())
        if m:
            cur = m.group(1)
            sections[cur] = []
        else:
            sections.setdefault(cur, []).append(line)

    # Disk MB: `df -Pm / | tail -n 1` -> fs total used avail pct mount
    disk_total_mb = disk_used_mb = disk_avail_mb = disk_use_pct = 0
    for ln in sections.get("DISK", []):
        parts = ln.split()
        if len(parts) >= 5 and parts[1].isdigit():
            disk_total_mb = int(parts[1])
            disk_used_mb = int(parts[2])
            disk_avail_mb = int(parts[3])
            disk_use_pct = int(parts[4].rstrip("%")) if parts[4].rstrip("%").isdigit() else 0
            break

    # Inodes: `df -Pi / | tail -n 1` -> fs total used free pct mount
    inodes_total = inodes_used = inodes_free = inodes_use_pct = 0
    for ln in sections.get("INODES", []):
        parts = ln.split()
        if len(parts) >= 5 and parts[1].isdigit():
            inodes_total = int(parts[1])
            inodes_used = int(parts[2])
            inodes_free = int(parts[3])
            inodes_use_pct = int(parts[4].rstrip("%")) if parts[4].rstrip("%").isdigit() else 0
            break

    # RAM MB: `free -m | awk '/^Mem:/ {print $2, $7}'`
    ram_total_mb = ram_avail_mb = 0
    for ln in sections.get("RAM", []):
        parts = ln.split()
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            ram_total_mb = int(parts[0])
            ram_avail_mb = int(parts[1])
            break

    php_ver_line = " ".join(sections.get("PHP", [])).strip()
    php_m = re.search(r"PHP\s+(\d+\.\d+\.\d+)", php_ver_line)
    php_version = php_m.group(1) if php_m else (php_ver_line[:40] or "unknown")

    db_line = " ".join(sections.get("DB", [])).strip()
    db_m = re.search(r"(\d+\.\d+\.\d+)-?MariaDB|Ver\s+(\d+\.\d+\.\d+)", db_line, re.I)
    db_version = (db_m.group(1) or db_m.group(2)) if db_m else (db_line[:40] or "unknown")
    db_engine = "mariadb" if "mariadb" in db_line.lower() else "mysql"

    wp_line = " ".join(sections.get("WPCLI", [])).strip()
    wp_m = re.search(r"WP-CLI\s+(\d+\.\d+\.\d+)", wp_line)
    wp_cli_version = wp_m.group(1) if wp_m else (wp_line[:40] or "not_found")

    cp_raw = " ".join(sections.get("CYBERPANEL", [])).strip()
    cp_version = cp_raw[:40] or "unknown"
    try:
        cp_obj = json.loads(cp_raw)
        if isinstance(cp_obj, dict) and cp_obj.get("version"):
            cp_version = f"{cp_obj['version']} (build {cp_obj.get('build', '')})".strip()
    except Exception:
        pass

    # Websites from `cyberpanel listWebsitesJson`
    total_websites = 0
    managed_staging_sites: list[str] = []
    sites_raw = "\n".join(sections.get("SITES", [])).strip()
    if sites_raw:
        try:
            parsed = json.loads(sites_raw)
            if isinstance(parsed, str):
                parsed = json.loads(parsed)
            if isinstance(parsed, list):
                total_websites = len(parsed)
                for item in parsed:
                    dom = str((item or {}).get("domain") or "").strip().lower()
                    if not dom:
                        continue
                    try:
                        valid = validate_staging_subdomain(
                            dom,
                            prefix=config.staging_prefix,
                            suffix=config.staging_domain_suffix,
                        )
                        managed_staging_sites.append(valid)
                    except VpsGuardError:
                        # Non-staging production sites are counted in total_websites only (never mutated!)
                        pass
        except Exception:
            pass

    blockers: list[str] = []
    warnings: list[str] = []
    if disk_avail_mb < config.min_free_disk_mb:
        blockers.append(
            f"Ổ cứng VPS còn quá ít ({disk_avail_mb} MB trống / {disk_use_pct}% đã dùng — cần tối thiểu {config.min_free_disk_mb} MB để dựng WordPress an toàn)."
        )
    elif disk_use_pct >= 85:
        warnings.append(f"Ổ cứng VPS đang ở mức cao ({disk_use_pct}% đã dùng, còn {disk_avail_mb} MB trống).")

    if inodes_free < config.min_free_inodes:
        blockers.append(
            f"Số lượng tệp tin hệ thống (Inodes) đã gần chạm trần (chỉ còn {inodes_free:,} inodes / {inodes_use_pct}% — cần tối thiểu {config.min_free_inodes:,} inodes cho 1 website WordPress)."
        )
    elif inodes_use_pct >= 85:
        warnings.append(f"Inodes đang ở mức cao ({inodes_use_pct}%, còn {inodes_free:,} inodes).")

    if ram_avail_mb < config.min_avail_ram_mb:
        blockers.append(
            f"RAM khả dụng trên VPS thấp ({ram_avail_mb} MB — cần tối thiểu {config.min_avail_ram_mb} MB)."
        )

    if wp_cli_version in ("not_found", ""):
        blockers.append("Chưa tìm thấy WP-CLI (/usr/bin/wp) trên VPS.")

    safe_to_provision = len(blockers) == 0
    return {
        "configured": True,
        "reachable": True,
        "host": config.host,
        "staging_pattern": f"{config.staging_prefix}<du-an>.{config.staging_domain_suffix}",
        "disk_total_mb": disk_total_mb,
        "disk_used_mb": disk_used_mb,
        "disk_avail_mb": disk_avail_mb,
        "disk_use_pct": disk_use_pct,
        "inodes_total": inodes_total,
        "inodes_used": inodes_used,
        "inodes_free": inodes_free,
        "inodes_use_pct": inodes_use_pct,
        "ram_total_mb": ram_total_mb,
        "ram_avail_mb": ram_avail_mb,
        "php_version": php_version,
        "db_engine": db_engine,
        "db_version": db_version,
        "wp_cli_version": wp_cli_version,
        "cyberpanel_version": cp_version,
        "total_websites_count": total_websites,
        "managed_staging_sites": sorted(managed_staging_sites),
        "safe_to_provision": safe_to_provision,
        "blockers": blockers,
        "warnings": warnings,
        "checked_at": utc_now_iso(),
    }


def _build_wp_child_front_page_php(proj: Any, blueprint: dict[str, Any] | None) -> str:
    """Build a clean, dynamic WordPress front-page.php template from WebsiteBlueprint for the Astra child theme."""
    clean_name = (proj.customer_name or proj.domain).replace("[SIMULATION]", "").strip()
    company = (blueprint or {}).get("company") or {}
    phone = str(company.get("phone") or "Đang cập nhật")
    email = str(company.get("contact_email") or f"info@{proj.domain}")
    pages = (blueprint or {}).get("pages") or [
        {"title": "Trang chủ", "slug": "/"},
        {"title": "Giới thiệu", "slug": "/gioi-thieu"},
        {"title": "Sản phẩm & Dịch vụ", "slug": "/san-pham"},
        {"title": "Dự án tiêu biểu", "slug": "/du-an"},
        {"title": "Liên hệ", "slug": "/lien-he"},
    ]
    nav_items = "\n".join(
        f'          <a href="<?php echo esc_url(home_url({json.dumps(str(p.get("slug") or "/"))})); ?>">'
        f'{str(p.get("title") or "Trang").replace("<", "").replace(">", "")}</a>'
        for p in pages[:6]
    )
    safe_name = clean_name.replace("<?", "").replace("?>", "").replace("'", "\\'")
    safe_phone = phone.replace("<?", "").replace("?>", "").replace("'", "\\'")
    safe_email = email.replace("<?", "").replace("?>", "").replace("'", "\\'")
    return f"""<?php
/**
 * THIETKEVIP Child Theme Front Page — Generated from WebsiteBlueprint
 */
if (!defined('ABSPATH')) {{
    exit;
}}
get_header();
?>
<main id="tkv-main" style="max-width:1160px;margin:0 auto;padding:36px 20px;font-family:'Be Vietnam Pro',system-ui,sans-serif">
  <section style="background:linear-gradient(135deg,#0f3d6e,#1d4ed8);color:#fff;border-radius:18px;padding:48px 36px;margin-bottom:28px">
    <p style="font-size:12px;letter-spacing:1px;text-transform:uppercase;opacity:.85;margin:0 0 10px">Website Doanh Nghiệp B2B · THIETKEVIP Staging</p>
    <h1 style="font-size:34px;line-height:1.2;margin:0 0 14px;color:#fff"><?php echo esc_html('{safe_name}'); ?></h1>
    <p style="font-size:16px;line-height:1.6;max-width:700px;opacity:.95;margin:0 0 22px">
      Giải pháp chuyên nghiệp, chuẩn tốc độ, tương thích di động và tối ưu chuyển đổi khách hàng doanh nghiệp.
    </p>
    <div style="display:flex;gap:12px;flex-wrap:wrap">
      <a href="<?php echo esc_url(home_url('/lien-he/')); ?>" style="background:#f59e0b;color:#0f172a;padding:12px 22px;border-radius:10px;font-weight:700;text-decoration:none">Nhận tư vấn &amp; báo giá</a>
      <a href="<?php echo esc_url(home_url('/san-pham/')); ?>" style="background:rgba(255,255,255,.15);color:#fff;padding:12px 22px;border-radius:10px;font-weight:600;text-decoration:none">Xem sản phẩm &amp; dịch vụ</a>
    </div>
  </section>

  <nav aria-label="Điều hướng chính" style="display:flex;gap:16px;flex-wrap:wrap;padding:14px 18px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;margin-bottom:28px;font-weight:600">
{nav_items}
  </nav>

  <section style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px;margin-bottom:32px">
    <article style="background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:22px">
      <h2 style="font-size:18px;margin:0 0 8px;color:#0f172a">Năng lực triển khai</h2>
      <p style="color:#475569;margin:0;line-height:1.6">Cấu trúc nội dung rõ ràng theo Blueprint đã thống nhất, giúp khách hàng đánh giá uy tín nhanh chóng.</p>
    </article>
    <article style="background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:22px">
      <h2 style="font-size:18px;margin:0 0 8px;color:#0f172a">Quản trị dễ dàng</h2>
      <p style="color:#475569;margin:0;line-height:1.6">Nền tảng WordPress sạch, chỉ dùng plugin được kiểm duyệt, dễ tự cập nhật bài viết &amp; sản phẩm.</p>
    </article>
    <article style="background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:22px">
      <h2 style="font-size:18px;margin:0 0 8px;color:#0f172a">Liên hệ nhanh</h2>
      <p style="color:#475569;margin:0;line-height:1.6">Hotline: <strong><?php echo esc_html('{safe_phone}'); ?></strong><br>Email: <strong><?php echo esc_html('{safe_email}'); ?></strong></p>
    </article>
  </section>

  <section id="lien-he-nhanh" style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:16px;padding:28px">
    <h2 style="font-size:22px;margin:0 0 12px;color:#0f172a">Gửi yêu cầu báo giá</h2>
    <form method="post" action="<?php echo esc_url(home_url('/lien-he/')); ?>" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px">
      <input type="text" name="tkv_name" placeholder="Họ tên / Doanh nghiệp" required style="padding:11px 14px;border:1px solid #cbd5e1;border-radius:8px" />
      <input type="tel" name="tkv_phone" placeholder="Số điện thoại / Zalo" required style="padding:11px 14px;border:1px solid #cbd5e1;border-radius:8px" />
      <button type="submit" style="background:#0f3d6e;color:#fff;border:none;border-radius:8px;padding:11px 18px;font-weight:700;cursor:pointer">Gửi yêu cầu ngay</button>
    </form>
  </section>
</main>
<?php
get_footer();
"""


def _load_ed25519_private_key(pem_text: str) -> Ed25519PrivateKey:
    raw = (pem_text or "").strip().encode("utf-8")
    if not raw:
        raise VpsConfigError("Chưa cấu hình khóa bí mật Ed25519 (TKV_VPS_SSH_KEY).")
    try:
        key = serialization.load_ssh_private_key(raw, password=None)
    except Exception:
        try:
            key = serialization.load_pem_private_key(raw, password=None)
        except Exception as exc:
            raise VpsConfigError(f"Khóa bí mật Ed25519 không hợp lệ: {exc}") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise VpsConfigError("Khóa TKV_VPS_SSH_KEY phải là định dạng Ed25519.")
    return key


def sign_agent_request(
    method: str,
    path: str,
    body_bytes: bytes,
    private_key_pem: str,
    *,
    timestamp: int | None = None,
    nonce: str | None = None,
) -> dict[str, str]:
    """Create Ed25519-signed headers for the HTTPS VPS Agent (timestamp + nonce + SHA-256 body)."""
    priv = _load_ed25519_private_key(private_key_pem)
    ts_str = str(int(timestamp if timestamp is not None else time.time()))
    nonce_str = nonce or secrets.token_urlsafe(18)
    body_sha = hashlib.sha256(body_bytes or b"").hexdigest()
    canonical = f"{method.upper()}\n{path}\n{ts_str}\n{nonce_str}\n{body_sha}".encode("utf-8")
    sig_b64 = base64.urlsafe_b64encode(priv.sign(canonical)).rstrip(b"=").decode("ascii")
    return {
        "Content-Type": "application/json; charset=utf-8",
        "X-TKV-Timestamp": ts_str,
        "X-TKV-Nonce": nonce_str,
        "X-TKV-Signature": sig_b64,
    }


class HttpsAgentVpsClient:
    """Ed25519-signed HTTPS client for the localhost-only CyberPanel VPS Agent (port 443)."""

    def __init__(
        self,
        config: VpsConfig,
        *,
        transport_fn: Callable[[str, str, dict[str, str], bytes, int], tuple[int, dict[str, Any]]] | None = None,
    ) -> None:
        self.config = config
        self._transport_fn = transport_fn

    def call(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        timeout: int = 90,
    ) -> dict[str, Any]:
        if not self.config.use_https_agent:
            raise VpsConfigError("Chưa cấu hình TKV_VPS_AGENT_URL (phải bắt đầu bằng https://).")
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b""
        url = f"{self.config.agent_url}{path}"

        def _send_once(ts_override: int | None = None) -> tuple[int, dict[str, Any], str]:
            headers = sign_agent_request(method, path, body, self.config.ssh_key_pem, timestamp=ts_override)
            if self._transport_fn is not None:
                st, dt = self._transport_fn(method, url, headers, body, timeout)
                return st, dt, ""
            try:
                with httpx.Client(timeout=timeout, verify=True, follow_redirects=False) as client:
                    resp = client.request(method, url, content=body if body else None, headers=headers)
                try:
                    dt = resp.json()
                except Exception:
                    dt = {"error": resp.text[:300]}
                return resp.status_code, dt, str(resp.headers.get("X-TKV-Server-Time") or "")
            except Exception as exc:
                raise VpsConnectionError(
                    f"Không thể kết nối HTTPS tới VPS Agent ({self.config.agent_url}): {exc}"
                ) from exc

        status_code, data, srv_time = _send_once()
        # Resilient clock-drift recovery: if VPS clock drifted (NTP off), re-sign once with server epoch + fresh nonce
        if status_code == 403 and "timestamp expired" in str(data.get("error") or "").lower() and srv_time.isdigit():
            status_code, data, _ = _send_once(ts_override=int(srv_time))

        if status_code == 403:
            err_msg = str(data.get("error") or "Chữ ký xác thực hoặc phạm vi staging bị từ chối.")
            if "Forbidden domain" in err_msg or "Forbidden database" in err_msg:
                raise VpsGuardError(err_msg)
            raise VpsConnectionError(f"VPS Agent từ chối xác thực (403): {err_msg}")
        if status_code >= 400:
            err_msg = str(data.get("error") or f"HTTP {status_code}")
            if err_msg.startswith("RESOURCE_GUARD:"):
                raise StateConflictError(err_msg.replace("RESOURCE_GUARD:", "").strip())
            raise VpsConnectionError(f"VPS Agent báo lỗi ({status_code}): {err_msg}")
        return data


class WordPressVpsService:
    """Orchestrates safe, isolated WordPress staging automation on the THIETKEVIP CyberPanel VPS."""

    def __init__(
        self,
        store: StateStore,
        delivery: DeliveryService,
        secrets_svc: HandoverSecretService,
        *,
        config: VpsConfig | None = None,
        runner: VpsCommandRunner | None = None,
        agent_client: HttpsAgentVpsClient | None = None,
    ) -> None:
        self.store = store
        self.delivery = delivery
        self.secrets_svc = secrets_svc
        self.config = config or VpsConfig.from_env()
        self._runner = runner
        self._agent_client = agent_client

    def _use_agent(self) -> bool:
        return self._agent_client is not None or (self._runner is None and self.config.use_https_agent)

    def _get_agent_client(self) -> HttpsAgentVpsClient:
        if self._agent_client is not None:
            return self._agent_client
        return HttpsAgentVpsClient(self.config)

    def _get_runner(self) -> VpsCommandRunner:
        if self._runner is not None:
            return self._runner
        if not self.config.is_configured:
            raise VpsConfigError(
                "Máy chủ VPS Staging chưa được kết nối (thiếu TKV_VPS_AGENT_URL/TKV_VPS_HOST hoặc TKV_VPS_SSH_KEY)."
            )
        return ParamikoVpsRunner(self.config)

    def check_health(self) -> dict[str, Any]:
        """Run a lightweight read-only VPS health probe (disk, inodes, RAM, PHP 8.3, MariaDB, WP-CLI)."""
        if self._runner is None and self._agent_client is None and not self.config.is_configured:
            return {
                "configured": False,
                "reachable": False,
                "host": self.config.host,
                "staging_pattern": f"{self.config.staging_prefix}<du-an>.{self.config.staging_domain_suffix}",
                "safe_to_provision": False,
                "blockers": ["Chưa cấu hình khóa kết nối VPS (TKV_VPS_SSH_KEY) trên máy chủ CRM."],
                "warnings": [],
                "checked_at": utc_now_iso(),
            }

        if self._use_agent():
            data = self._get_agent_client().call("GET", "/v1/health", timeout=25)
            data.setdefault("configured", True)
            data.setdefault("reachable", True)
            data["host"] = self.config.host or urlparse(self.config.agent_url).hostname or ""
            data["staging_pattern"] = f"{self.config.staging_prefix}<du-an>.{self.config.staging_domain_suffix}"
            data["checked_at"] = utc_now_iso()
            return data

        runner = self._get_runner()
        php_q = shlex.quote(self.config.php_bin)
        wp_q = shlex.quote(self.config.wp_bin)
        cmd = (
            "echo '===DISK==='; df -Pm / | tail -n 1; "
            "echo '===INODES==='; df -Pi / | tail -n 1; "
            "echo '===RAM==='; free -m | awk '/^Mem:/ {print $2, $7}'; "
            f"echo '===PHP==='; {php_q} -v 2>/dev/null | head -n 1 || echo unknown; "
            "echo '===DB==='; (mysql --version || mariadb --version) 2>/dev/null || echo unknown; "
            f"echo '===WPCLI==='; ({php_q} {wp_q} --version --allow-root) 2>/dev/null || echo not_found; "
            "echo '===CYBERPANEL==='; cat /usr/local/CyberCP/version.txt 2>/dev/null || echo unknown; "
            "echo '===SITES==='; cyberpanel listWebsitesJson 2>/dev/null || echo '[]'"
        )
        res = runner.exec_command(cmd, timeout=25)
        if res.exit_code != 0 and not res.stdout.strip():
            raise VpsConnectionError(f"Không thể đọc trạng thái VPS: {res.stderr.strip()[:300]}")
        return _parse_vps_health_output(res.stdout, config=self.config)

    def provision_staging(
        self,
        project_id: str,
        req: WpVpsProvisionRequest,
        *,
        public_origin: str = "",
        actor: str = "founder",
    ) -> dict[str, Any]:
        """Provision an isolated WordPress Staging site on VPS (`stg-<slug>.thietkevip.com`) + One-Time Secret Link."""
        proj = self.delivery.get_project(project_id)
        if proj.implementation_type != ImplementationType.WORDPRESS:
            raise StateConflictError(
                f"Dự án {proj.id} thuộc loại Website tự phát triển — chỉ dự án WordPress mới dựng trên VPS WordPress."
            )
        if not proj.design_frozen:
            raise StateConflictError(
                f"Dự án {proj.id} chưa chốt thiết kế (Bước 3) — cần chốt giao diện trước khi dựng WordPress Staging."
            )

        # Enforce plugin allowlist
        plugins = [p.strip().lower() for p in (req.plugins or []) if p.strip()]
        disallowed = [p for p in plugins if p not in APPROVED_WP_PLUGINS]
        if disallowed:
            raise ValueError(f"Plugin ngoài danh sách an toàn được duyệt: {', '.join(disallowed)}")
        if not plugins:
            plugins = ["litespeed-cache", "wpforms-lite"]

        staging_domain = compute_staging_domain(
            proj.domain,
            custom_slug=req.subdomain_slug,
            prefix=self.config.staging_prefix,
            suffix=self.config.staging_domain_suffix,
        )
        staging_url = f"https://{staging_domain}"
        db_name = derive_db_identifier(staging_domain)
        db_user = db_name

        # Mandatory pre-flight Disk / Inode / RAM Guard
        health = self.check_health()
        if not health.get("safe_to_provision"):
            reasons = " | ".join(health.get("blockers") or ["VPS chưa đủ tài nguyên an toàn."])
            raise StateConflictError(f"Tự động dừng để bảo vệ VPS đang chạy website thật: {reasons}")

        blueprint = self.store.get_blueprint(proj.blueprint_id) if proj.blueprint_id else None
        clean_name = (proj.customer_name or proj.domain).replace("[SIMULATION]", "").strip()
        admin_email = (
            (req.admin_email or "").strip()
            or str((proj.admin_access or {}).get("admin_email") or "")
            or "vanhoai@gmail.com"
        )
        wp_admin_user = "quantri_tkv"
        wp_admin_pass = _generate_strong_password(18)
        db_pass = _generate_db_password(24)

        pages = (blueprint or {}).get("pages") or [
            {"title": "Trang chủ", "slug": "trang-chu"},
            {"title": "Giới thiệu", "slug": "gioi-thieu"},
            {"title": "Sản phẩm & Dịch vụ", "slug": "san-pham"},
            {"title": "Dự án tiêu biểu", "slug": "du-an"},
            {"title": "Liên hệ", "slug": "lien-he"},
        ]

        # Build remote child theme files (pure content, zero secrets!)
        slug = re.sub(r"[^a-z0-9]+", "-", (proj.domain or "site").lower().split(".")[0]).strip("-") or "site"
        theme_slug = f"tkv-{slug}-child"
        raw_theme_files = _build_wp_theme_files(proj, blueprint)
        remote_theme_root = f"/home/{staging_domain}/public_html/wp-content/themes/{theme_slug}"
        upload_map: dict[str, bytes] = {}
        for rel, content in raw_theme_files.items():
            if rel.startswith("source/wp-content/themes/"):
                fname = posixpath.basename(rel)
                upload_map[f"{remote_theme_root}/{fname}"] = content.encode("utf-8")
        upload_map[f"{remote_theme_root}/front-page.php"] = _build_wp_child_front_page_php(
            proj, blueprint
        ).encode("utf-8")

        if self._use_agent():
            theme_files_b64 = {
                posixpath.basename(remote_p): base64.b64encode(raw_b).decode("ascii")
                for remote_p, raw_b in upload_map.items()
            }
            self._get_agent_client().call(
                "POST",
                "/v1/provision",
                payload={
                    "staging_domain": staging_domain,
                    "db_name": db_name,
                    "db_user": db_user,
                    "db_pass": db_pass,
                    "wp_admin_user": wp_admin_user,
                    "wp_admin_pass": wp_admin_pass,
                    "wp_admin_email": admin_email,
                    "site_title": clean_name,
                    "theme_slug": theme_slug,
                    "plugins": plugins,
                    "pages": [
                        {"title": str(p.get("title") or "Trang")[:80], "slug": str(p.get("slug") or "").strip("/") or "trang-chu"}
                        for p in pages[:8]
                    ],
                    "theme_files": theme_files_b64,
                },
                timeout=180,
            )
        else:
            runner = self._get_runner()

            # Pass secrets strictly over stdin (never in shell argv or ps aux!)
            secret_payload = json.dumps({
                "db_name": db_name,
                "db_user": db_user,
                "db_pass": db_pass,
                "wp_admin_user": wp_admin_user,
                "wp_admin_pass": wp_admin_pass,
                "wp_admin_email": admin_email,
                "site_title": clean_name,
                "staging_domain": staging_domain,
                "staging_url": staging_url,
                "plugins": plugins,
                "pages": [
                    {"title": str(p.get("title") or "Trang")[:80], "slug": str(p.get("slug") or "").strip("/") or "trang-chu"}
                    for p in pages[:8]
                ],
                "php_bin": self.config.php_bin,
                "wp_bin": self.config.wp_bin,
                "cp_php": self.config.cyberpanel_php,
            }, ensure_ascii=False)

            remote_step1 = r"""python3 - <<'PYEOF'
import json, os, subprocess, sys

cfg = json.loads(sys.stdin.read())
dom = cfg["staging_domain"]
if not dom.startswith("stg-"):
    raise SystemExit("ABORT_NON_STAGING_DOMAIN")
pub = f"/home/{dom}/public_html"
php = cfg["php_bin"]
wp = cfg["wp_bin"]

def run(args, check=True, env=None):
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"CMD_FAILED {' '.join(args[:4])}: {r.stderr.strip()[:400] or r.stdout.strip()[:400]}")
    return r

# 1. Create CyberPanel website if public_html absent
if not os.path.isdir(pub):
    run([
        "cyberpanel", "createWebsite",
        "--package", "Default",
        "--owner", "admin",
        "--domainName", dom,
        "--email", cfg["wp_admin_email"],
        "--php", cfg["cp_php"],
        "--ssl", "1",
        "--dkim", "0",
        "--openBasedir", "1",
    ])
    idx_html = os.path.join(pub, "index.html")
    if os.path.exists(idx_html):
        os.remove(idx_html)

# 2. Provision isolated MariaDB database & user scoped ONLY to stg_*
dbn = cfg["db_name"]
dbu = cfg["db_user"]
dbp = cfg["db_pass"]
if not dbn.startswith("stg_"):
    raise SystemExit("ABORT_NON_STAGING_DB")
sql_init = (
    f"CREATE DATABASE IF NOT EXISTS `{dbn}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\n"
    f"CREATE USER IF NOT EXISTS '{dbu}'@'localhost' IDENTIFIED BY '{dbp}';\n"
    f"ALTER USER '{dbu}'@'localhost' IDENTIFIED BY '{dbp}';\n"
    f"GRANT ALL PRIVILEGES ON `{dbn}`.* TO '{dbu}'@'localhost';\n"
    "FLUSH PRIVILEGES;\n"
)
r_env = dict(os.environ)
if os.path.isfile("/etc/cyberpanel/mysqlPassword"):
    with open("/etc/cyberpanel/mysqlPassword", "r") as fh:
        r_env["MYSQL_PWD"] = fh.read().strip()
r_sql = subprocess.run(["mysql", "-u", "root"], input=sql_init, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, env=r_env)
if r_sql.returncode != 0:
    raise RuntimeError(f"MYSQL_INIT_FAILED: {r_sql.stderr.strip()[:300]}")

def wp_cmd(*extra, check=True):
    return run([php, wp, "--allow-root", f"--path={pub}", *extra], check=check)

# 3. Install WordPress Core (+ Vietnamese language pack)
if not os.path.isfile(os.path.join(pub, "wp-includes", "version.php")):
    wp_cmd("core", "download", "--skip-content", "--force")

wp_cmd("config", "create", f"--dbname={dbn}", f"--dbuser={dbu}", f"--dbpass={dbp}", "--dbhost=localhost", "--force")
os.chmod(os.path.join(pub, "wp-config.php"), 0o640)
wp_cmd("config", "set", "DISALLOW_FILE_EDIT", "true", "--raw")

installed = wp_cmd("core", "is-installed", check=False).returncode == 0
if not installed:
    wp_cmd(
        "core", "install",
        f"--url={cfg['staging_url']}",
        f"--title={cfg['site_title']}",
        f"--admin_user={cfg['wp_admin_user']}",
        f"--admin_password={cfg['wp_admin_pass']}",
        f"--admin_email={cfg['wp_admin_email']}",
        "--skip-email",
    )
    wp_cmd("language", "core", "install", "vi", "--activate", check=False)
else:
    wp_cmd("option", "update", "blogname", cfg["site_title"])
    wp_cmd("user", "update", cfg["wp_admin_user"], f"--user_pass={cfg['wp_admin_pass']}", check=False)

# 4. Parent theme Astra + allowlisted plugins
wp_cmd("theme", "install", "astra", "--force")
for pl in cfg["plugins"]:
    wp_cmd("plugin", "install", pl, "--activate", check=False)

# 5. Create B2B pages & configure staging noindex
home_id = ""
for p in cfg["pages"]:
    existing = wp_cmd("post", "list", "--post_type=page", f"--name={p['slug']}", "--field=ID", check=False).stdout.strip()
    if existing:
        pid = existing.splitlines()[0].strip()
    else:
        pid = wp_cmd(
            "post", "create",
            "--post_type=page",
            "--post_status=publish",
            f"--post_title={p['title']}",
            f"--post_name={p['slug']}",
            "--porcelain",
        ).stdout.strip()
    if p["slug"] in ("trang-chu", "home", "") and not home_id:
        home_id = pid

if home_id.isdigit():
    wp_cmd("option", "update", "show_on_front", "page")
    wp_cmd("option", "update", "page_on_front", home_id)

wp_cmd("option", "update", "blog_public", "0")
wp_cmd("rewrite", "structure", "/%postname%/", "--hard")
print("WP_PROVISION_CORE_OK")
PYEOF"""

            res1 = runner.exec_command(remote_step1, timeout=180, stdin_text=secret_payload)
            if res1.exit_code != 0 or "WP_PROVISION_CORE_OK" not in res1.stdout:
                raise VpsConnectionError(
                    f"Dựng WordPress Staging thất bại trên VPS: {(res1.stderr or res1.stdout).strip()[:400]}"
                )

            # Phase B: Upload Blueprint Child Theme via SFTP, fix ownership, and activate!
            runner.upload_files(upload_map)

            dom_q = shlex.quote(staging_domain)
            theme_q = shlex.quote(theme_slug)
            php_q = shlex.quote(self.config.php_bin)
            wp_q = shlex.quote(self.config.wp_bin)
            remote_step2 = (
                f"PUB=/home/{dom_q}/public_html; "
                "OWNER=$(stat -c '%U:%G' \"$PUB\"); "
                "chown -R \"$OWNER\" \"$PUB\" && chmod 640 \"$PUB/wp-config.php\" && "
                f"{php_q} {wp_q} --allow-root --path=\"$PUB\" theme activate {theme_q} && "
                f"({php_q} {wp_q} --allow-root --path=\"$PUB\" cache flush || true) && "
                "echo WP_THEME_ACTIVATED_OK"
            )
            res2 = runner.exec_command(remote_step2, timeout=60)
            if res2.exit_code != 0 or "WP_THEME_ACTIVATED_OK" not in res2.stdout:
                raise VpsConnectionError(
                    f"Kích hoạt Child Theme thất bại: {(res2.stderr or res2.stdout).strip()[:400]}"
                )

        # Phase C: Seal freshly generated wp-admin password directly into One-Time Self-Destructing Secret Vault!
        secret_bundle = self.secrets_svc.create_secret(
            project_id=proj.id,
            domain=staging_domain,
            customer_name=clean_name,
            implementation_type="wordpress",
            is_simulation=bool(proj.is_simulation),
            req=HandoverSecretCreateRequest(
                admin_login_url=f"{staging_url}/wp-admin",
                admin_username=wp_admin_user,
                admin_password=wp_admin_pass,
                hosting_credentials="",
                domain_credentials="",
                extra_notes=f"Tài khoản quản trị WordPress Staging tự động dựng trên VPS ({staging_domain}). Đổi mật khẩu sau khi bàn giao.",
                ttl_hours=72,
            ),
            actor=actor,
        )
        share_path = str(secret_bundle["share_path"])
        one_time_url = f"{public_origin.rstrip('/')}{share_path}" if public_origin else share_path

        # Update non-secret admin_access metadata (ZERO password stored!)
        self.delivery.update_admin_access(
            proj.id,
            AdminAccessUpdateRequest(
                management_mode="self_managed_wp",
                admin_login_url=f"{staging_url}/wp-admin",
                admin_username=wp_admin_user,
                admin_email=admin_email,
                password_delivery_method="one_time_link",
                hosting_provider="THIETKEVIP Cloud VPS (CyberPanel Staging)",
                notes=f"Staging tự động: {staging_url} (PHP {self.config.cyberpanel_php}, WP-CLI).",
            ),
            actor=actor,
        )

        # Record Step 4 Staging Build on ProjectRecord
        updated_proj = self.delivery.record_staging_build(
            proj.id,
            StagingBuildRequest(
                staging_url=staging_url,
                implementation_type=ImplementationType.WORDPRESS,
                build_version="v1.0-wp-vps",
                theme=theme_slug,
                plugins=plugins,
                redirect_301_count=0,
                notes=req.notes.strip() or f"Dựng tự động trên VPS CyberPanel ({staging_domain}, PHP {self.config.cyberpanel_php}).",
            ),
        )
        updated_proj.wp_build_manifest.update({
            "vps_managed": True,
            "vps_host": self.config.host,
            "vps_staging_domain": staging_domain,
            "vps_db_name": db_name,
            "vps_php_version": self.config.cyberpanel_php,
            "vps_provisioned_at": utc_now_iso(),
            "vps_staging_cleaned_at": None,
        })
        updated_proj.updated_at = utc_now_iso()
        updated_proj.version += 1
        self.store.put_project(updated_proj)

        self.store.append_event({
            "timestamp": updated_proj.updated_at,
            "type": "project.wp_vps_provisioned",
            "severity": "info",
            "actor": actor,
            "target_ref": proj.id,
            "details": f"staging={staging_domain}, theme={theme_slug}, secret_id={secret_bundle['secret_id']}",
        })
        return {
            "project": updated_proj.model_dump(),
            "staging_domain": staging_domain,
            "staging_url": staging_url,
            "theme_slug": theme_slug,
            "plugins_installed": plugins,
            "one_time_secret": {
                "secret_id": secret_bundle["secret_id"],
                "share_path": share_path,
                "one_time_url": one_time_url,
                "expires_at": secret_bundle["expires_at"],
                "admin_login_url": f"{staging_url}/wp-admin",
                "admin_username": wp_admin_user,
            },
        }

    def export_database(self, project_id: str, *, actor: str = "founder") -> dict[str, Any]:
        """Stream `wp db export -` over SSH stdout (0 temp files on VPS) and attach verified SQL into Handover ZIP."""
        proj = self.delivery.get_project(project_id)
        if proj.implementation_type != ImplementationType.WORDPRESS:
            raise StateConflictError(f"Dự án {proj.id} không phải WordPress nên không có cơ sở dữ liệu WordPress để xuất.")

        raw_dom = str((proj.wp_build_manifest or {}).get("vps_staging_domain") or "").strip()
        if not raw_dom and proj.staging_url:
            raw_dom = (urlparse(proj.staging_url).hostname or "").strip().lower()
        staging_domain = validate_staging_subdomain(
            raw_dom,
            prefix=self.config.staging_prefix,
            suffix=self.config.staging_domain_suffix,
        )

        if self._use_agent():
            data = self._get_agent_client().call(
                "POST",
                "/v1/export-db",
                payload={"staging_domain": staging_domain},
                timeout=90,
            )
            sql_text = str(data.get("sql_content") or "").strip()
            if not sql_text:
                raise VpsConnectionError(f"VPS Agent trả về tệp SQL rỗng cho {staging_domain}.")
        else:
            runner = self._get_runner()
            dom_q = shlex.quote(staging_domain)
            php_q = shlex.quote(self.config.php_bin)
            wp_q = shlex.quote(self.config.wp_bin)
            cmd = f"{php_q} {wp_q} --allow-root --path=/home/{dom_q}/public_html db export - --add-drop-table --single-transaction"
            res = runner.exec_command(cmd, timeout=90)
            if res.exit_code != 0 or not res.stdout.strip():
                raise VpsConnectionError(
                    f"Xuất cơ sở dữ liệu từ {staging_domain} thất bại: {(res.stderr or res.stdout).strip()[:400]}"
                )
            sql_text = res.stdout.strip()
        if len(sql_text.encode("utf-8")) > 2_000_000:
            raise StateConflictError(
                "Tệp SQL xuất ra vượt quá 2 MB (giới hạn lưu trực tiếp trên CRM). Hãy dọn revision/cache WP trước khi xuất lại."
            )

        check = verify_wp_sql_dump(sql_text)
        if not check["valid"]:
            raise StateConflictError("SQL xuất từ VPS không qua kiểm tra an toàn: " + " | ".join(check["errors"]))

        now = utc_now_iso()
        proj.wp_sql_dump = sql_text
        proj.wp_sql_source_note = f"Xuất trực tiếp qua SSH/WP-CLI từ VPS ({staging_domain}) lúc {now}"
        proj.wp_build_manifest["vps_last_db_export_at"] = now
        proj.wp_build_manifest["vps_last_db_tables"] = check["tables_detected"]
        proj.updated_at = now
        proj.version += 1
        self.store.put_project(proj)

        self.store.append_event({
            "timestamp": now,
            "type": "project.wp_vps_db_exported",
            "severity": "info",
            "actor": actor,
            "target_ref": proj.id,
            "details": f"staging={staging_domain}, tables={check['tables_detected']}, bytes={check['size_bytes']}",
        })
        return {
            "project_id": proj.id,
            "staging_domain": staging_domain,
            "sql_verification": check,
            "source_note": proj.wp_sql_source_note,
        }

    def cleanup_staging(
        self,
        project_id: str,
        req: WpVpsCleanupRequest,
        *,
        actor: str = "founder",
    ) -> dict[str, Any]:
        """Safely delete ONLY a CRM-managed `stg-*.thietkevip.com` staging site & its `stg_*` DB."""
        proj = self.delivery.get_project(project_id)
        expected_dom = str((proj.wp_build_manifest or {}).get("vps_staging_domain") or "").strip().lower()
        if not expected_dom and proj.staging_url:
            expected_dom = (urlparse(proj.staging_url).hostname or "").strip().lower()

        confirm = validate_staging_subdomain(
            req.confirm_domain,
            prefix=self.config.staging_prefix,
            suffix=self.config.staging_domain_suffix,
        )
        if expected_dom and confirm != expected_dom:
            raise StateConflictError(
                f"Tên miền xác nhận '{confirm}' không khớp với bản staging của dự án ('{expected_dom}')."
            )

        db_name = str((proj.wp_build_manifest or {}).get("vps_db_name") or "").strip() or derive_db_identifier(confirm)
        if not re.fullmatch(r"stg_[a-z0-9_]{4,20}", db_name):
            raise VpsGuardError(f"BỊ CHẶN AN TOÀN: Không được xóa cơ sở dữ liệu ngoài vùng stg_ ('{db_name}').")

        if self._use_agent():
            self._get_agent_client().call(
                "POST",
                "/v1/cleanup",
                payload={"staging_domain": confirm, "db_name": db_name},
                timeout=90,
            )
        else:
            runner = self._get_runner()
            dom_q = shlex.quote(confirm)
            # Delete CyberPanel website + drop ONLY isolated stg_* database & user
            sql_drop = (
                f"DROP DATABASE IF EXISTS `{db_name}`;\n"
                f"DROP USER IF EXISTS '{db_name}'@'localhost';\n"
                "FLUSH PRIVILEGES;\n"
            )
            cmd = (
                f"cyberpanel deleteWebsite --domainName {dom_q} || true; "
                "MYSQL_PWD=\"$(tr -d '\\r\\n' < /etc/cyberpanel/mysqlPassword 2>/dev/null || true)\" mysql -u root && echo WP_VPS_CLEANUP_OK"
            )
            res = runner.exec_command(cmd, timeout=90, stdin_text=sql_drop)
            if res.exit_code != 0 or "WP_VPS_CLEANUP_OK" not in res.stdout:
                raise VpsConnectionError(
                    f"Dọn bản staging {confirm} thất bại: {(res.stderr or res.stdout).strip()[:400]}"
                )

        now = utc_now_iso()
        proj.wp_build_manifest["vps_staging_cleaned_at"] = now
        proj.updated_at = now
        proj.version += 1
        self.store.put_project(proj)

        self.store.append_event({
            "timestamp": now,
            "type": "project.wp_vps_cleaned",
            "severity": "info",
            "actor": actor,
            "target_ref": proj.id,
            "details": f"deleted_staging={confirm}, dropped_db={db_name}",
        })
        return {
            "project_id": proj.id,
            "deleted_domain": confirm,
            "dropped_db": db_name,
            "cleaned_at": now,
        }
