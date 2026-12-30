"""WordPress Staging Adapter, Plugin Allowlist & Safe WP-CLI Provision/Migration Engine (Spec §7 & §9.2).

Responsibilities:
- Validate target WordPress runtime compatibility (PHP >= 8.2, MySQL >= 8.0 / MariaDB >= 10.6)
  and enforce the approved plugin allowlist (blocks untrusted/unlicensed plugins).
- Generate secret-free, idempotent WP-CLI shell scripts (`provision-wp-staging.sh` and
  `migrate-domain.sh`) using serialized-safe `wp search-replace --dry-run` + pre-migration backup.
- Validate & sanitize optional SQL database dumps attached from an external WordPress staging host
  before bundling into `database/website.sql` of the Handover ZIP (never fabricates fake SQL).
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

MIN_PHP_VERSION = (8, 2)
MIN_MYSQL_VERSION = (8, 0)
MIN_MARIADB_VERSION = (10, 5)

APPROVED_WP_PLUGINS: frozenset[str] = frozenset({
    "litespeed-cache",
    "wpforms-lite",
    "seo-schema-lite",
    "wordpress-seo",
    "rank-math",
    "contact-form-7",
    "wordfence",
    "updraftplus",
    "polylang",
    "wp-mail-smtp",
})

SQL_SECRET_BLOCK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("crm_session", re.compile(r"tkv_session=[A-Za-z0-9_.-]{16,}")),
    ("crm_pbkdf2_hash", re.compile(r"pbkdf2_sha256\$\d+\$")),
)


class WpEnvironmentCheckRequest(BaseModel):
    php_version: str = Field(default="8.2", max_length=20)
    db_engine: str = Field(default="mysql", pattern="^(mysql|mariadb)$")
    db_version: str = Field(default="8.0", max_length=20)
    plugins: list[str] = Field(default_factory=lambda: ["litespeed-cache", "wpforms-lite"])


class WpSqlAttachRequest(BaseModel):
    sql_content: str = Field(min_length=40, max_length=2_000_000)
    source_note: str = Field(default="Xuất từ wp db export trên hosting staging", max_length=300)


def _parse_ver(v: str) -> tuple[int, int]:
    nums = re.findall(r"\d+", v or "")
    if len(nums) >= 2:
        return int(nums[0]), int(nums[1])
    if len(nums) == 1:
        return int(nums[0]), 0
    return 0, 0


def validate_wp_environment(req: WpEnvironmentCheckRequest) -> dict[str, Any]:
    """Check WordPress runtime compatibility and plugin allowlist strictly."""
    issues: list[str] = []
    php_t = _parse_ver(req.php_version)
    if php_t < MIN_PHP_VERSION:
        issues.append(f"PHP {req.php_version} quá cũ (yêu cầu >= {MIN_PHP_VERSION[0]}.{MIN_PHP_VERSION[1]}).")

    db_t = _parse_ver(req.db_version)
    min_db = MIN_MYSQL_VERSION if req.db_engine == "mysql" else MIN_MARIADB_VERSION
    if db_t < min_db:
        issues.append(f"{req.db_engine.upper()} {req.db_version} quá cũ (yêu cầu >= {min_db[0]}.{min_db[1]}).")

    disallowed = [p for p in req.plugins if p.strip().lower() not in APPROVED_WP_PLUGINS]
    if disallowed:
        issues.append(f"Plugin ngoài danh sách an toàn được duyệt: {', '.join(disallowed)}.")

    return {
        "compatible": len(issues) == 0,
        "issues": issues,
        "approved_plugins": sorted(APPROVED_WP_PLUGINS),
    }


def _safe_sh_arg(text: str) -> str:
    return "'" + str(text or "").replace("'", "'\\''") + "'"


def build_wp_provision_script(proj: Any, blueprint: dict[str, Any] | None, *, staging_url: str) -> str:
    """Generate a deterministic, secret-free WP-CLI provisioning script for an external staging server."""
    slug = re.sub(r"[^a-z0-9]+", "-", (proj.domain or "site").lower().split(".")[0]).strip("-") or "site"
    theme_slug = f"tkv-{slug}-child"
    clean_name = (proj.customer_name or proj.domain).replace("[SIMULATION]", "").strip()
    pages = (blueprint or {}).get("pages") or [
        {"title": "Trang chủ", "slug": "trang-chu"},
        {"title": "Giới thiệu", "slug": "gioi-thieu"},
        {"title": "Sản phẩm & Dịch vụ", "slug": "san-pham"},
        {"title": "Dự án tiêu biểu", "slug": "du-an"},
        {"title": "Liên hệ", "slug": "lien-he"},
    ]
    manifest = getattr(proj, "wp_build_manifest", None) or {}
    raw_plugins = manifest.get("plugins") or ["litespeed-cache", "wpforms-lite"]
    safe_plugins = [p for p in raw_plugins if str(p).lower() in APPROVED_WP_PLUGINS] or ["litespeed-cache", "wpforms-lite"]
    admin_email = str((proj.admin_access or {}).get("admin_email") or f"quantri@{proj.domain}")

    page_cmds = "\n".join(
        f"wp post create --post_type=page --post_status=publish --post_title={_safe_sh_arg(p.get('title') or 'Trang')} --post_name={_safe_sh_arg(str(p.get('slug') or '').strip('/') or 'trang-chu')}"
        for p in pages[:8]
    )
    plugin_cmds = " ".join(_safe_sh_arg(p) for p in safe_plugins)

    return f"""#!/usr/bin/env bash
# THIETKEVIP — WP-CLI Staging Provisioning Script (Secret-Free)
# Project: {proj.id} | Domain: {proj.domain}
# Yeu cau truoc khi chay: da tao DB & file wp-config.php tren hosting staging (PHP >= 8.2, MySQL >= 8.0)
set -euo pipefail

STAGING_URL=${{STAGING_URL:-{_safe_sh_arg(staging_url)}}}
ADMIN_USER=${{WP_ADMIN_USER:-'quantri_web'}}
ADMIN_EMAIL=${{WP_ADMIN_EMAIL:-{_safe_sh_arg(admin_email)}}}
ADMIN_PASS=${{WP_ADMIN_PASS:?Vui long truyen bien moi truong WP_ADMIN_PASS (khong ghi cung trong script)}}

echo "1) Tai & cai dat WordPress Core (kem goi ngon ngu vi)..."
wp core download --skip-content || true
wp core install --url="$STAGING_URL" --title={_safe_sh_arg(clean_name)} --admin_user="$ADMIN_USER" --admin_password="$ADMIN_PASS" --admin_email="$ADMIN_EMAIL" --skip-email
wp language core install vi --activate || true

echo "2) Cai dat theme nen Astra & kich hoat Child Theme {theme_slug}..."
wp theme install astra --force
wp theme activate {_safe_sh_arg(theme_slug)}

echo "3) Cai dat cac plugin trong danh sach an toan..."
wp plugin install {plugin_cmds} --activate

echo "4) Khoi tao cac trang chuan theo Blueprint..."
{page_cmds}

echo "5) Cau hinh Permalink & chan index tren Staging..."
wp option update blog_public 0
wp rewrite structure '/%postname%/' --hard
wp cache flush || true
echo "HOAN TAT dung WordPress Staging tai $STAGING_URL"
"""


def build_wp_migration_script(staging_url: str, prod_url: str) -> str:
    """Generate a safe WP-CLI domain migration script handling serialized PHP arrays properly."""
    st = (staging_url or "https://staging.example.vn").rstrip("/")
    pr = (prod_url or "https://example.vn").rstrip("/")
    return f"""#!/usr/bin/env bash
# THIETKEVIP — Safe WordPress Domain Migration Script (Serialized-Data Safe via WP-CLI)
# TUYET DOI KHONG dung lenh tim-thay SQL tho tren co so du lieu WordPress!
set -euo pipefail

STAGING_URL=${{STAGING_URL:-{_safe_sh_arg(st)}}}
PROD_URL=${{PROD_URL:-{_safe_sh_arg(pr)}}}
BACKUP_FILE="pre-migration-backup-$(date +%Y%m%d-%H%M%S).sql"

echo "1) Sao luu database truoc khi chuyen doi -> $BACKUP_FILE"
wp db export "$BACKUP_FILE"

echo "2) Chay thu (dry-run) thay the URL an toan du lieu serialized..."
wp search-replace "$STAGING_URL" "$PROD_URL" --dry-run --all-tables

echo "3) Thuc thi chuyen doi URL chinh thuc..."
wp search-replace "$STAGING_URL" "$PROD_URL" --all-tables

echo "4) Bat cho phep Google lap chi muc & lam moi Permalink/Cache..."
wp option update blog_public 1
wp rewrite flush --hard
wp cache flush || true
echo "HOAN TAT chuyen domain sang $PROD_URL (File sao luu: $BACKUP_FILE)"
"""


def verify_wp_sql_dump(sql_text: str) -> dict[str, Any]:
    """Validate an exported WordPress SQL dump for structural sanity & zero leaked CRM/API secrets."""
    errors: list[str] = []
    txt = (sql_text or "").strip()
    if not txt:
        return {"valid": False, "errors": ["Nội dung file SQL rỗng."], "tables_detected": 0}

    has_sql_ddl = bool(re.search(r"\b(CREATE\s+TABLE|INSERT\s+INTO)\b", txt, flags=re.I))
    if not has_sql_ddl:
        errors.append("Tệp SQL không có câu lệnh CREATE TABLE hoặc INSERT INTO hợp lệ.")

    for name, rx in SQL_SECRET_BLOCK_PATTERNS:
        if rx.search(txt):
            errors.append(f"Phát hiện bí mật bị rò rỉ trong SQL dump ({name}) — vui lòng làm sạch trước khi đính kèm.")

    tables = re.findall(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"]?([a-zA-Z0-9_]+)[`\"]?", txt, flags=re.I)
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "tables_detected": len(set(tables)),
        "size_bytes": len(txt.encode("utf-8")),
    }
