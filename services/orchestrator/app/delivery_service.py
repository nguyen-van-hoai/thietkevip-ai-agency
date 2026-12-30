"""Phase 4–5 Delivery Engine: WF05 Onboarding, WF06 PM, WF07 UX/UI, WF08 Staging (WordPress / Custom Web), WF09 Live QA & Handover.

Enforces hard production gates (Master Plan §4, §9, §21, §22):
- WF07 requires brief_approved == True.
- WF08 requires design_frozen == True (staging only; never live production URL).
- WF09 requires actor == 'A09' (independent QA; A07 developer cannot self-approve)
  and performs real live HTTP/SSL/HTML verification of the staging target
  (skipping live probe is strictly forbidden for commercial projects and opt-in only for simulations).
- Production handover requires Founder-approved 'prod_deploy' Approval Gate.
"""
from __future__ import annotations

import hashlib
import re
import time
from enum import Enum
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field

from .audit_bridge import AuditInputError, safe_http_get, validate_public_url
from .crm_models import LeadStatus, normalize_domain
from .demo_service import PLACEHOLDER, inject_demo_header_guard, render_demo_html
from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .handover_templates import (
    build_handover_gdocs_batch,
    build_handover_visual_specs,
    build_project_brief_gdocs_batch,
    build_project_brief_visual_specs,
    build_ux_ui_spec_gdocs_batch,
    build_ux_ui_spec_visual_specs,
    render_handover_markdown,
    render_project_brief_markdown,
    render_ux_ui_spec_markdown,
)
from .maintenance_service import inspect_ssl_expiry
from .models import AgentId, ApprovalStatus, Priority, TaskCreateRequest, utc_now_iso
from .store import StateStore
from .workspace_bridge import (
    create_project_drive_workspace,
    create_proposal_gmail_draft,
    create_proposal_google_doc,
    is_workspace_cli_available,
)


class ImplementationType(str, Enum):
    WORDPRESS = "wordpress"
    CUSTOM_WEB = "custom_web"


IMPLEMENTATION_LABELS_VI: dict[str, str] = {
    "wordpress": "WordPress (tự quản trị bài viết)",
    "custom_web": "Website tự phát triển (tốc độ cao, phí hosting ~0 ₫)",
}

_WP_FATAL_PATTERNS: tuple[tuple[str, str], ...] = (
    ("error establishing a database connection", "Lỗi kết nối cơ sở dữ liệu WordPress"),
    ("briefly unavailable for scheduled maintenance", "Website đang kẹt màn hình bảo trì WordPress"),
    ("there has been a critical error on this website", "WordPress gặp lỗi nghiêm trọng (Critical Error)"),
    ("fatal error:", "Lỗi PHP Fatal Error hiển thị ra trang"),
    ("parse error:", "Lỗi cú pháp PHP hiển thị ra trang"),
)


def _friendly_network_error(exc: Exception) -> str:
    msg = str(exc or "").strip()
    low = msg.lower()
    if any(k in low for k in ("getaddrinfo", "name or service not known", "nodename nor servname", "temporary failure in name resolution", "nxdomain")):
        return "Không tìm thấy tên miền trên DNS (máy chủ chạy thử chưa được cấu hình hoặc sai đường dẫn)"
    if isinstance(exc, httpx.TimeoutException) or "timed out" in low or "timeout" in low:
        return "Quá thời gian kết nối (>15 giây — máy chủ chạy thử không phản hồi)"
    if "ssl" in low or "certificate" in low or "tls" in low:
        return "Lỗi chứng chỉ bảo mật HTTPS/SSL khi kết nối tới bản chạy thử"
    if "refused" in low or "connect" in low:
        return "Máy chủ từ chối kết nối tới bản chạy thử"
    return msg or "Không thể kết nối tới bản chạy thử"


def resolve_demo_pack_html(pack: dict[str, Any]) -> str:
    """Resolve renderable guarded HTML for a Stage 1 Demo Pack."""
    html_doc = str(pack.get("html_content") or "")
    if not html_doc:
        lp = pack.get("local_path")
        if lp and Path(lp).exists():
            html_doc = Path(lp).read_text(encoding="utf-8")
        elif pack.get("content") and pack.get("profile"):
            prof = {
                **pack["profile"],
                "domain": pack.get("domain") or "",
                "final_url": pack.get("source_url") or f"https://{pack.get('domain') or ''}",
            }
            html_doc = render_demo_html(
                pack["content"],
                prof,
                str(pack.get("expires_at") or utc_now_iso()),
                color_override=str(pack.get("color_override") or ""),
                layout_style=str(pack.get("layout_style") or "b2b_classic"),
            )
    if not html_doc:
        return ""
    return inject_demo_header_guard(html_doc)


def default_qa_probe(
    url: str,
    *,
    store: StateStore | None = None,
    implementation_type: str = "wordpress",
    source_demo_pack_id: str | None = None,
    custom_staging_html: str | None = None,
) -> dict[str, Any]:
    """Perform real live HTTP/SSL/HTML probing of external staging URLs or internal CRM demo previews."""
    raw = (url or "").strip()
    t0 = time.perf_counter()

    # Case 1: Internal CRM Staging Preview (edited custom_staging_html or Stage 1 Demo Pack)
    if custom_staging_html or source_demo_pack_id or raw.startswith("/projects/") or raw.startswith("/stage1/demo-packs/"):
        if custom_staging_html:
            html_doc = inject_demo_header_guard(custom_staging_html)
            return {
                "url": raw or "/projects/staging-preview",
                "probe_mode": "crm_internal_html",
                "http_status": 200,
                "latency_ms": max(1, int((time.perf_counter() - t0) * 1000)),
                "ssl_valid": True,
                "ssl_days_remaining": None,
                "html": html_doc,
                "error": None,
                "source_demo_pack_id": source_demo_pack_id,
            }
        pack_id = source_demo_pack_id
        if not pack_id and raw.startswith("/stage1/demo-packs/"):
            parts = [seg for seg in raw.split("/") if seg]
            if len(parts) >= 3:
                pack_id = parts[2]
        pack = store.get_demo_pack(pack_id) if (store and pack_id) else None
        if pack is None:
            return {
                "url": raw,
                "probe_mode": "crm_internal_html",
                "http_status": 404,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "ssl_valid": True,
                "ssl_days_remaining": None,
                "html": "",
                "error": f"Không tìm thấy Bản xem thử GĐ1 liên kết ({pack_id or raw})",
            }
        html_doc = resolve_demo_pack_html(pack)
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        if not html_doc:
            return {
                "url": raw,
                "probe_mode": "crm_internal_html",
                "http_status": 500,
                "latency_ms": latency_ms,
                "ssl_valid": True,
                "ssl_days_remaining": None,
                "html": "",
                "error": f"Bản xem thử {pack_id} chưa có mã HTML để hiển thị",
            }
        return {
            "url": raw or f"/stage1/demo-packs/{pack_id}/preview",
            "probe_mode": "crm_internal_html",
            "http_status": 200,
            "latency_ms": latency_ms,
            "ssl_valid": True,
            "ssl_days_remaining": None,
            "html": html_doc,
            "error": None,
            "source_demo_pack_id": pack_id,
            "source_demo_version": pack.get("version", 1),
        }

    # Case 2: External Public Staging URL (real HTTP + SSL + HTML check)
    try:
        clean = validate_public_url(raw)
    except AuditInputError as exc:
        return {
            "url": raw,
            "probe_mode": "live_http",
            "http_status": None,
            "latency_ms": 0,
            "ssl_valid": False,
            "ssl_days_remaining": None,
            "html": "",
            "error": f"Địa chỉ chạy thử không hợp lệ hoặc bị chặn bảo mật: {exc}",
        }

    parsed = urlparse(clean)
    http_status: int | None = None
    html_text = ""
    final_url = clean
    error: str | None = None
    try:
        resp = safe_http_get(
            clean,
            timeout=15.0,
            headers={"User-Agent": "ThietKeVIP-QABot/0.18 (+https://thietkevip.com)"},
        )
        http_status = resp.status_code
        final_url = str(resp.url)
        html_text = resp.text[:400_000]
    except Exception as exc:
        error = _friendly_network_error(exc)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    ssl_info: dict[str, Any] = {"ssl_valid": None, "ssl_expires_at": None, "ssl_days_remaining": None}
    if parsed.scheme == "https" and parsed.hostname and not error:
        try:
            ssl_info = inspect_ssl_expiry(parsed.hostname, parsed.port or 443, timeout=8.0)
        except Exception as exc:
            ssl_info = {
                "ssl_valid": False,
                "ssl_expires_at": None,
                "ssl_days_remaining": None,
                "ssl_error": _friendly_network_error(exc),
            }
    elif parsed.scheme != "https":
        ssl_info = {"ssl_valid": False, "ssl_expires_at": None, "ssl_days_remaining": None}

    return {
        "url": clean,
        "final_url": final_url,
        "probe_mode": "live_http",
        "http_status": http_status,
        "latency_ms": latency_ms,
        "html": html_text,
        "error": error,
        "implementation_type": implementation_type,
        **ssl_info,
    }


def evaluate_staging_probe(
    probe: dict[str, Any],
    *,
    implementation_type: str = "wordpress",
    is_simulation: bool = False,
) -> dict[str, Any]:
    """Turn raw live probe telemetry into deterministic QA pass/fail checks & defects."""
    url = str(probe.get("url") or "")
    probe_mode = str(probe.get("probe_mode") or "live_http")
    http_status = probe.get("http_status")
    latency_ms = probe.get("latency_ms")
    ssl_valid = probe.get("ssl_valid")
    ssl_days = probe.get("ssl_days_remaining")
    error = probe.get("error")
    html_text = str(probe.get("html") or "")

    checks_passed: list[str] = []
    defects: list[QADefect] = []

    # 1. Live Reachability & HTTP 200-399
    if error or http_status is None or int(http_status) >= 400:
        reason = error or f"Máy chủ trả về mã lỗi HTTP {http_status}"
        defects.append(QADefect(
            id="QA-HTTP-FAIL",
            severity="critical",
            title=f"Không truy cập được bản chạy thử ({reason})",
            steps_to_reproduce=f"Mở đường dẫn bản chạy thử: {url}",
            evidence=f"status={http_status}, error={error or 'HTTP error'}",
            status="open",
        ))
        return {
            "passed": False,
            "checks_passed": checks_passed,
            "defects": defects,
            "probe_mode": probe_mode,
            "summary": {
                "url": url,
                "probe_mode": probe_mode,
                "http_status": http_status,
                "latency_ms": latency_ms,
                "ssl_valid": ssl_valid,
                "ssl_days_remaining": ssl_days,
                "error": reason,
                "checks_total": 6,
                "checks_passed_count": 0,
            },
        }
    checks_passed.append("live_http_200")

    # 2. HTTPS / SSL Validity
    if probe_mode == "crm_internal_html":
        checks_passed.append("https_ssl_valid")
    else:
        if not url.lower().startswith("https://") or ssl_valid is False or (isinstance(ssl_days, int) and ssl_days < 7):
            ssl_reason = (
                "Bản chạy thử chưa bật HTTPS"
                if not url.lower().startswith("https://")
                else f"Chứng chỉ SSL không hợp lệ hoặc sắp hết hạn (còn {ssl_days} ngày)"
            )
            defects.append(QADefect(
                id="QA-SSL-FAIL",
                severity="high",
                title=ssl_reason,
                steps_to_reproduce=f"Kiểm tra ổ khóa HTTPS trên {url}",
                evidence=f"ssl_valid={ssl_valid}, ssl_days={ssl_days}",
                status="open",
            ))
        else:
            checks_passed.append("https_ssl_valid")

    # 3. Response Speed
    if isinstance(latency_ms, (int, float)) and latency_ms > 5000:
        defects.append(QADefect(
            id="QA-SLOW-RESPONSE",
            severity="medium",
            title=f"Bản chạy thử phản hồi chậm ({int(latency_ms)} ms > 5.000 ms)",
            steps_to_reproduce=f"Đo thời gian phản hồi tải trang {url}",
            evidence=f"latency_ms={int(latency_ms)}",
            status="open",
        ))
    else:
        checks_passed.append("response_speed_ok")

    # 4. HTML Content + Platform-specific Health Checks
    lower_html = html_text.lower()
    if implementation_type == ImplementationType.WORDPRESS.value:
        wp_hit = next((lbl for pat, lbl in _WP_FATAL_PATTERNS if pat in lower_html), None)
        if wp_hit:
            defects.append(QADefect(
                id="QA-WP-RUNTIME-ERROR",
                severity="critical",
                title=f"Phát hiện lỗi vận hành WordPress: {wp_hit}",
                steps_to_reproduce=f"Truy cập {url} và kiểm tra nội dung trang",
                evidence=wp_hit,
                status="open",
            ))
        else:
            checks_passed.append("wordpress_runtime_healthy")
    else:
        placeholder_count = html_text.count(PLACEHOLDER)
        if placeholder_count > 0:
            sev = "medium" if is_simulation else "high"
            note = (
                "lưu ý thay nội dung thật (chỉ cảnh báo ở chế độ mô phỏng)"
                if is_simulation
                else "bắt buộc điền đầy đủ thông tin thật của khách bằng trình sửa nhanh trước khi phát hành"
            )
            defects.append(QADefect(
                id="QA-PLACEHOLDER-PENDING",
                severity=sev,
                title=f"Còn {placeholder_count} vị trí giữ chỗ '{PLACEHOLDER}' — {note}",
                steps_to_reproduce=f"Tìm cụm '{PLACEHOLDER}' trên {url}",
                evidence=f"placeholder_count={placeholder_count}, is_simulation={is_simulation}",
                status="open",
            ))
        else:
            checks_passed.append("custom_content_complete")

    # Strip script/style to check visible body text
    visible_text = re.sub(r"<(script|style|noscript)[\s\S]*?</\1>", " ", html_text, flags=re.I)
    visible_text = re.sub(r"<[^>]+>", " ", visible_text)
    visible_text = re.sub(r"\s+", " ", visible_text).strip()

    # 5. Mobile Responsive Viewport
    has_viewport = bool(re.search(r"<meta[^>]+name=[\"']viewport[\"']", html_text, flags=re.I))
    if has_viewport:
        checks_passed.append("responsive_viewport_meta")
    else:
        defects.append(QADefect(
            id="QA-MOBILE-VIEWPORT",
            severity="high",
            title="Thiếu thẻ tương thích màn hình điện thoại (meta viewport)",
            steps_to_reproduce=f"Mở {url} trên điện thoại 375px",
            evidence="Missing <meta name='viewport'>",
            status="open",
        ))

    # 6. SEO Basics (<title> + <h1> + meaningful text)
    title_match = re.search(r"<title[^>]*>([\s\S]*?)</title>", html_text, flags=re.I)
    title_text = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else ""
    h1_matches = re.findall(r"<h1\b[^>]*>[\s\S]*?</h1>", html_text, flags=re.I)
    if not title_text or len(visible_text) < 60:
        defects.append(QADefect(
            id="QA-SEO-TITLE",
            severity="high",
            title="Trang chạy thử thiếu tiêu đề (<title>) hoặc nội dung đang trống",
            steps_to_reproduce=f"Kiểm tra mã nguồn HTML của {url}",
            evidence=f"title_len={len(title_text)}, text_len={len(visible_text)}",
            status="open",
        ))
    elif not h1_matches:
        defects.append(QADefect(
            id="QA-SEO-H1",
            severity="high",
            title="Trang chạy thử thiếu tiêu đề chính (<h1>)",
            steps_to_reproduce=f"Kiểm tra cấu trúc tiêu đề chính trên {url}",
            evidence="h1_count=0",
            status="open",
        ))
    else:
        checks_passed.append("seo_title_and_h1")

    # 7. Contact / Conversion Readiness (<form>, tel:, zalo.me, or mailto:)
    has_contact = bool(
        re.search(r"<form\b|href=[\"'](?:tel:|mailto:)|zalo\.me/", html_text, flags=re.I)
    )
    if has_contact:
        checks_passed.append("contact_conversion_ready")
    else:
        defects.append(QADefect(
            id="QA-CONTACT-CTA",
            severity="high",
            title="Thiếu biểu mẫu báo giá (<form>) hoặc nút gọi/Zalo/email liên hệ",
            steps_to_reproduce=f"Kiểm tra các kênh liên hệ chuyển đổi trên {url}",
            evidence="No <form>, tel:, mailto:, or zalo.me link detected",
            status="open",
        ))

    open_blockers = [d for d in defects if d.severity in ("critical", "high") and d.status == "open"]
    return {
        "passed": len(open_blockers) == 0,
        "checks_passed": checks_passed,
        "defects": defects,
        "probe_mode": probe_mode,
        "summary": {
            "url": url,
            "probe_mode": probe_mode,
            "http_status": http_status,
            "latency_ms": latency_ms,
            "ssl_valid": ssl_valid,
            "ssl_days_remaining": ssl_days,
            "title": title_text[:100],
            "h1_count": len(h1_matches),
            "has_viewport": has_viewport,
            "has_contact": has_contact,
            "placeholder_count": html_text.count(PLACEHOLDER),
            "error": None,
            "checks_total": 6,
            "checks_passed_count": min(6, len(checks_passed)),
        },
    }


class ProjectStage(str, Enum):
    ONBOARDING = "onboarding"
    UX = "ux"
    UI = "ui"
    DEV = "dev"
    QA = "qa"
    REVIEW = "review"
    LIVE = "live"
    MAINTENANCE = "maintenance"
    CLOSED = "closed"


class MilestoneStatus(str, Enum):
    PENDING = "pending"
    DONE = "done"
    OVERDUE = "overdue"


class CustomerRecord(BaseModel):
    id: str
    company_id: str | None = None
    billing_name: str
    domain: str
    tax_code: str | None = None
    primary_contact: str = ""
    is_simulation: bool = False
    status: str = "active"
    created_by: str = "A10"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class ProjectMilestone(BaseModel):
    code: str
    name: str
    owner_agent: str
    status: MilestoneStatus = MilestoneStatus.PENDING
    completed_at: str | None = None
    approval_id: str | None = None


class QADefect(BaseModel):
    id: str
    severity: str = Field(pattern="^(critical|high|medium|low)$")
    title: str
    steps_to_reproduce: str
    evidence: str
    status: str = Field(default="open", pattern="^(open|fixed|verified)$")


class QAReportRecord(BaseModel):
    id: str
    project_id: str
    build_version: str
    staging_url: str
    tested_by: str
    checks_passed: list[str]
    defects: list[QADefect] = Field(default_factory=list)
    release_recommendation: str  # pass | fail | conditional
    probe_mode: str = "live_http"  # live_http | crm_internal_html | skipped_simulation
    probe_summary: dict[str, Any] = Field(default_factory=dict)
    prod_deploy_approval_id: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class PaymentRecord(BaseModel):
    id: str
    label: str
    amount_vnd: int = Field(ge=0)
    status: str = Field(default="pending", pattern="^(pending|paid)$")
    due_date: str = ""
    paid_at: str | None = None
    method: str = ""
    note: str = ""
    created_at: str = Field(default_factory=utc_now_iso)


class PaymentAddRequest(BaseModel):
    label: str = Field(min_length=2, max_length=160)
    amount_vnd: int = Field(ge=0, le=5_000_000_000)
    status: str = Field(default="pending", pattern="^(pending|paid)$")
    due_date: str = Field(default="", max_length=20)
    method: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=300)


class PaymentUpdateRequest(BaseModel):
    status: str | None = Field(default=None, pattern="^(pending|paid)$")
    amount_vnd: int | None = Field(default=None, ge=0, le=5_000_000_000)
    method: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=300)


class StagingContentUpdateRequest(BaseModel):
    replacements: list[str] = Field(default_factory=list)
    html_content: str | None = None


class AdminAccessUpdateRequest(BaseModel):
    """Non-secret admin access metadata shown in Handover Document (NEVER stores passwords)."""
    management_mode: str = Field(
        default="",
        pattern="^(|self_managed_wp|agency_care_managed|self_managed_custom)$",
    )
    admin_login_url: str = Field(default="", max_length=500)
    admin_username: str = Field(default="", max_length=200)
    admin_email: str = Field(default="", max_length=200)
    password_delivery_method: str = Field(
        default="",
        pattern="^(|client_email_reset|one_time_link|agency_managed|other_secure)$",
    )
    hosting_provider: str = Field(default="", max_length=200)
    hosting_login_url: str = Field(default="", max_length=500)
    domain_registrar: str = Field(default="", max_length=200)
    support_channel: str = Field(default="Hotline/Zalo THIETKEVIP: 0908 253 547", max_length=250)
    notes: str = Field(default="", max_length=1000)


class ProjectRecord(BaseModel):
    id: str
    contract_id: str
    customer_id: str
    customer_name: str
    domain: str
    proposal_id: str | None = None
    audit_id: str | None = None
    package_code: str = "RDS-1"
    implementation_type: ImplementationType = ImplementationType.WORDPRESS
    source_demo_pack_id: str | None = None
    blueprint_id: str | None = None
    blueprint_version: int | None = None
    form_snapshot: dict[str, Any] = Field(default_factory=dict)
    custom_staging_html: str = ""
    wp_sql_dump: str = ""
    wp_sql_source_note: str = ""
    tech_stack: str = ""
    repo_url: str = ""
    price_vnd: int = 0
    is_simulation: bool = False
    stage: ProjectStage = ProjectStage.ONBOARDING
    brief_approved: bool = False
    design_frozen: bool = False
    staging_ready: bool = False
    qa_passed: bool = False
    production_approved: bool = False
    drive_folder_id: str = ""
    drive_folder_url: str = ""
    drive_subfolders: dict[str, str] = Field(default_factory=dict)
    brief_doc_url: str = ""
    ux_ui_doc_url: str = ""
    handover_doc_url: str = ""
    onboarding_draft_id: str | None = None
    staging_url: str = ""
    wp_build_manifest: dict[str, Any] = Field(default_factory=dict)
    ux_ui_package: dict[str, Any] = Field(default_factory=dict)
    prod_deploy_approval_id: str | None = None
    prod_deploy_task_id: str | None = None
    milestones: list[ProjectMilestone] = Field(default_factory=list)
    qa_reports: list[QAReportRecord] = Field(default_factory=list)
    change_requests: list[dict[str, Any]] = Field(default_factory=list)
    payments: list[PaymentRecord] = Field(default_factory=list)
    admin_access: dict[str, Any] = Field(default_factory=dict)
    handover_packages: list[dict[str, Any]] = Field(default_factory=list)
    created_by: str = "A10"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class OnboardRequest(BaseModel):
    contract_id: str = Field(min_length=3, max_length=100)
    proposal_id: str | None = None
    customer_name: str | None = None
    domain: str | None = None
    package_code: str = "RDS-1"
    implementation_type: ImplementationType = ImplementationType.WORDPRESS
    source_demo_pack_id: str | None = None
    tech_stack: str = Field(default="", max_length=120)
    price_vnd: int = Field(default=15_000_000, ge=0)
    is_simulation: bool = False
    allow_duplicate_domain: bool = False
    provision_workspace: bool = False
    drive_folder_url: str = Field(default="", max_length=500)
    draft_recipient_email: str = "vanhoai@gmail.com"


class ApproveGateRequest(BaseModel):
    actor: str = "founder"
    note: str = ""


class ChangeRequestInput(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=1000)
    estimated_hours: int = Field(default=2, ge=1, le=200)
    requested_by: str = "A10"


class UXUIProduceRequest(BaseModel):
    publish_doc: bool = False


class StagingBuildRequest(BaseModel):
    staging_url: str = Field(default="", max_length=500)
    implementation_type: ImplementationType | None = None
    source_demo_pack_id: str | None = None
    tech_stack: str = Field(default="", max_length=120)
    repo_url: str = Field(default="", max_length=500)
    build_version: str = "v1.0-staging"
    theme: str = "astra-child-tkv"
    plugins: list[str] = Field(default_factory=lambda: ["litespeed-cache", "wpforms-lite", "seo-schema-lite"])
    redirect_301_count: int = Field(default=12, ge=0)
    notes: str = ""


class StagingProbeRequest(BaseModel):
    staging_url: str = Field(default="", max_length=500)
    implementation_type: ImplementationType = ImplementationType.WORDPRESS
    source_demo_pack_id: str | None = None


class QARunRequest(BaseModel):
    actor: str = "A09"
    build_version: str = "v1.0-staging"
    skip_live_probe: bool = False
    checks_passed: list[str] = Field(default_factory=list)
    defects: list[QADefect] = Field(default_factory=list)


class HandoverRequest(BaseModel):
    actor: str = "A10"
    production_url: str = Field(min_length=8, max_length=500)
    publish_doc: bool = False
    skip_live_probe: bool = False
    admin_access: AdminAccessUpdateRequest | None = None


def _default_milestones(impl_type: ImplementationType = ImplementationType.WORDPRESS) -> list[ProjectMilestone]:
    m4_name = (
        "WordPress Staging Build Ready"
        if impl_type == ImplementationType.WORDPRESS
        else "Custom Website Staging Build Ready"
    )
    return [
        ProjectMilestone(code="M1", name="Customer Brief Approved", owner_agent="A10"),
        ProjectMilestone(code="M2", name="UX Research & IA Approved", owner_agent="A05"),
        ProjectMilestone(code="M3", name="UI Design Frozen", owner_agent="A06"),
        ProjectMilestone(code="M4", name=m4_name, owner_agent="A07"),
        ProjectMilestone(code="M5", name="Independent A09 QA Pass", owner_agent="A09"),
        ProjectMilestone(code="M6", name="Founder Production Deployment Approved", owner_agent="founder"),
        ProjectMilestone(code="M7", name="Production Handover & Care Active", owner_agent="A10"),
    ]


def _mark_milestone(proj: ProjectRecord, code: str, approval_id: str | None = None) -> None:
    now = utc_now_iso()
    for m in proj.milestones:
        if m.code == code:
            m.status = MilestoneStatus.DONE
            m.completed_at = now
            if approval_id:
                m.approval_id = approval_id
            break


class DeliveryService:
    def __init__(
        self,
        store: StateStore,
        orchestrator: OrchestratorEngine,
        workspace_creator: Callable[..., dict[str, Any]] | None = None,
        doc_creator: Callable[..., dict[str, str]] | None = None,
        draft_creator: Callable[..., dict[str, str]] | None = None,
        qa_probe: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.store = store
        self.orchestrator = orchestrator
        self.workspace_creator = workspace_creator or create_project_drive_workspace
        self.doc_creator = doc_creator or create_proposal_google_doc
        self.draft_creator = draft_creator or create_proposal_gmail_draft
        self.qa_probe = qa_probe or default_qa_probe

    def _find_best_demo_pack_for_domain(self, domain: str) -> dict[str, Any] | None:
        norm = domain.strip().lower().removeprefix("www.")
        matches = [
            d for d in self.store.all_demo_packs()
            if str(d.get("domain") or "").strip().lower().removeprefix("www.") == norm
        ]
        if not matches:
            return None
        matches.sort(
            key=lambda x: (x.get("status") == "approved_to_send", int(x.get("version") or 1), str(x.get("created_at") or "")),
            reverse=True,
        )
        return matches[0]

    def probe_staging(self, req: StagingProbeRequest) -> dict[str, Any]:
        """Run an instant live probe for Step 4 preview/validation without mutating project state."""
        probe = self.qa_probe(
            req.staging_url,
            store=self.store,
            implementation_type=req.implementation_type.value,
            source_demo_pack_id=req.source_demo_pack_id,
        )
        ev = evaluate_staging_probe(probe, implementation_type=req.implementation_type.value)
        return {
            "passed": ev["passed"],
            "probe_mode": ev["probe_mode"],
            "checks_passed": ev["checks_passed"],
            "defects": [d.model_dump() for d in ev["defects"]],
            "summary": ev["summary"],
        }

    def render_staging_preview_html(self, project_id: str) -> str:
        """Render the live CRM staging HTML for a Custom Web project backed by a Stage 1 Demo Pack or edited HTML."""
        proj = self.get_project(project_id)
        if proj.custom_staging_html:
            return inject_demo_header_guard(proj.custom_staging_html)
        pack_id = proj.source_demo_pack_id
        if not pack_id:
            raise NotFoundError(f"Dự án {project_id} chưa gắn Bản xem thử GĐ1 làm bản chạy thử nội bộ")
        pack = self.store.get_demo_pack(pack_id)
        if pack is None:
            raise NotFoundError(f"Không tìm thấy Bản xem thử {pack_id} liên kết với dự án {project_id}")
        html_doc = resolve_demo_pack_html(pack)
        if not html_doc:
            raise NotFoundError(f"Bản xem thử {pack_id} chưa có mã HTML để xem trước")
        return html_doc

    def get_staging_placeholders(self, project_id: str) -> dict[str, Any]:
        """Extract all `[Cần khách cung cấp]` occurrences with surrounding context for quick editing."""
        proj = self.get_project(project_id)
        try:
            html_doc = self.render_staging_preview_html(project_id)
        except NotFoundError:
            return {"project_id": project_id, "count": 0, "items": [], "has_internal_html": False}

        items: list[dict[str, Any]] = []
        idx = 0
        pos = 0
        while True:
            found = html_doc.find(PLACEHOLDER, pos)
            if found == -1:
                break
            raw_before = html_doc[max(0, found - 140):found]
            raw_after = html_doc[found + len(PLACEHOLDER):found + len(PLACEHOLDER) + 120]
            clean_before = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_before)).strip()[-70:]
            clean_after = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_after)).strip()[:60]
            items.append({
                "index": idx,
                "context_before": clean_before,
                "context_after": clean_after,
                "snippet": f"…{clean_before} [{PLACEHOLDER}] {clean_after}…".strip(),
            })
            idx += 1
            pos = found + len(PLACEHOLDER)
        return {
            "project_id": project_id,
            "domain": proj.domain,
            "count": len(items),
            "items": items,
            "has_internal_html": True,
        }

    def update_staging_content(self, project_id: str, req: StagingContentUpdateRequest) -> dict[str, Any]:
        """Replace `[Cần khách cung cấp]` placeholders (or update custom HTML) directly in CRM."""
        proj = self.get_project(project_id)
        if req.html_content is not None and req.html_content.strip():
            updated_html = inject_demo_header_guard(req.html_content.strip())
            replaced_count = 1
        else:
            html_doc = self.render_staging_preview_html(project_id)
            out_parts: list[str] = []
            pos = 0
            idx = 0
            replaced_count = 0
            while True:
                found = html_doc.find(PLACEHOLDER, pos)
                if found == -1:
                    out_parts.append(html_doc[pos:])
                    break
                out_parts.append(html_doc[pos:found])
                val = req.replacements[idx].strip() if idx < len(req.replacements) else ""
                if val:
                    safe_val = (
                        val.replace("&", "&amp;")
                        .replace("<", "&lt;")
                        .replace(">", "&gt;")
                    )
                    out_parts.append(safe_val)
                    replaced_count += 1
                else:
                    out_parts.append(PLACEHOLDER)
                pos = found + len(PLACEHOLDER)
                idx += 1
            updated_html = inject_demo_header_guard("".join(out_parts))

        proj.custom_staging_html = updated_html
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        remaining = updated_html.count(PLACEHOLDER)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.staging_content_updated",
            "severity": "info",
            "actor": "founder",
            "target_ref": project_id,
            "details": f"replaced={replaced_count}, remaining_placeholders={remaining}",
        })
        return {
            "project_id": project_id,
            "replaced_count": replaced_count,
            "remaining_placeholders": remaining,
            "staging_url": proj.staging_url or f"/projects/{project_id}/staging-preview",
        }

    def export_clean_production_html(self, project_id: str) -> tuple[str, str]:
        """Return (filename, clean standalone production HTML without noindex/demo expiry banner)."""
        proj = self.get_project(project_id)
        html_doc = self.render_staging_preview_html(project_id)
        # Strip noindex meta so exported production HTML is ready for Google indexing
        clean = re.sub(
            r"<meta[^>]+name=[\"']robots[\"'][^>]*noindex[^>]*>\s*",
            "",
            html_doc,
            flags=re.I,
        )
        # Strip staging/demo expiry bar if marked with standard demo banner classes/text
        clean = re.sub(
            r"<div[^>]*class=[\"'][^\"']*demo-banner[^\"']*[\"'][^>]*>[\s\S]*?</div>",
            "",
            clean,
            flags=re.I,
        )
        safe_dom = re.sub(r"[^a-z0-9.-]", "_", proj.domain.lower())
        return f"{safe_dom}-website.html", clean

    def add_payment(self, project_id: str, req: PaymentAddRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        now = utc_now_iso()
        pay_id = f"PAY-{len(proj.payments) + 1:02d}-{hashlib.sha256(f'{project_id}|{req.label}|{now}'.encode()).hexdigest()[:6]}"
        rec = PaymentRecord(
            id=pay_id,
            label=req.label.strip(),
            amount_vnd=req.amount_vnd,
            status=req.status,
            due_date=req.due_date.strip(),
            paid_at=now if req.status == "paid" else None,
            method=req.method.strip(),
            note=req.note.strip(),
            created_at=now,
        )
        proj.payments.append(rec)
        proj.updated_at = now
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": now,
            "type": "project.payment_recorded",
            "severity": "info",
            "actor": "founder",
            "target_ref": project_id,
            "details": f"payment={pay_id}, label={rec.label}, amount_vnd={rec.amount_vnd}, status={rec.status}, sim={proj.is_simulation}",
        })
        return proj

    def update_payment(self, project_id: str, payment_id: str, req: PaymentUpdateRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        target = next((p for p in proj.payments if p.id == payment_id), None)
        if target is None:
            raise NotFoundError(f"Không tìm thấy đợt thanh toán '{payment_id}' trong dự án {project_id}")
        now = utc_now_iso()
        if req.status is not None:
            target.status = req.status
            target.paid_at = now if req.status == "paid" else None
        if req.amount_vnd is not None:
            target.amount_vnd = req.amount_vnd
        if req.method is not None:
            target.method = req.method.strip()
        if req.note is not None:
            target.note = req.note.strip()
        proj.updated_at = now
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": now,
            "type": "project.payment_recorded",
            "severity": "info",
            "actor": "founder",
            "target_ref": project_id,
            "details": f"payment={payment_id}, status={target.status}, amount_vnd={target.amount_vnd}, sim={proj.is_simulation}",
        })
        return proj

    # --- WF05 Customer Onboarding ---
    def onboard_customer(self, req: OnboardRequest) -> dict[str, Any]:
        prop = self.store.get_proposal(req.proposal_id) if req.proposal_id else None
        if req.proposal_id and prop is None:
            raise NotFoundError(f"Proposal {req.proposal_id} not found")

        raw_cust_name = (req.customer_name or (prop.company_name if prop else "Unknown Customer")).strip()
        # Safety guardrail: auto-flag [MÔ PHỎNG] / [SIMULATION] names so test projects never pollute live commercial KPIs
        is_sim = bool(
            req.is_simulation
            or re.search(r"\[(?:mô\s*phỏng|mo\s*phong|simulation)\]", raw_cust_name, re.I)
        )

        digest = hashlib.sha256(req.contract_id.encode("utf-8")).hexdigest()[:10]
        prefix = "PRJ-SIM" if is_sim else "PRJ"
        project_id = f"{prefix}-{digest}"

        existing = self.store.get_project(project_id)
        if existing is not None:
            return {"deduplicated": True, "project": existing.model_dump()}

        cust_name = raw_cust_name
        if is_sim and "[SIMULATION]" not in cust_name and "[MÔ PHỎNG]" not in cust_name.upper():
            cust_name = f"[SIMULATION] {cust_name}"
        raw_domain = req.domain or (prop.domain if prop else "example.vn")
        try:
            domain = normalize_domain(raw_domain)
        except ValueError:
            domain = raw_domain.strip().lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").strip("/")

        # Guard against accidentally creating 2 parallel active projects for the same domain
        if not req.allow_duplicate_domain:
            active_same = next(
                (
                    p for p in self.store.all_projects()
                    if p.domain.lower() == domain.lower()
                    and bool(p.is_simulation) == is_sim
                    and p.stage not in (ProjectStage.MAINTENANCE, ProjectStage.LIVE, ProjectStage.CLOSED)
                ),
                None,
            )
            if active_same is not None:
                raise StateConflictError(
                    f"Đang có dự án đang triển khai cho website {domain} ({active_same.id}). "
                    f"Vui lòng tiếp tục dự án hiện có hoặc bật 'Cho phép tạo trùng domain' nếu thật sự mở dự án song song."
                )

        pkg = prop.package_code.value if prop else req.package_code
        price = prop.total_vnd if prop else req.price_vnd
        audit_id = prop.audit_id if prop else None
        impl_type = req.implementation_type
        source_demo_pack_id = (req.source_demo_pack_id or "").strip() or None
        if impl_type == ImplementationType.CUSTOM_WEB and not source_demo_pack_id:
            best_demo = self._find_best_demo_pack_for_domain(domain)
            if best_demo:
                source_demo_pack_id = str(best_demo.get("id") or "") or None
        tech_stack = req.tech_stack.strip() or (
            "HTML/Tailwind tĩnh / Firebase Hosting / Cloud Run"
            if impl_type == ImplementationType.CUSTOM_WEB
            else "WordPress + Astra Child Theme"
        )

        customer_id = f"{'CUST-SIM' if is_sim else 'CUST'}-{digest}"
        customer = CustomerRecord(
            id=customer_id,
            company_id=prop.company_id if prop else None,
            billing_name=cust_name,
            domain=domain,
            is_simulation=is_sim,
        )
        self.store.put_customer(customer)

        drive_id = ""
        drive_url = req.drive_folder_url.strip() if req.drive_folder_url else ""
        subfolders: dict[str, str] = {}
        brief_doc_url = f"/projects/{project_id}/docs/brief"
        draft_id: str | None = None
        workspace_mode = "crm_builtin"
        workspace_warnings: list[str] = []

        if req.provision_workspace:
            using_default_cli = (
                self.workspace_creator is create_project_drive_workspace
                and not is_workspace_cli_available()
            )
            if using_default_cli:
                workspace_mode = "crm_builtin"
                workspace_warnings.append(
                    "Máy chủ Cloud Run không gắn công cụ gdrive cục bộ — đã tự động tạo Kế hoạch Khởi động trực tiếp ngay trên CRM (xem, in PDF hoặc copy sang Google Docs)."
                )
            else:
                try:
                    folder_name = f"{project_id}_{domain.replace('.', '_')}"
                    ws = self.workspace_creator(folder_name=folder_name)
                    drive_id = ws["root_id"]
                    drive_url = ws["root_url"]
                    subfolders = ws["subfolders"]

                    brief_proj_stub = ProjectRecord(
                        id=project_id,
                        contract_id=req.contract_id,
                        customer_id=customer_id,
                        customer_name=cust_name,
                        domain=domain,
                        proposal_id=req.proposal_id,
                        audit_id=audit_id,
                        package_code=pkg,
                        implementation_type=impl_type,
                        source_demo_pack_id=source_demo_pack_id,
                        tech_stack=tech_stack,
                        price_vnd=price,
                        is_simulation=is_sim,
                        drive_folder_id=drive_id,
                        drive_folder_url=drive_url,
                        drive_subfolders=subfolders,
                        milestones=_default_milestones(impl_type),
                    )
                    brief_md = render_project_brief_markdown(brief_proj_stub)
                    brief_kwargs: dict[str, Any] = {
                        "title": f"BRIEF_{project_id}_{domain}",
                        "markdown_body": brief_md,
                        "folder_id": subfolders.get("01_Brief_and_Contract", drive_id),
                    }
                    if self.doc_creator is create_proposal_google_doc:
                        import tempfile
                        from pathlib import Path

                        with tempfile.TemporaryDirectory(prefix="tkv_brief_vis_") as tmp_dir:
                            vis_specs = build_project_brief_visual_specs(brief_proj_stub, Path(tmp_dir))
                            brief_kwargs["batch_ops"] = build_project_brief_gdocs_batch(brief_proj_stub)
                            if vis_specs:
                                brief_kwargs["images_after"] = vis_specs
                            doc = self.doc_creator(**brief_kwargs)
                    else:
                        doc = self.doc_creator(**brief_kwargs)
                    brief_doc_url = doc["doc_url"]
                    draft = self.draft_creator(
                        to_email=req.draft_recipient_email,
                        subject=f"[THIETKEVIP Onboarding Draft] Khoi dong du an {project_id} - {domain}",
                        markdown_body=(
                            f"**[BẢN NHÁP ONBOARDING – CHỜ FOUNDER DUYỆT]**\n\n"
                            f"Chào Quý khách hàng **{cust_name}**,\n\n"
                            f"THIETKEVIP đã khởi tạo không gian làm việc cho dự án **`{project_id}`** (`{pkg}`):\n"
                            f"- Thư mục dự án: {drive_url}\n"
                            f"- Tài liệu Project Brief: {brief_doc_url}\n\n"
                            f"Vui lòng rà soát Brief và phản hồi xác nhận để đội ngũ UX/UI bắt đầu triển khai.\n"
                        ),
                    )
                    draft_id = draft["draft_id"]
                    workspace_mode = "google_workspace"
                except (FileNotFoundError, OSError, RuntimeError) as exc:
                    workspace_mode = "crm_builtin"
                    workspace_warnings.append(
                        f"Không thể tự tạo thư mục Google Drive lúc này ({exc}) — đã tự động tạo Kế hoạch Khởi động trực tiếp ngay trên CRM."
                    )

        default_payments: list[PaymentRecord] = []
        if price > 0:
            deposit = price // 2
            balance = price - deposit
            default_payments = [
                PaymentRecord(id="PAY-01", label="Đặt cọc 50% khi ký hợp đồng", amount_vnd=deposit, status="pending"),
                PaymentRecord(id="PAY-02", label="Tất toán 50% khi bàn giao website", amount_vnd=balance, status="pending"),
            ]

        project = ProjectRecord(
            id=project_id,
            contract_id=req.contract_id,
            customer_id=customer_id,
            customer_name=cust_name,
            domain=domain,
            proposal_id=req.proposal_id,
            audit_id=audit_id,
            package_code=pkg,
            implementation_type=impl_type,
            source_demo_pack_id=source_demo_pack_id,
            tech_stack=tech_stack,
            price_vnd=price,
            is_simulation=is_sim,
            stage=ProjectStage.ONBOARDING,
            drive_folder_id=drive_id,
            drive_folder_url=drive_url,
            drive_subfolders=subfolders,
            brief_doc_url=brief_doc_url,
            onboarding_draft_id=draft_id,
            milestones=_default_milestones(impl_type),
            payments=default_payments,
        )
        self.store.put_project(project)
        # Promote matching lead to WON only for real commercial projects (never for simulations)
        if not is_sim:
            for lead in self.store.all_leads():
                if lead.domain.lower() == domain.lower() and lead.status != LeadStatus.WON:
                    lead.status = LeadStatus.WON
                    lead.next_action = f"Đã chốt hợp đồng — theo dõi triển khai dự án {project_id}"
                    lead.updated_at = utc_now_iso()
                    lead.version += 1
                    self.store.put_lead(lead)
                    break
        self.store.append_event({
            "timestamp": project.created_at,
            "type": "project.onboarded",
            "severity": "info",
            "actor": "A10",
            "target_ref": project_id,
            "details": f"customer={cust_name}, pkg={pkg}, impl={impl_type.value}, sim={is_sim}",
        })
        return {
            "deduplicated": False,
            "customer": customer.model_dump(),
            "project": project.model_dump(),
            "workspace_mode": workspace_mode,
            "workspace_warnings": workspace_warnings,
        }

    # --- WF06 Project Management ---
    def get_project(self, project_id: str) -> ProjectRecord:
        p = self.store.get_project(project_id)
        if p is None:
            raise NotFoundError(f"Project {project_id} not found")
        return p

    def approve_brief(self, project_id: str, req: ApproveGateRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        proj.brief_approved = True
        proj.stage = ProjectStage.UX
        _mark_milestone(proj, "M1")
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.brief_approved",
            "severity": "info",
            "actor": req.actor,
            "target_ref": project_id,
            "details": req.note or "Brief approved; unlocked WF07 UX/UI",
        })
        return proj

    def create_change_request(self, project_id: str, req: ChangeRequestInput) -> dict[str, Any]:
        proj = self.get_project(project_id)
        cost_vnd = req.estimated_hours * 500_000  # SERVICE_PACKAGES.md rate: 500k VND/hour
        cr_id = "CR-" + hashlib.sha256(f"{project_id}|{req.title}|{len(proj.change_requests)}".encode()).hexdigest()[:8]
        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=project_id,
                from_agent=AgentId.A10,
                to_agent=AgentId.A07,
                task_type="scope_change_request",
                priority=Priority.HIGH,
                input_reference=f"project://{project_id}/{cr_id}",
                expected_output="approved_scope_change",
                idempotency_key=f"wf06:cr:{project_id}:{cr_id}",
                requires_approval_action="scope_change",
                approval_impact=f"Yêu cầu bổ sung phạm vi '{req.title}' (+{req.estimated_hours} giờ · {cost_vnd:,} ₫) cho dự án {proj.domain}".replace(",", "."),
            )
        )
        cr = {
            "cr_id": cr_id,
            "title": req.title,
            "description": req.description,
            "estimated_hours": req.estimated_hours,
            "estimated_cost_vnd": cost_vnd,
            "approval_id": task.approval_id,
            "task_id": task.task_id,
            "status": "pending_approval",
            "created_at": utc_now_iso(),
        }
        proj.change_requests.append(cr)
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        return {"change_request": cr, "task": task.model_dump()}

    # --- WF07 UX/UI Production (A05 + A06) ---
    def produce_ux_ui(self, project_id: str, req: UXUIProduceRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.brief_approved:
            raise StateConflictError(f"Project {project_id} cannot start WF07 UX/UI before brief_approved=true")

        audit = self.store.get_audit(proj.audit_id) if proj.audit_id else None
        findings = audit.get("findings", []) if audit else []

        sitemap = [
            "Trang chủ (Giới thiệu năng lực 5 giây + Sản phẩm chủ lực + Ô gửi báo giá nhanh)",
            "Giới thiệu năng lực & Nhà xưởng",
            "Danh mục Sản phẩm / Dịch vụ (Bộ lọc phân loại rõ ràng theo ứng dụng)",
            "Chi tiết Sản phẩm / Dịch vụ (Thông số kỹ thuật rõ ràng + Nút yêu cầu báo giá)",
            "Dự án & Công trình đã triển khai",
            "Hỏi đáp & Quy trình làm việc",
            "Liên hệ & Yêu cầu báo giá (Ô gửi thông tin + Hotline + Zalo)",
        ]
        design_tokens = {
            "colors": {"primary": "#0F3D6E", "accent": "#D97706", "bg": "#FFFFFF", "surface": "#F8FAFC", "text": "#0F172A"},
            "wcag_contrast_target": ">= 4.5:1 (AA)",
            "typography": {"font_family": "Be Vietnam Pro / Inter (font tiếng Việt tải cục bộ tốc độ cao)", "h1_desktop": "40px", "h1_mobile": "28px", "body": "16px"},
            "breakpoints": ["375px", "768px", "1280px"],
            "lcp_guardrails": ["Hero WebP <= 120KB", "fetchpriority=high, no lazy-load above fold", "Explicit width/height to enforce CLS <= 0.1"],
        }
        ux_ui_pkg = {
            "sitemap": sitemap,
            "user_flow_mermaid": "flowchart LR\n  A[Google/Referral] --> B[Trang chủ/Dịch vụ]\n  B --> C[Xem thông số & Dự án]\n  C --> D[Điền form báo giá / Gọi Hotline]\n  D --> E[CRM Lead + Phản hồi trong 2h]",
            "addressed_audit_findings": [f.get("id") for f in findings[:6]],
            "design_tokens": design_tokens,
            "open_questions": [
                "Xác nhận bộ ảnh thực tế nhà xưởng/sản phẩm độ phân giải cao từ khách hàng.",
                "Xác nhận người nhận email thông báo từ biểu mẫu báo giá.",
            ],
            "assumptions": ["Chưa thực hiện phỏng vấn người mua cuối của khách; persona dựa trên mẫu B2B tiêu chuẩn và cần xác nhận ở buổi Kick-off."],
        }
        proj.ux_ui_package = ux_ui_pkg
        proj.stage = ProjectStage.UI
        if not proj.ux_ui_doc_url:
            proj.ux_ui_doc_url = f"/projects/{proj.id}/docs/ux-ui"

        if req.publish_doc and proj.drive_subfolders.get("03_UX_UI_Design") and (
            self.doc_creator is not create_proposal_google_doc or is_workspace_cli_available()
        ):
            ux_md = render_ux_ui_spec_markdown(proj)
            doc_kwargs: dict[str, Any] = {
                "title": f"UX_UI_SPEC_{proj.id}_{proj.domain}",
                "markdown_body": ux_md,
                "folder_id": proj.drive_subfolders["03_UX_UI_Design"],
            }
            try:
                if self.doc_creator is create_proposal_google_doc:
                    import tempfile
                    from pathlib import Path

                    with tempfile.TemporaryDirectory(prefix="tkv_ux_vis_") as tmp_dir:
                        vis_specs = build_ux_ui_spec_visual_specs(proj, Path(tmp_dir))
                        doc_kwargs["batch_ops"] = build_ux_ui_spec_gdocs_batch(proj)
                        if vis_specs:
                            doc_kwargs["images_after"] = vis_specs
                        doc = self.doc_creator(**doc_kwargs)
                else:
                    doc = self.doc_creator(**doc_kwargs)
                proj.ux_ui_doc_url = doc["doc_url"]
            except (FileNotFoundError, OSError, RuntimeError):
                proj.ux_ui_doc_url = f"/projects/{proj.id}/docs/ux-ui"

        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.ux_ui_produced",
            "severity": "info",
            "actor": "A06",
            "target_ref": project_id,
            "details": f"sitemap_pages={len(sitemap)}, doc={proj.ux_ui_doc_url or 'firestore'}",
        })
        return proj

    def freeze_design(self, project_id: str, req: ApproveGateRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.ux_ui_package:
            raise StateConflictError(f"Project {project_id} has no UX/UI package to freeze")
        proj.design_frozen = True
        proj.stage = ProjectStage.DEV
        _mark_milestone(proj, "M2")
        _mark_milestone(proj, "M3")
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.design_frozen",
            "severity": "info",
            "actor": req.actor,
            "target_ref": project_id,
            "details": req.note or "Customer/Founder approved UI design; unlocked WF08 WordPress Staging",
        })
        return proj

    # --- WF08 Staging Development (WordPress or Custom Web) ---
    def record_staging_build(self, project_id: str, req: StagingBuildRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.design_frozen:
            raise StateConflictError(f"Project {project_id} cannot start WF08 Staging Build before design_frozen=true")

        if req.implementation_type is not None:
            proj.implementation_type = req.implementation_type
            for m in proj.milestones:
                if m.code == "M4":
                    m.name = (
                        "WordPress Staging Build Ready"
                        if proj.implementation_type == ImplementationType.WORDPRESS
                        else "Custom Website Staging Build Ready"
                    )

        impl_type = proj.implementation_type
        demo_pack_id = (req.source_demo_pack_id or "").strip() or None
        raw_url = (req.staging_url or "").strip()

        if impl_type == ImplementationType.CUSTOM_WEB and demo_pack_id:
            pack = self.store.get_demo_pack(demo_pack_id)
            if pack is None:
                raise NotFoundError(f"Không tìm thấy Bản xem thử GĐ1 '{demo_pack_id}' để dựng bản chạy thử")
            proj.source_demo_pack_id = demo_pack_id
            staging_url = f"/projects/{proj.id}/staging-preview"
            proj.tech_stack = req.tech_stack.strip() or f"Website tự phát triển từ Bản xem thử v{pack.get('version', 1)} (CRM / Firebase)"
            proj.repo_url = req.repo_url.strip()
            manifest = {
                "implementation_type": impl_type.value,
                "build_version": req.build_version,
                "staging_url": staging_url,
                "staging_source": "stage1_demo_pack",
                "source_demo_pack_id": demo_pack_id,
                "source_demo_version": pack.get("version", 1),
                "tech_stack": proj.tech_stack,
                "repo_url": proj.repo_url,
                "hardening": [
                    "HTTPS enforced",
                    "X-Robots-Tag: noindex on staging preview",
                    "Zero WordPress plugins (static/custom runtime)",
                    "Explicit responsive viewport & header guard",
                ],
                "notes": req.notes,
                "built_at": utc_now_iso(),
            }
        else:
            if len(raw_url) < 8 or not re.match(r"^https?://", raw_url, flags=re.I):
                raise ValueError("Vui lòng nhập đường dẫn bản chạy thử hợp lệ bắt đầu bằng https:// (hoặc chọn Bản xem thử GĐ1 cho Website tự phát triển)")
            try:
                stg_dom = normalize_domain(raw_url)
                prod_dom = normalize_domain(proj.domain)
            except ValueError:
                stg_dom = raw_url.rstrip("/").lower()
                prod_dom = f"https://{proj.domain}".rstrip("/").lower()
            if stg_dom == prod_dom:
                raise PermissionDeniedError("A07 is forbidden from deploying directly to live production URL; must use staging")
            staging_url = raw_url
            if impl_type == ImplementationType.CUSTOM_WEB:
                proj.source_demo_pack_id = None
                proj.tech_stack = req.tech_stack.strip() or proj.tech_stack or "Website tự phát triển (HTML / Next.js / Firebase / Cloud Run)"
                proj.repo_url = req.repo_url.strip()
                manifest = {
                    "implementation_type": impl_type.value,
                    "build_version": req.build_version,
                    "staging_url": staging_url,
                    "staging_source": "external_url",
                    "tech_stack": proj.tech_stack,
                    "repo_url": proj.repo_url,
                    "hardening": [
                        "HTTPS enforced",
                        "Zero WordPress plugins (static/custom runtime)",
                        "Explicit responsive viewport & CWV guarded",
                    ],
                    "notes": req.notes,
                    "built_at": utc_now_iso(),
                }
            else:
                proj.source_demo_pack_id = None
                proj.tech_stack = req.theme or "astra-child-tkv"
                manifest = {
                    "implementation_type": impl_type.value,
                    "build_version": req.build_version,
                    "staging_url": staging_url,
                    "staging_source": "wordpress_staging",
                    "theme": req.theme,
                    "plugins": req.plugins,
                    "redirect_301_count": req.redirect_301_count,
                    "hardening": [
                        "DISALLOW_FILE_EDIT=true",
                        "HTTPS enforced",
                        "Explicit img width/height (CLS fix)",
                        "Meta viewport enabled",
                    ],
                    "notes": req.notes,
                    "built_at": utc_now_iso(),
                }

        proj.staging_url = staging_url
        proj.staging_ready = True
        proj.qa_passed = False
        proj.stage = ProjectStage.QA
        proj.wp_build_manifest = manifest
        _mark_milestone(proj, "M4")
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.staging_ready",
            "severity": "info",
            "actor": "A07",
            "target_ref": project_id,
            "details": f"impl={impl_type.value}, version={req.build_version}, staging={staging_url}",
        })
        return proj

    # --- WF09 Independent Live QA & Release Gate (A09) ---
    def run_qa(self, project_id: str, req: QARunRequest) -> dict[str, Any]:
        if req.actor.strip() != "A09":
            raise PermissionDeniedError("Only independent QA Agent 'A09' can certify WF09 QA reports (A07 cannot self-approve)")
        proj = self.get_project(project_id)
        if not proj.staging_ready or not proj.staging_url:
            raise StateConflictError(f"Project {project_id} staging build is not ready for QA")

        if req.skip_live_probe and not proj.is_simulation:
            raise PermissionDeniedError(
                "Dự án thương mại THỰC TẾ bắt buộc quét sống đường dẫn bản chạy thử — không được phép bỏ qua kiểm tra mạng."
            )

        effective_version = req.build_version or str((proj.wp_build_manifest or {}).get("build_version") or "v1.0-staging")
        impl_label = IMPLEMENTATION_LABELS_VI.get(proj.implementation_type.value, proj.implementation_type.value)

        auto_checks: list[str] = []
        auto_defects: list[QADefect] = []
        probe_mode = "skipped_simulation"
        probe_summary: dict[str, Any] = {
            "url": proj.staging_url,
            "probe_mode": "skipped_simulation",
            "note": "Đã bỏ qua quét mạng thật theo tùy chọn dự án MÔ PHỎNG",
        }

        if not req.skip_live_probe:
            probe = self.qa_probe(
                proj.staging_url,
                store=self.store,
                implementation_type=proj.implementation_type.value,
                source_demo_pack_id=proj.source_demo_pack_id if proj.staging_url.startswith("/projects/") else None,
                custom_staging_html=proj.custom_staging_html if proj.staging_url.startswith("/projects/") and proj.custom_staging_html else None,
            )
            ev = evaluate_staging_probe(
                probe,
                implementation_type=proj.implementation_type.value,
                is_simulation=bool(proj.is_simulation),
            )
            auto_checks = ev["checks_passed"]
            auto_defects = ev["defects"]
            probe_mode = ev["probe_mode"]
            probe_summary = ev["summary"]
        else:
            auto_checks = ["simulation_probe_skipped"]

        # Merge manual checks/defects with live probe checks/defects (preserving order & uniqueness)
        merged_checks = list(dict.fromkeys([*auto_checks, *req.checks_passed]))
        seen_defect_ids = {d.id for d in auto_defects}
        merged_defects = [*auto_defects, *[d for d in req.defects if d.id not in seen_defect_ids]]

        open_blockers = [d for d in merged_defects if d.severity in ("critical", "high") and d.status == "open"]
        passed = len(open_blockers) == 0
        recommendation = "pass" if passed else "fail"

        qa_id = f"QA-{len(proj.qa_reports) + 1:02d}-{proj.id[-6:]}"
        approval_id: str | None = None

        if passed:
            proj.qa_passed = True
            proj.stage = ProjectStage.REVIEW
            _mark_milestone(proj, "M5")
            probe_tag = (
                f"quét sống ĐẠT (HTTP {probe_summary.get('http_status', 200)})"
                if probe_mode != "skipped_simulation"
                else "MÔ PHỎNG – đã bỏ qua quét mạng"
            )
            deploy_task_type = (
                "wordpress_production_deploy"
                if proj.implementation_type == ImplementationType.WORDPRESS
                else "custom_web_production_deploy"
            )
            # Automatically create hard Founder Approval Gate for Production Deployment (MP §9)
            task, _ = self.orchestrator.create_task(
                TaskCreateRequest(
                    project_id=project_id,
                    from_agent=AgentId.A09,
                    to_agent=AgentId.A07,
                    task_type=deploy_task_type,
                    priority=Priority.CRITICAL,
                    input_reference=proj.staging_url,
                    expected_output=f"live_production:{proj.domain}",
                    acceptance_criteria=["qa_a09_pass", "pre_deploy_backup_verified", "founder_approved"],
                    idempotency_key=f"wf09:prod_deploy:{project_id}:{effective_version}",
                    requires_approval_action="prod_deploy",
                    approval_impact=(
                        f"Phê duyệt phát hành website chính thức [{impl_label}] ({effective_version} · {probe_tag}) "
                        f"cho {proj.customer_name} ({proj.domain})"
                    ),
                )
            )
            approval_id = task.approval_id
            proj.prod_deploy_approval_id = approval_id
            proj.prod_deploy_task_id = task.task_id
        else:
            proj.qa_passed = False
            proj.stage = ProjectStage.DEV  # bounce back to fix staging URL or site issues

        qa_rec = QAReportRecord(
            id=qa_id,
            project_id=project_id,
            build_version=effective_version,
            staging_url=proj.staging_url,
            tested_by="A09",
            checks_passed=merged_checks,
            defects=merged_defects,
            release_recommendation=recommendation,
            probe_mode=probe_mode,
            probe_summary=probe_summary,
            prod_deploy_approval_id=approval_id,
        )
        proj.qa_reports.append(qa_rec)
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": f"project.qa_{recommendation}",
            "severity": "info" if passed else "high",
            "actor": "A09",
            "target_ref": project_id,
            "details": f"qa={qa_id}, mode={probe_mode}, open_blockers={len(open_blockers)}, approval={approval_id}",
        })
        return {"passed": passed, "qa_report": qa_rec.model_dump(), "project": proj.model_dump()}

    def _normalize_admin_access(
        self,
        proj: ProjectRecord,
        req_access: AdminAccessUpdateRequest | None,
        *,
        production_url: str | None = None,
    ) -> dict[str, Any]:
        is_custom = proj.implementation_type == ImplementationType.CUSTOM_WEB
        prev = dict(proj.admin_access or {})
        base_prod = (
            production_url
            or str((proj.wp_build_manifest or {}).get("production_url") or "")
            or f"https://{proj.domain}"
        ).rstrip("/")

        if req_access is None:
            mode = prev.get("management_mode") or ("agency_care_managed" if is_custom else "self_managed_wp")
            default_login = "" if (is_custom and mode == "agency_care_managed") else (f"{base_prod}/wp-admin" if not is_custom else "")
            default_pwd_method = "agency_managed" if mode == "agency_care_managed" else "client_email_reset"
            return {
                "management_mode": mode,
                "admin_login_url": prev.get("admin_login_url", default_login),
                "admin_username": prev.get("admin_username", ""),
                "admin_email": prev.get("admin_email", ""),
                "password_delivery_method": prev.get("password_delivery_method", default_pwd_method),
                "hosting_provider": prev.get("hosting_provider", ""),
                "hosting_login_url": prev.get("hosting_login_url", ""),
                "domain_registrar": prev.get("domain_registrar", ""),
                "support_channel": prev.get("support_channel") or "Hotline/Zalo THIETKEVIP: 0908 253 547",
                "notes": prev.get("notes", ""),
                "updated_at": utc_now_iso(),
            }

        mode = req_access.management_mode.strip() or (
            "agency_care_managed" if is_custom else "self_managed_wp"
        )
        login_url = req_access.admin_login_url.strip()
        if not login_url and not is_custom and mode == "self_managed_wp":
            login_url = f"{base_prod}/wp-admin"
        pwd_method = req_access.password_delivery_method.strip() or (
            "agency_managed" if mode == "agency_care_managed" else "client_email_reset"
        )
        return {
            "management_mode": mode,
            "admin_login_url": login_url,
            "admin_username": req_access.admin_username.strip(),
            "admin_email": req_access.admin_email.strip(),
            "password_delivery_method": pwd_method,
            "hosting_provider": req_access.hosting_provider.strip(),
            "hosting_login_url": req_access.hosting_login_url.strip(),
            "domain_registrar": req_access.domain_registrar.strip(),
            "support_channel": req_access.support_channel.strip() or "Hotline/Zalo THIETKEVIP: 0908 253 547",
            "notes": req_access.notes.strip(),
            "updated_at": utc_now_iso(),
        }

    def update_admin_access(self, project_id: str, req: AdminAccessUpdateRequest, *, actor: str = "founder") -> ProjectRecord:
        """Update non-secret admin handover metadata on a project (available before or after handover)."""
        proj = self.get_project(project_id)
        proj.admin_access = self._normalize_admin_access(proj, req)
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.admin_access_updated",
            "severity": "info",
            "actor": actor,
            "target_ref": project_id,
            "details": f"mode={proj.admin_access.get('management_mode')}, delivery={proj.admin_access.get('password_delivery_method')}",
        })
        return proj

    # --- Production Handover (strictly gated by Founder 'prod_deploy' approval) ---
    def complete_handover(self, project_id: str, req: HandoverRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.qa_passed or not proj.prod_deploy_approval_id:
            raise StateConflictError(f"Project {project_id} has not passed independent A09 QA")

        apr = self.store.get_approval(proj.prod_deploy_approval_id)
        if apr is None or apr.status != ApprovalStatus.APPROVED:
            raise PermissionDeniedError(
                f"Production deployment blocked: Founder must approve {proj.prod_deploy_approval_id} first (MP §9)"
            )

        if req.skip_live_probe and not proj.is_simulation:
            raise PermissionDeniedError(
                "Dự án thương mại THỰC TẾ bắt buộc kiểm tra sống đường dẫn website chính thức trước khi bàn giao."
            )

        handover_probe_summary: dict[str, Any] = {"probe_mode": "skipped_simulation"}
        if not req.skip_live_probe:
            prod_probe = self.qa_probe(
                req.production_url,
                store=self.store,
                implementation_type=proj.implementation_type.value,
            )
            p_err = prod_probe.get("error")
            p_status = prod_probe.get("http_status")
            p_ssl = prod_probe.get("ssl_valid")
            if p_err or p_status is None or int(p_status) >= 400:
                reason = p_err or f"HTTP {p_status}"
                raise StateConflictError(
                    f"Chưa thể bàn giao: Website chính thức {req.production_url} chưa truy cập được ({reason}). "
                    f"Vui lòng kiểm tra DNS/máy chủ trước khi xác nhận bàn giao!"
                )
            if req.production_url.lower().startswith("https://") and p_ssl is False:
                raise StateConflictError(
                    f"Chưa thể bàn giao: Chứng chỉ bảo mật HTTPS/SSL của {req.production_url} chưa hợp lệ."
                )
            handover_probe_summary = {
                "probe_mode": prod_probe.get("probe_mode", "live_http"),
                "http_status": p_status,
                "latency_ms": prod_probe.get("latency_ms"),
                "ssl_valid": p_ssl,
                "ssl_days_remaining": prod_probe.get("ssl_days_remaining"),
            }

        proj.production_approved = True
        proj.stage = ProjectStage.MAINTENANCE
        proj.admin_access = self._normalize_admin_access(
            proj,
            req.admin_access,
            production_url=req.production_url,
        )
        proj.wp_build_manifest = {
            **dict(proj.wp_build_manifest or {}),
            "production_url": req.production_url,
            "handover_probe": handover_probe_summary,
        }
        _mark_milestone(proj, "M6", approval_id=apr.approval_id)
        _mark_milestone(proj, "M7")
        if not proj.handover_doc_url:
            proj.handover_doc_url = f"/projects/{proj.id}/docs/handover"

        if req.publish_doc and proj.drive_subfolders.get("05_QA_and_Handover") and (
            self.doc_creator is not create_proposal_google_doc or is_workspace_cli_available()
        ):
            handover_md = render_handover_markdown(proj, req.production_url, approval=apr)
            doc_kwargs: dict[str, Any] = {
                "title": f"HANDOVER_{proj.id}_{proj.domain}",
                "markdown_body": handover_md,
                "folder_id": proj.drive_subfolders["05_QA_and_Handover"],
            }
            try:
                if self.doc_creator is create_proposal_google_doc:
                    import tempfile
                    from pathlib import Path

                    with tempfile.TemporaryDirectory(prefix="tkv_ho_vis_") as tmp_dir:
                        vis_specs = build_handover_visual_specs(proj, Path(tmp_dir), approval=apr)
                        doc_kwargs["batch_ops"] = build_handover_gdocs_batch(proj, req.production_url, approval=apr)
                        if vis_specs:
                            doc_kwargs["images_after"] = vis_specs
                        doc = self.doc_creator(**doc_kwargs)
                else:
                    doc = self.doc_creator(**doc_kwargs)
                proj.handover_doc_url = doc["doc_url"]
            except (FileNotFoundError, OSError, RuntimeError):
                proj.handover_doc_url = f"/projects/{proj.id}/docs/handover"

        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.handed_over",
            "severity": "info",
            "actor": req.actor,
            "target_ref": project_id,
            "details": f"prod={req.production_url}, approval={apr.approval_id}",
        })
        return proj
