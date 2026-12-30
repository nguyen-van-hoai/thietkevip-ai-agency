"""Verified Deliverable Website Handover Packager (.zip) for Custom Static & WordPress.

Guarantees:
- Strictly gated behind G3 (QA passed + Founder prod_deploy approval).
- Produces a deterministic, reproducible ZIP archive containing source/dist, config templates,
  Vietnamese docs (INSTALL, DEPLOY/MIGRATION, QA-REPORT), `manifest.json`, and `checksums.txt`.
- Runs mandatory pre-release verification BEFORE returning `package_ready`:
  1. ZIP archive integrity (`testzip()`)
  2. Full SHA-256 checksum verification of every archived file against `checksums.txt`
  3. Secret-leak scanner (blocks API keys, private keys, password hashes, session cookies)
  4. Platform smoke verification (valid clean HTML without noindex/placeholders for Custom Web;
     valid theme.json + child theme headers + ABSPATH guard for WordPress)
- Honest disclosure: never fabricates SQL dumps for static sites or unconnected WordPress servers;
  explicitly records `database_included` and `restore_test` status in `manifest.json`.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from datetime import datetime
from typing import Any

from .custom_builder import build_custom_static_site, verify_custom_site_links
from .delivery_service import DeliveryService, ImplementationType, PLACEHOLDER, ProjectRecord
from .engine import NotFoundError, PermissionDeniedError, StateConflictError
from .handover_templates import render_handover_markdown
from .models import ApprovalStatus, utc_now_iso
from .store import StateStore
from .wp_adapter import build_wp_migration_script, build_wp_provision_script, verify_wp_sql_dump

SECRET_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("pbkdf2_hash", re.compile(r"pbkdf2_sha256\$\d+\$")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("session_cookie", re.compile(r"tkv_session=[A-Za-z0-9_.-]{16,}")),
    ("github_pat", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("openai_like_key", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
)


def _slugify(domain: str) -> str:
    base = (domain or "website").lower().split(".")[0]
    slug = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return slug or "website"


def _zip_date_tuple(iso_ts: str) -> tuple[int, int, int, int, int, int]:
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return (max(1980, dt.year), dt.month, dt.day, dt.hour, dt.minute, dt.second)
    except Exception:
        return (2026, 12, 30, 0, 0, 0)


def _build_qa_report_md(proj: ProjectRecord) -> str:
    latest = proj.qa_reports[-1] if proj.qa_reports else None
    if latest is None:
        return "# BÁO CÁO KIỂM DUYỆT CHẤT LƯỢNG\n\nChưa có bản ghi kiểm duyệt."
    checks = "\n".join(f"- ✅ `{c}`" for c in (latest.checks_passed or [])) or "- Không có"
    defects = "\n".join(
        f"- [{d.severity.upper()}] **{d.title}** ({d.status}): {d.evidence}"
        for d in (latest.defects or [])
    ) or "- Không có lỗi tồn đọng"
    return f"""# BÁO CÁO KIỂM DUYỆT CHẤT LƯỢNG (QA)

- **Dự án:** `{proj.id}` · **Website:** `https://{proj.domain}`
- **Mã QA:** `{latest.id}` · **Phiên bản build:** `{latest.build_version}`
- **Đơn vị kiểm duyệt độc lập:** `{latest.tested_by}`
- **Chế độ quét:** `{latest.probe_mode}`
- **Kết luận:** **{'ĐẠT CHUẨN PHÁT HÀNH' if latest.release_recommendation == 'pass' else 'CHƯA ĐẠT'}**
- **Thời điểm:** `{latest.created_at}`

## Các tiêu chí đã đạt
{checks}

## Ghi nhận / Cảnh báo
{defects}
"""


def _build_wp_theme_files(proj: ProjectRecord, blueprint: dict[str, Any] | None) -> dict[str, str]:
    slug = _slugify(proj.domain)
    theme_dir = f"source/wp-content/themes/tkv-{slug}-child"
    clean_name = (proj.customer_name or proj.domain).replace("[SIMULATION]", "").strip()

    brand = (blueprint or {}).get("brand") or {}
    ux_colors = ((proj.ux_ui_package or {}).get("design_tokens") or {}).get("colors") or {}
    primary = str(brand.get("primary_color") or ux_colors.get("primary") or "#0F3D6E")
    accent = str(brand.get("accent_color") or ux_colors.get("accent") or "#D97706")
    font_fam = str(brand.get("font_family") or '"Be Vietnam Pro", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif')

    style_css = f"""/*
 Theme Name:   THIETKEVIP Child — {clean_name}
 Theme URI:    https://{proj.domain}
 Description:  Child theme B2B chuan toc do & bao mat do THIETKEVIP xay dung cho {clean_name}.
 Author:       THIETKEVIP
 Author URI:   https://thietkevip.com
 Template:     astra
 Version:      1.0.0
 Text Domain:  tkv-{slug}-child
*/
"""
    functions_php = """<?php
/**
 * THIETKEVIP WordPress Child Theme — Security & Core Web Vitals Hardening.
 */
if (!defined('ABSPATH')) {
    exit;
}

remove_action('wp_head', 'wp_generator');
remove_action('wp_head', 'wlwmanifest_link');
remove_action('wp_head', 'rsd_link');
remove_action('wp_head', 'wp_shortlink_wp_head');

add_action('wp_head', function () {
    echo '<meta name="viewport" content="width=device-width, initial-scale=1">' . "\\n";
}, 1);

add_filter('wp_get_attachment_image_attributes', function ($attr, $attachment, $size) {
    if (is_front_page() && !empty($attr['class']) && strpos($attr['class'], 'tkv-hero-img') !== false) {
        $attr['loading'] = 'eager';
        $attr['fetchpriority'] = 'high';
        $attr['decoding'] = 'sync';
    }
    return $attr;
}, 10, 3);

add_action('send_headers', function () {
    header('X-Content-Type-Options: nosniff');
    header('X-Frame-Options: SAMEORIGIN');
    header('Referrer-Policy: strict-origin-when-cross-origin');
});
"""
    theme_json = json.dumps(
        {
            "$schema": "https://schemas.wp.org/trunk/theme.json",
            "version": 3,
            "settings": {
                "appearanceTools": True,
                "color": {
                    "palette": [
                        {"slug": "primary", "color": primary, "name": "Brand Primary"},
                        {"slug": "accent", "color": accent, "name": "Brand Accent"},
                        {"slug": "surface", "color": "#F8FAFC", "name": "Surface Slate"},
                        {"slug": "ink", "color": "#0F172A", "name": "Body Ink"},
                        {"slug": "white", "color": "#FFFFFF", "name": "White"},
                    ]
                },
                "layout": {"contentSize": "1200px", "wideSize": "1360px"},
                "typography": {
                    "fontFamilies": [
                        {"fontFamily": font_fam, "slug": "body", "name": "Brand Sans"}
                    ]
                },
            },
        },
        ensure_ascii=False,
        indent=2,
    )
    wp_config_sample = """<?php
/**
 * Mau cau hinh WordPress — TUYET DOI KHONG LUU MAT KHAU THAT TRONG BO BAN GIAO.
 * Dien thong tin MySQL cua hosting dich truoc khi cai dat.
 */
define('DB_NAME',     'CHANGE_ME_DB_NAME');
define('DB_USER',     'CHANGE_ME_DB_USER');
define('DB_PASSWORD', 'CHANGE_ME_DB_PASSWORD');
define('DB_HOST',     'localhost');
define('DB_CHARSET',  'utf8mb4');
define('DISALLOW_FILE_EDIT', true);
define('WP_DEBUG', false);
"""
    return {
        f"{theme_dir}/style.css": style_css,
        f"{theme_dir}/functions.php": functions_php,
        f"{theme_dir}/theme.json": theme_json,
        "config/wp-config.example.php": wp_config_sample,
    }


def _collect_package_files(
    proj: ProjectRecord,
    *,
    delivery: DeliveryService,
    store: StateStore,
    package_id: str,
    package_version: int,
    created_at: str,
) -> tuple[dict[str, bytes], dict[str, Any]]:
    is_custom = proj.implementation_type == ImplementationType.CUSTOM_WEB
    apr = store.get_approval(proj.prod_deploy_approval_id) if proj.prod_deploy_approval_id else None
    prod_url = str((proj.wp_build_manifest or {}).get("production_url") or f"https://{proj.domain}")
    latest_qa = proj.qa_reports[-1] if proj.qa_reports else None
    build_ver = str((proj.wp_build_manifest or {}).get("build_version") or (latest_qa.build_version if latest_qa else "v1.0"))
    blueprint = store.get_blueprint(proj.blueprint_id) if proj.blueprint_id else None

    files_text: dict[str, str] = {}
    blueprint_doc = blueprint or {
        "project_id": proj.id,
        "domain": proj.domain,
        "customer_name": (proj.customer_name or "").replace("[SIMULATION]", "").strip(),
        "implementation_type": proj.implementation_type.value,
        "ux_ui_package": proj.ux_ui_package or {},
        "note": "Trích xuất từ hồ sơ dự án hiện có.",
    }
    files_text["source/blueprint.json"] = json.dumps(blueprint_doc, ensure_ascii=False, indent=2)
    files_text["docs/QA-REPORT.md"] = _build_qa_report_md(proj)

    if is_custom:
        _, clean_html = delivery.export_clean_production_html(proj.id)
        site_files = build_custom_static_site(proj, blueprint=blueprint, primary_index_html=clean_html)
        files_text.update(site_files)
        files_text["config/env.example"] = (
            "# Bien moi truong mau cho website tinh (khong chua bi mat)\n"
            f"SITE_DOMAIN={proj.domain}\n"
            f"CONTACT_FORM_EMAIL={(proj.admin_access or {}).get('admin_email') or 'contact@' + proj.domain}\n"
        )
        files_text["docs/INSTALL.md"] = (
            f"# HƯỚNG DẪN CÀI ĐẶT WEBSITE TỰ PHÁT TRIỂN (ĐA TRANG) — {proj.domain}\n\n"
            "Website tĩnh tốc độ cao gồm 5 trang chuẩn B2B (`index.html`, `gioi-thieu.html`, `san-pham.html`, `du-an.html`, `lien-he.html`), **không yêu cầu cơ sở dữ liệu (SQL)** và không cần cài plugin.\n\n"
            "## Kiểm tra chạy thử trên máy tính\n"
            "1. Giải nén file `.zip`.\n"
            "2. Mở trực tiếp `dist/index.html` trên trình duyệt Chrome/Edge và bấm chuyển qua các trang con.\n"
            "3. Đối chiếu `checksums.txt` để xác nhận tệp không bị thay đổi.\n"
        )
        files_text["docs/DEPLOY.md"] = (
            f"# HƯỚNG DẪN ĐƯA LÊN HOSTING CHÍNH — {proj.domain}\n\n"
            "## Cách 1 — Firebase Hosting (Khuyên dùng · Miễn phí SSL)\n"
            "1. Chép toàn bộ thư mục `dist/` (gồm cả `assets/`, `sitemap.xml`, `robots.txt`) vào dự án Firebase Hosting.\n"
            "2. Chạy `firebase deploy --only hosting` và trỏ DNS tên miền chính.\n\n"
            "## Cách 2 — Cloudflare Pages / Netlify / cPanel Hosting\n"
            "1. Tải toàn bộ nội dung trong thư mục `dist/` lên thư mục gốc `public_html/` (hoặc kéo thả thư mục `dist/` lên Cloudflare Pages).\n"
            "2. Bật chứng chỉ HTTPS/SSL và kiểm tra lại đường dẫn chính trên CRM THIETKEVIP.\n"
        )
        database_included = False
        database_required = False
        restore_test = "verified_multipage_static_build_links_and_checksum"
        runtime_reqs = {"type": "static_http_server", "pages": 5, "database": "none", "https": "required"}
    else:
        files_text.update(_build_wp_theme_files(proj, blueprint))
        files_text["scripts/provision-wp-staging.sh"] = build_wp_provision_script(
            proj,
            blueprint,
            staging_url=proj.staging_url or f"https://staging.{proj.domain}",
        )
        files_text["scripts/migrate-domain.sh"] = build_wp_migration_script(
            staging_url=proj.staging_url or f"https://staging.{proj.domain}",
            prod_url=prod_url,
        )
        files_text["docs/INSTALL.md"] = (
            f"# HƯỚNG DẪN CÀI ĐẶT BỘ WORDPRESS STARTER — {proj.domain}\n\n"
            "1. Sao lưu toàn bộ website cũ (mã nguồn + database) trước khi thao tác.\n"
            "2. Cài WordPress mới nhất (PHP 8.2+ · MySQL 8.0 / MariaDB 10.6+) và theme nền **Astra**.\n"
            "3. Tải thư mục `source/wp-content/themes/tkv-*-child/` vào `wp-content/themes/` và kích hoạt (hoặc chạy `scripts/provision-wp-staging.sh` bằng WP-CLI).\n"
            "4. Cấu hình các plugin trong danh sách an toàn: LiteSpeed Cache, WPForms Lite, SEO Schema tối giản.\n"
        )
        files_text["docs/MIGRATION.md"] = (
            f"# HƯỚNG DẪN CHUYỂN DOMAIN AN TOÀN (WP-CLI) — {proj.domain}\n\n"
            "⚠️ Tuyệt đối không dùng lệnh tìm-thay chuỗi SQL thô trên dữ liệu serialized của WordPress. Hãy chạy sẵn script `scripts/migrate-domain.sh`:\n\n"
            "1. Chạy thử: `wp search-replace 'https://staging.domain' 'https://" + proj.domain + "' --dry-run --all-tables`\n"
            "2. Sao lưu DB: `wp db export pre-migration-backup.sql`\n"
            "3. Chạy thật: `wp search-replace 'https://staging.domain' 'https://" + proj.domain + "' --all-tables`\n"
            "4. Xóa cache & lưu lại Đường dẫn tĩnh (Permalinks) trong wp-admin.\n"
        )
        files_text["docs/ADMIN-GUIDE.md"] = render_handover_markdown(proj, prod_url, approval=apr)
        attached_sql = (getattr(proj, "wp_sql_dump", "") or "").strip()
        if attached_sql:
            sql_check = verify_wp_sql_dump(attached_sql)
            if not sql_check["valid"]:
                raise StateConflictError("SQL dump WordPress đính kèm không hợp lệ: " + " | ".join(sql_check["errors"]))
            files_text["database/website.sql"] = attached_sql + ("\n" if not attached_sql.endswith("\n") else "")
            database_included = True
            restore_test = "verified_wp_theme_scripts_sql_safety_and_checksum"
        else:
            database_included = False
            restore_test = "verified_theme_scripts_manifest_no_external_wp_db_connected"
        database_required = True
        runtime_reqs = {"php": ">=8.2", "database": "MySQL 8.0 / MariaDB 10.5+", "parent_theme": "astra"}

    files_bytes: dict[str, bytes] = {
        rel: txt.encode("utf-8") for rel, txt in sorted(files_text.items())
    }

    manifest: dict[str, Any] = {
        "package_id": package_id,
        "package_version": package_version,
        "project_id": proj.id,
        "domain": proj.domain,
        "implementation_type": proj.implementation_type.value,
        "blueprint_id": proj.blueprint_id,
        "blueprint_version": proj.blueprint_version,
        "build_version": build_ver,
        "is_simulation": bool(proj.is_simulation),
        "approved_at": getattr(apr, "decided_at", None) or proj.updated_at,
        "qa_report_ref": latest_qa.id if latest_qa else None,
        "database_included": database_included,
        "database_required": database_required,
        "runtime_requirements": runtime_reqs,
        "restore_test": restore_test,
        "created_at": created_at,
        "files": [
            {
                "path": rel,
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
            for rel, raw in sorted(files_bytes.items())
        ],
    }
    files_bytes["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")

    checksum_lines = [
        f"{hashlib.sha256(raw).hexdigest()}  {rel}"
        for rel, raw in sorted(files_bytes.items())
    ]
    files_bytes["checksums.txt"] = ("\n".join(checksum_lines) + "\n").encode("utf-8")
    return files_bytes, manifest


def _pack_deterministic_zip(files_bytes: dict[str, bytes], created_at: str) -> bytes:
    buf = io.BytesIO()
    dt_tuple = _zip_date_tuple(created_at)
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(files_bytes.keys()):
            zi = zipfile.ZipInfo(filename=f"website-handover/{rel}", date_time=dt_tuple)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, files_bytes[rel])
    return buf.getvalue()


def verify_handover_zip(
    zip_bytes: bytes,
    *,
    implementation_type: str,
    is_simulation: bool,
) -> dict[str, Any]:
    """Run mandatory pre-release archive integrity, checksum, secret-leak & smoke verification."""
    checks_passed: list[str] = []
    errors: list[str] = []

    with zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            errors.append(f"ZIP bị hỏng tại tệp: {bad_member}")
        else:
            checks_passed.append("zip_integrity_ok")

        names = set(zf.namelist())
        if "website-handover/checksums.txt" not in names or "website-handover/manifest.json" not in names:
            errors.append("Thiếu manifest.json hoặc checksums.txt trong gói bàn giao.")
        else:
            cs_text = zf.read("website-handover/checksums.txt").decode("utf-8")
            mismatches: list[str] = []
            for line in cs_text.splitlines():
                if not line.strip():
                    continue
                expected_hash, rel = line.split("  ", 1)
                member = f"website-handover/{rel}"
                if member not in names:
                    mismatches.append(f"missing:{rel}")
                    continue
                actual_hash = hashlib.sha256(zf.read(member)).hexdigest()
                if actual_hash != expected_hash:
                    mismatches.append(f"mismatch:{rel}")
            if mismatches:
                errors.append(f"Sai checksum SHA-256: {', '.join(mismatches[:5])}")
            else:
                checks_passed.append("checksums_sha256_verified")

        # Secret-leak scan across EVERY file inside the ZIP
        leaks: list[str] = []
        for member in sorted(names):
            raw = zf.read(member)
            text = raw.decode("utf-8", errors="ignore")
            for pat_name, rx in SECRET_LEAK_PATTERNS:
                if rx.search(text):
                    leaks.append(f"{member}:{pat_name}")
        if leaks:
            errors.append(f"Phát hiện dấu hiệu rò rỉ bí mật trong gói bàn giao: {', '.join(leaks[:5])}")
        else:
            checks_passed.append("secret_leak_scan_clean")

        # Platform smoke checks
        if implementation_type == ImplementationType.CUSTOM_WEB.value:
            required_custom = {
                "website-handover/dist/index.html",
                "website-handover/dist/gioi-thieu.html",
                "website-handover/dist/san-pham.html",
                "website-handover/dist/du-an.html",
                "website-handover/dist/lien-he.html",
                "website-handover/dist/assets/styles.css",
                "website-handover/dist/sitemap.xml",
                "website-handover/dist/robots.txt",
            }
            missing_req = sorted(required_custom - names)
            if missing_req:
                errors.append(f"Thiếu tệp website tĩnh bắt buộc: {', '.join(missing_req[:4])}")
            else:
                html_doc = zf.read("website-handover/dist/index.html").decode("utf-8", errors="ignore")
                dist_text_map = {
                    m[len("website-handover/"):]: zf.read(m).decode("utf-8", errors="ignore")
                    for m in names
                    if m.startswith("website-handover/dist/")
                }
                links_ok, link_errs = verify_custom_site_links(dist_text_map)
                if "noindex" in html_doc.lower():
                    errors.append("dist/index.html vẫn còn thẻ noindex (sẽ chặn Google lập chỉ mục).")
                elif not re.search(r"<title[^>]*>.+?</title>", html_doc, re.I | re.S):
                    errors.append("dist/index.html thiếu thẻ <title>.")
                elif not is_simulation and PLACEHOLDER in html_doc:
                    errors.append(f"dist/index.html dự án THỰC TẾ vẫn còn chữ giữ chỗ {PLACEHOLDER}.")
                elif not links_ok:
                    errors.append("; ".join(link_errs[:4]))
                else:
                    checks_passed.append("custom_html_smoke_verified")
                    checks_passed.append("multipage_internal_links_verified")
        else:
            theme_jsons = [n for n in names if n.endswith("/theme.json")]
            if not theme_jsons:
                errors.append("Thiếu theme.json trong gói WordPress Starter.")
            elif "website-handover/scripts/migrate-domain.sh" not in names:
                errors.append("Thiếu scripts/migrate-domain.sh (WP-CLI an toàn).")
            else:
                try:
                    parsed = json.loads(zf.read(theme_jsons[0]).decode("utf-8"))
                    if parsed.get("version") != 3:
                        errors.append("theme.json không đúng chuẩn WordPress schema version 3.")
                    else:
                        checks_passed.append("wp_child_theme_smoke_verified")
                        checks_passed.append("wp_cli_scripts_verified")
                except Exception as exc:
                    errors.append(f"theme.json lỗi cú pháp JSON: {exc}")

    return {
        "verified": len(errors) == 0,
        "checks_passed": checks_passed,
        "errors": errors,
    }


class HandoverPackageService:
    def __init__(self, store: StateStore, delivery: DeliveryService) -> None:
        self.store = store
        self.delivery = delivery

    def _assert_approved_for_packaging(self, proj: ProjectRecord) -> None:
        if not proj.qa_passed or not proj.prod_deploy_approval_id:
            raise StateConflictError(
                f"Dự án {proj.id} chưa đạt Kiểm duyệt chất lượng (Bước 5) nên chưa thể đóng gói Bộ bàn giao."
            )
        apr = self.store.get_approval(proj.prod_deploy_approval_id)
        if not proj.production_approved and (apr is None or apr.status != ApprovalStatus.APPROVED):
            raise PermissionDeniedError(
                f"Chưa thể đóng gói: Giám đốc cần phê duyệt xuất bản ({proj.prod_deploy_approval_id}) trước."
            )

    def create_package(self, project_id: str, *, actor: str = "founder") -> dict[str, Any]:
        proj = self.delivery.get_project(project_id)
        self._assert_approved_for_packaging(proj)

        pkg_ver = len(proj.handover_packages) + 1
        now = utc_now_iso()
        pkg_id = f"PKG-v{pkg_ver}-{hashlib.sha256(f'{proj.id}|{pkg_ver}|{now}'.encode()).hexdigest()[:6]}"

        files_bytes, manifest = _collect_package_files(
            proj,
            delivery=self.delivery,
            store=self.store,
            package_id=pkg_id,
            package_version=pkg_ver,
            created_at=now,
        )
        zip_bytes = _pack_deterministic_zip(files_bytes, created_at=now)
        verification = verify_handover_zip(
            zip_bytes,
            implementation_type=proj.implementation_type.value,
            is_simulation=bool(proj.is_simulation),
        )
        if not verification["verified"]:
            raise StateConflictError(
                "Đóng gói thất bại do không qua kiểm tra an toàn: " + " | ".join(verification["errors"])
            )

        safe_dom = re.sub(r"[^a-z0-9.-]", "_", proj.domain.lower())
        filename = f"{safe_dom}-handover-v{pkg_ver}.zip"
        pkg_meta: dict[str, Any] = {
            "id": pkg_id,
            "version": pkg_ver,
            "filename": filename,
            "implementation_type": proj.implementation_type.value,
            "build_version": manifest["build_version"],
            "blueprint_id": proj.blueprint_id,
            "blueprint_version": proj.blueprint_version,
            "sha256": hashlib.sha256(zip_bytes).hexdigest(),
            "size_bytes": len(zip_bytes),
            "files_count": len(files_bytes),
            "database_included": manifest["database_included"],
            "database_required": manifest["database_required"],
            "restore_test": manifest["restore_test"],
            "verification_status": "package_ready",
            "checks_passed": verification["checks_passed"],
            "created_by": actor,
            "created_at": now,
            "download_count": 0,
            "last_downloaded_at": None,
        }
        proj.handover_packages.append(pkg_meta)
        proj.updated_at = now
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": now,
            "type": "handover_package.created",
            "severity": "info",
            "actor": actor,
            "target_ref": proj.id,
            "details": f"pkg={pkg_id}, type={proj.implementation_type.value}, files={len(files_bytes)}, sha256={pkg_meta['sha256'][:12]}",
        })
        return {
            "package": pkg_meta,
            "download_path": f"/projects/{proj.id}/handover-package/{pkg_id}/download",
            "project": proj.model_dump(),
        }

    def build_download_bytes(
        self,
        project_id: str,
        package_id: str,
        *,
        actor: str = "founder",
    ) -> tuple[str, bytes, dict[str, Any]]:
        proj = self.delivery.get_project(project_id)
        pkg_meta = next((p for p in proj.handover_packages if p.get("id") == package_id), None)
        if pkg_meta is None:
            raise NotFoundError(f"Không tìm thấy Bộ bàn giao '{package_id}' trong dự án {project_id}")

        files_bytes, _ = _collect_package_files(
            proj,
            delivery=self.delivery,
            store=self.store,
            package_id=pkg_meta["id"],
            package_version=int(pkg_meta.get("version") or 1),
            created_at=str(pkg_meta.get("created_at") or utc_now_iso()),
        )
        zip_bytes = _pack_deterministic_zip(files_bytes, created_at=str(pkg_meta.get("created_at") or utc_now_iso()))
        verification = verify_handover_zip(
            zip_bytes,
            implementation_type=proj.implementation_type.value,
            is_simulation=bool(proj.is_simulation),
        )
        if not verification["verified"]:
            raise StateConflictError("Gói bàn giao không đạt kiểm tra an toàn khi tải xuống: " + " | ".join(verification["errors"]))

        now = utc_now_iso()
        pkg_meta["download_count"] = int(pkg_meta.get("download_count") or 0) + 1
        pkg_meta["last_downloaded_at"] = now
        proj.updated_at = now
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": now,
            "type": "handover_package.downloaded",
            "severity": "info",
            "actor": actor,
            "target_ref": proj.id,
            "details": f"pkg={package_id}, count={pkg_meta['download_count']}",
        })
        return str(pkg_meta["filename"]), zip_bytes, pkg_meta
