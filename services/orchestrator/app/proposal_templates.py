"""Visual-first, concise WF04 Sales Proposal template (Google Docs batch + Visual PNGs + Markdown).

Design principle (Founder-approved — unified across all 5 client-facing docs):
- Preserve 100% of measured audit facts, deterministic pricing, zero-risk AUD-2 entry offer,
  and all 10 mandatory service boundaries (Master Plan §3.2).
- Replace walls of plain text & raw unstyled tables with crisp icons, visual PageSpeed/CWV charts,
  side-by-side investment cards, and a 10-tile service boundary grid embedded as 2x Retina PNGs.
- Strictly zero fabricated metrics or unfounded SEO/traffic/revenue guarantees (MP §9 & §31.8).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .doc_visuals import (
    render_proposal_audit_health_visual,
    render_proposal_boundaries_roadmap_visual,
    render_proposal_solution_options_visual,
)
from .handover_templates import (
    AMBER_TXT,
    BLUE,
    BODY,
    BORDER,
    GREEN_TXT,
    HDR_BG,
    HDR_TXT,
    MUTED,
    NAVY,
    RED_TXT,
    SOFT_AMBER,
    SOFT_BLUE,
    SOFT_GRAY,
    SOFT_GREEN,
    SOFT_GREEN_BG,
    SOFT_RED,
)
from .models import utc_now_iso

PROP_ANCHOR_AUDIT = "Biểu đồ đo lường thực tế sức khỏe website trên di động (Google PageSpeed Insights & THIETKEVIP Audit Engine):"
PROP_ANCHOR_OPTIONS = "So sánh trực quan phương án triển khai chính, lựa chọn khởi đầu giảm rủi ro (AUD-2) và tùy chọn chăm sóc định kỳ:"
PROP_ANCHOR_BOUNDARIES = "10 ranh giới dịch vụ minh bạch (chống phát sinh ẩn) và 3 bước hợp tác tiếp theo:"

_SEV_VI: dict[str, tuple[str, str, str]] = {
    "critical": ("🔴 NGHIÊM TRỌNG", SOFT_RED, RED_TXT),
    "high": ("🔴 CAO", SOFT_RED, RED_TXT),
    "medium": ("🟡 TRUNG BÌNH", SOFT_AMBER, AMBER_TXT),
    "low": ("⚪ THẤP", SOFT_GRAY, MUTED),
}


def _fmt_vnd(amount: int | float | None) -> str:
    return f"{int(amount or 0):,}".replace(",", ".") + " ₫"


def _top_findings(audit: dict[str, Any], limit: int = 6) -> list[dict[str, Any]]:
    findings = list(audit.get("findings") or [])
    sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return sorted(findings, key=lambda x: sev_order.get(str(x.get("severity", "low")).lower(), 9))[:limit]


def _total_templates(pkg: dict[str, Any], line_items: list[Any]) -> int:
    extra = sum(int(getattr(it, "quantity", 0) or 0) for it in line_items if getattr(it, "code", "") == "ADD-TPL")
    return int(pkg.get("included_templates", 0)) + extra


def _total_posts(pkg: dict[str, Any], line_items: list[Any]) -> int:
    extra = sum(int(getattr(it, "quantity", 0) or 0) for it in line_items if getattr(it, "code", "") == "ADD-MIG")
    return int(pkg.get("included_migrated_posts", 0)) + extra


def build_proposal_visual_specs(
    audit: dict[str, Any],
    package_code: str,
    pkg: dict[str, Any],
    line_items: list[Any],
    total_vnd: int,
    include_care_option: bool,
    output_dir: Path,
    *,
    care_monthly_vnd: int = 1_000_000,
) -> list[dict[str, str]]:
    """Render the 3 visual PNGs for WF04 Sales Proposal (gracefully skips if headless Chrome unavailable)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []

    inc_tpl = _total_templates(pkg, line_items)
    inc_posts = _total_posts(pkg, line_items)
    timeline = str(pkg.get("timeline_days") or "3–5 tuần làm việc")

    p1 = render_proposal_audit_health_visual(audit, package_code, output_dir / "prop_audit_health.png")
    if p1:
        specs.append({"path": str(p1), "after": PROP_ANCHOR_AUDIT})

    p2 = render_proposal_solution_options_visual(
        package_code=package_code,
        package_name=str(pkg.get("name") or package_code),
        total_vnd=total_vnd,
        included_templates=inc_tpl,
        included_posts=inc_posts,
        timeline_days=timeline,
        include_care_option=include_care_option,
        output_path=output_dir / "prop_solution_options.png",
        care_monthly_vnd=care_monthly_vnd,
    )
    if p2:
        specs.append({"path": str(p2), "after": PROP_ANCHOR_OPTIONS})

    p3 = render_proposal_boundaries_roadmap_visual(
        included_templates=inc_tpl,
        included_posts=inc_posts,
        timeline_days=timeline,
        package_code=package_code,
        output_path=output_dir / "prop_boundaries_next.png",
    )
    if p3:
        specs.append({"path": str(p3), "after": PROP_ANCHOR_BOUNDARIES})

    return specs


def build_proposal_gdocs_batch(
    company_name: str,
    domain: str,
    audit: dict[str, Any],
    package_code: str,
    pkg: dict[str, Any],
    line_items: list[Any],
    total_vnd: int,
    include_care_option: bool,
    version: int,
    *,
    proposal_id: str = "",
    status: str = "needs_review",
    date_str: str | None = None,
    care_monthly_vnd: int = 1_000_000,
) -> list[dict[str, Any]]:
    """Build a concise, visual-first `gdocs mutate batch` JSON payload for WF04 Sales Proposal."""
    site_url = str(audit.get("final_url") or f"https://{domain}")
    audit_id = str(audit.get("audit_id") or "—")
    audit_scope = str(audit.get("scope") or "single_page")
    http_status = audit.get("http_status", "n/a")
    date_lbl = date_str or utc_now_iso()[:10]
    findings = audit.get("findings") or []
    top_f = _top_findings(audit, limit=6)
    is_approved = status == "approved"

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Compact Executive Header
        {
            "op": "heading",
            "text": "💼 ĐỀ XUẤT NÂNG CẤP & THIẾT KẾ LẠI WEBSITE",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 18,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 3,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 11,
            "space_below": 4,
            "runs": [
                {"text": "🏢 ", "bold": False, "text_color": NAVY},
                {"text": company_name, "bold": True, "text_color": BLUE},
                {"text": "   •   🌐 ", "bold": False, "text_color": MUTED},
                {"text": site_url, "bold": True, "text_color": BLUE, "url": site_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 9,
            "space_below": 6,
            "runs": [
                {
                    "text": (
                        f"{f'Mã: {proposal_id}  •  ' if proposal_id else ''}"
                        f"Phiên bản: v{version}  •  📅 {date_lbl}  •  "
                        f"Audit kiểm chứng: {audit_id} ({audit_scope} · HTTP {http_status} · approved)"
                    ),
                    "bold": False,
                    "text_color": MUTED,
                },
            ],
        },
    ]

    if is_approved:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 9.5,
            "space_below": 6,
            "runs": [
                {"text": "✅ ĐỀ XUẤT ĐÃ PHÊ DUYỆT NỘI BỘ: ", "bold": True, "text_color": GREEN_TXT},
                {
                    "text": (
                        f"Đề xuất gói {package_code} ({_fmt_vnd(total_vnd)}) lập trên dữ liệu đo thực tế từ Audit {audit_id} "
                        "— sẵn sàng trình bày cùng Quý công ty."
                    ),
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        })
    else:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 9.5,
            "space_below": 6,
            "runs": [
                {"text": "⏳ BẢN NHÁP CHỜ FOUNDER DUYỆT: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": "Hồ sơ báo giá dự kiến chờ Founder THIETKEVIP phê duyệt cổng final_quote trước khi gửi chính thức tới khách hàng.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        })

    ops.append({"op": "horizontal-rule"})

    # SECTION 1: Measured Website Health Visual + Compact Findings Table
    find_rows: list[list[str]] = [["Mức độ", "Vấn đề đo được (Mã)", "Bằng chứng thực tế", "Giải pháp khắc phục"]]
    find_bg: list[list[str]] = [[""]]
    find_tc: list[list[str]] = [[""]]
    find_bold: list[list[bool]] = [[False]]

    if top_f:
        for f in top_f:
            sev_lbl, s_bg, s_tc = _SEV_VI.get(str(f.get("severity", "low")).lower(), ("⚪ THẤP", SOFT_GRAY, MUTED))
            issue_txt = f"{f.get('issue', '')} ({f.get('id', '')})"
            ev_raw = str(f.get("evidence", "")).split(";")[0].strip()
            ev_txt = ev_raw.replace("<", "‹").replace(">", "›")
            rec_txt = str(f.get("recommendation", ""))
            find_rows.append([sev_lbl, issue_txt, ev_txt, rec_txt])
            find_bg.append([s_bg, "", "", ""])
            find_tc.append([s_tc, NAVY, MUTED, BODY])
            find_bold.append([True, True, False, False])
    else:
        find_rows.append(["⚪ THẤP", "Không có lỗi kỹ thuật tự động", "—", "Tiếp tục đánh giá UX/chuyển đổi thủ công"])
        find_bg.append([SOFT_GRAY, "", "", ""])
        find_tc.append([MUTED, NAVY, MUTED, BODY])
        find_bold.append([True, True, False, False])

    ops.extend([
        {
            "op": "heading",
            "text": f"📊 1. Chẩn đoán Hiện trạng Website ({len(findings)} phát hiện đo thực tế)",
            "level": "2",
            "font_family": "Roboto",
            "font_size": 13.5,
            "bold": True,
            "text_color": NAVY,
            "space_above": 8,
            "space_below": 3,
        },
        {
            "op": "append",
            "text": PROP_ANCHOR_AUDIT,
            "font_family": "Roboto",
            "font_size": 9,
            "italic": True,
            "text_color": MUTED,
            "space_below": 3,
        },
        {
            "op": "insert-table",
            "table_data": find_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.2,
            "table_col_widths": [76, 144, 108, 140],
            "table_cell_bold": find_bold,
            "table_cell_colors": find_bg,
            "table_cell_text_colors": find_tc,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 2: Visual Solution Options + Compact Pricing Breakdown Table
    price_rows: list[list[str]] = [["Mã", "Hạng mục triển khai", "SL", "Đơn giá", "Thành tiền"]]
    price_bold: list[list[bool]] = [[False]]
    price_bg: list[list[str]] = [[""]]
    price_tc: list[list[str]] = [[""]]

    for it in line_items:
        code = str(getattr(it, "code", ""))
        desc = str(getattr(it, "description", ""))
        qty = str(getattr(it, "quantity", 1))
        unit = _fmt_vnd(getattr(it, "unit_vnd", 0))
        sub = _fmt_vnd(getattr(it, "subtotal_vnd", 0))
        price_rows.append([code, desc, qty, unit, sub])
        price_bold.append([True, False, False, False, True])
        price_bg.append([SOFT_GRAY, "", "", "", ""])
        price_tc.append([NAVY, BODY, BODY, MUTED, NAVY])

    price_rows.append(["TỔNG", "Tổng chi phí dự kiến (chưa VAT)", "—", "—", _fmt_vnd(total_vnd)])
    price_bold.append([True, True, False, False, True])
    price_bg.append([SOFT_BLUE, SOFT_BLUE, SOFT_BLUE, SOFT_BLUE, SOFT_BLUE])
    price_tc.append([NAVY, NAVY, MUTED, MUTED, BLUE])

    if include_care_option:
        price_rows.append([
            "CARE",
            "Tùy chọn Website Care Business / tháng (Backup · Cập nhật Staging · Uptime/SSL/Form)",
            "Tùy chọn",
            _fmt_vnd(care_monthly_vnd),
            _fmt_vnd(care_monthly_vnd),
        ])
        price_bold.append([True, False, False, False, True])
        price_bg.append([SOFT_GREEN_BG, SOFT_GREEN_BG, SOFT_GREEN_BG, SOFT_GREEN_BG, SOFT_GREEN_BG])
        price_tc.append([GREEN_TXT, BODY, MUTED, MUTED, GREEN_TXT])

    ops.extend([
        {
            "op": "heading",
            "text": f"💎 2. Giải pháp Đề xuất & Báo giá Dự kiến ({package_code})",
            "level": "2",
            "font_family": "Roboto",
            "font_size": 13.5,
            "bold": True,
            "text_color": NAVY,
            "space_above": 22,
            "space_below": 2,
        },
        {
            "op": "append",
            "text": PROP_ANCHOR_OPTIONS,
            "font_family": "Roboto",
            "font_size": 8.8,
            "italic": True,
            "text_color": MUTED,
            "space_below": 2,
        },
        {
            "op": "insert-table",
            "table_data": price_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.4,
            "table_col_widths": [54, 224, 34, 78, 78],
            "table_cell_bold": price_bold,
            "table_cell_colors": price_bg,
            "table_cell_text_colors": price_tc,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 3: 10 Mandatory Boundaries Visual + Honesty Banner + Next Step / Confirmation Table
    confirm_rows = [
        ["ĐƠN VỊ ĐỀ XUẤT — THIETKEVIP.COM", "XÁC NHẬN PHƯƠNG ÁN — ĐẠI DIỆN KHÁCH HÀNG"],
        [
            "Nguyễn Văn Hoài · Founder THIETKEVIP\n📞 0908 253 547  •  ✉️ vanhoai@gmail.com",
            f"☐ Hẹn trao đổi 20–30'  |  ☐ AUD-2 (trừ 100%)  |  ☐ {package_code}\nĐại diện / Ngày xác nhận: ........................................",
        ],
    ]

    ops.extend([
        {
            "op": "heading",
            "text": "🛡️ 3. Ranh giới Dịch vụ Minh bạch & Bước tiếp theo",
            "level": "2",
            "font_family": "Roboto",
            "font_size": 13.5,
            "bold": True,
            "text_color": NAVY,
            "space_above": 6,
            "space_below": 2,
        },
        {
            "op": "append",
            "text": PROP_ANCHOR_BOUNDARIES,
            "font_family": "Roboto",
            "font_size": 8.6,
            "italic": True,
            "text_color": MUTED,
            "space_below": 2,
        },
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 8.2,
            "space_above": 2,
            "space_below": 3,
            "runs": [
                {"text": "⚠️ MINH BẠCH: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": (
                        "Chuẩn hóa SEO kỹ thuật & 301 Redirect, không đưa ra cam kết vô căn cứ về thứ hạng/doanh thu. "
                        "Phát sinh ngoài phạm vi báo giá 500.000 ₫/giờ khi hai bên xác nhận văn bản."
                    ),
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {
            "op": "insert-table",
            "table_data": confirm_rows,
            "table_header_bg_color": "#F1F3F4",
            "table_header_text_color": NAVY,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.2,
            "table_col_widths": [210, 258],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])
    return ops
