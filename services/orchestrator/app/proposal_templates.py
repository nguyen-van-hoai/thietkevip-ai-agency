"""Non-tech, visual-first WF04 Sales Proposal template (Google Docs batch + 3 Retina Visuals).

Design principle (Founder-approved — 100% understandable for non-technical business owners):
- Preserve 100% of measured facts, deterministic pricing, low-risk AUD-2 entry offer,
  and all 10 mandatory service boundaries (Master Plan §3.2).
- Translate all technical audit jargon (viewport, CLS, LCP, H1, script, Staging, CR) into
  warm, plain Vietnamese while keeping mandatory compliance terms intact.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .doc_visuals import (
    plain_evidence_vi,
    plain_finding_vi,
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
    SOFT_GREEN_BG,
    SOFT_RED,
)
from .models import utc_now_iso

PROP_ANCHOR_AUDIT = "Biểu đồ sức khỏe website hiện tại khi khách mở bằng điện thoại (đo thực tế từ công cụ Google):"
PROP_ANCHOR_OPTIONS = "So sánh trực quan 2 lựa chọn đầu tư (làm trọn gói hoặc đánh giá thử ít rủi ro) và gói chăm sóc hàng tháng:"
PROP_ANCHOR_BOUNDARIES = "10 cam kết rõ ràng về phạm vi thực hiện (không chi phí ẩn) và 3 bước bắt đầu đơn giản:"

_SEV_VI: dict[str, tuple[str, str, str]] = {
    "critical": ("🔴 NẶNG", SOFT_RED, RED_TXT),
    "high": ("🔴 NẶNG", SOFT_RED, RED_TXT),
    "medium": ("🟡 VỪA", SOFT_AMBER, AMBER_TXT),
    "low": ("⚪ NHẸ", SOFT_GRAY, MUTED),
}

_PLAIN_PKG_NAME: dict[str, str] = {
    "AUD-1": "Đánh giá nhanh Website (Gói Cơ bản)",
    "AUD-2": "Đánh giá Chuyên sâu Website & Đối thủ",
    "RDS-1": "Làm mới & Thiết kế lại Website Doanh nghiệp Trọn gói",
    "RDS-2": "Làm mới Website Doanh nghiệp Mở rộng & Đa ngôn ngữ",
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


def _plain_line_desc(it: Any, pkg: dict[str, Any]) -> str:
    code = str(getattr(it, "code", ""))
    if code in _PLAIN_PKG_NAME:
        tpl = int(pkg.get("included_templates", 0))
        posts = int(pkg.get("included_migrated_posts", 0))
        extra_str = f", chuyển sẵn ≤{posts} bài/sản phẩm cũ" if posts else ""
        return f"{_PLAIN_PKG_NAME[code]} (gồm ≤{tpl} mẫu trang{extra_str})"
    if code == "ADD-TPL":
        return "Thiết kế thêm mẫu trang bổ sung ngoài gói tiêu chuẩn"
    if code == "ADD-MIG":
        return "Chuyển thêm bài viết / sản phẩm cũ sang website mới"
    return str(getattr(it, "description", ""))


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
    """Render the 3 plain-Vietnamese visual PNGs for WF04 Sales Proposal."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []

    inc_tpl = _total_templates(pkg, line_items)
    inc_posts = _total_posts(pkg, line_items)
    timeline = str(pkg.get("timeline_days") or "3–5 tuần làm việc")
    plain_name = _PLAIN_PKG_NAME.get(package_code, str(pkg.get("name") or package_code))

    p1 = render_proposal_audit_health_visual(audit, package_code, output_dir / "prop_audit_health.png")
    if p1:
        specs.append({"path": str(p1), "after": PROP_ANCHOR_AUDIT})

    p2 = render_proposal_solution_options_visual(
        package_code=package_code,
        package_name=plain_name,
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
    """Build a crisp 2-page, 100% non-tech `gdocs mutate batch` payload for WF04 Sales Proposal."""
    site_url = str(audit.get("final_url") or f"https://{domain}")
    audit_id = str(audit.get("audit_id") or "—")
    date_lbl = date_str or utc_now_iso()[:10]
    findings = audit.get("findings") or []
    top_f = _top_findings(audit, limit=6)
    is_approved = status == "approved"

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Compact Single-Line Executive Header
        {
            "op": "heading",
            "text": "💼 ĐỀ XUẤT NÂNG CẤP & LÀM MỚI WEBSITE",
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
            "space_below": 3,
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
            "font_size": 8.8,
            "space_below": 5,
            "runs": [
                {
                    "text": (
                        f"{f'Mã hồ sơ: {proposal_id}  •  ' if proposal_id else ''}"
                        f"Phiên bản: v{version}  •  📅 Ngày lập: {date_lbl}  •  "
                        f"Dữ liệu kiểm tra thực tế từ Google (Mã: {audit_id})"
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
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "✅ ĐỀ XUẤT CHÍNH THỨC: ", "bold": True, "text_color": GREEN_TXT},
                {
                    "text": (
                        f"Phương án gói {package_code} ({_fmt_vnd(total_vnd)}) lập trên số liệu đo thực tế website Quý công ty "
                        "— đã được Giám đốc THIETKEVIP kiểm duyệt."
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
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "⏳ BẢN NHÁP CHỜ KIỂM DUYỆT: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": "Hồ sơ báo giá dự kiến chờ Giám đốc THIETKEVIP xác nhận trước khi gửi chính thức tới Quý công ty.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        })

    ops.append({"op": "horizontal-rule"})

    # SECTION 1: Measured Website Health Visual + Plain-Vietnamese Findings Table
    find_rows: list[list[str]] = [["Mức độ", "Vấn đề trên website hiện tại", "Thực tế ghi nhận", "Cách chúng tôi xử lý"]]
    find_bg: list[list[str]] = [[""]]
    find_tc: list[list[str]] = [[""]]
    find_bold: list[list[bool]] = [[False]]

    if top_f:
        for f in top_f:
            sev_lbl, s_bg, s_tc = _SEV_VI.get(str(f.get("severity", "low")).lower(), ("⚪ NHẸ", SOFT_GRAY, MUTED))
            plain_issue, _, plain_fix = plain_finding_vi(f)
            ev_txt = plain_evidence_vi(f)
            find_rows.append([sev_lbl, plain_issue, ev_txt, plain_fix])
            find_bg.append([s_bg, "", "", ""])
            find_tc.append([s_tc, NAVY, MUTED, BODY])
            find_bold.append([True, True, False, False])
    else:
        find_rows.append(["⚪ NHẸ", "Không có lỗi kỹ thuật tự động", "Website hoạt động cơ bản", "Đánh giá thêm bố cục bán hàng trực tiếp"])
        find_bg.append([SOFT_GRAY, "", "", ""])
        find_tc.append([MUTED, NAVY, MUTED, BODY])
        find_bold.append([True, True, False, False])

    ops.extend([
        {
            "op": "heading",
            "text": f"📊 1. Hiện trạng Website Quý công ty ({len(findings)} điểm cần cải thiện)",
            "level": "2",
            "font_family": "Roboto",
            "font_size": 13.5,
            "bold": True,
            "text_color": NAVY,
            "space_above": 8,
            "space_below": 2,
        },
        {
            "op": "append",
            "text": PROP_ANCHOR_AUDIT,
            "font_family": "Roboto",
            "font_size": 8.8,
            "italic": True,
            "text_color": MUTED,
            "space_below": 2,
        },
        {
            "op": "insert-table",
            "table_data": find_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.2,
            "table_col_widths": [62, 134, 122, 150],
            "table_cell_bold": find_bold,
            "table_cell_colors": find_bg,
            "table_cell_text_colors": find_tc,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 2: Visual Solution Options + Plain-Vietnamese Pricing Breakdown Table
    price_rows: list[list[str]] = [["Mã", "Hạng mục thực hiện", "SL", "Đơn giá", "Thành tiền"]]
    price_bold: list[list[bool]] = [[False]]
    price_bg: list[list[str]] = [[""]]
    price_tc: list[list[str]] = [[""]]

    for it in line_items:
        code = str(getattr(it, "code", ""))
        desc = _plain_line_desc(it, pkg)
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
            "Tùy chọn Chăm sóc & Bảo trì / tháng (Sao lưu · Cập nhật an toàn · Theo dõi 24/7)",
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
            "text": f"💎 2. Giải pháp Đề xuất & Báo giá Dự kiến (Gói {package_code})",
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
            "font_size": 8.6,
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
            "table_font_size": 8.3,
            "table_col_widths": [54, 224, 34, 78, 78],
            "table_cell_bold": price_bold,
            "table_cell_colors": price_bg,
            "table_cell_text_colors": price_tc,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 3: 10 Plain-Vietnamese Service Commitments + Honesty Banner + Confirmation Box
    confirm_rows = [
        ["ĐƠN VỊ ĐỀ XUẤT — THIETKEVIP.COM", "XÁC NHẬN PHƯƠNG ÁN — ĐẠI DIỆN KHÁCH HÀNG"],
        [
            "Nguyễn Văn Hoài · Giám đốc THIETKEVIP\n📞 0908 253 547  •  ✉️ vanhoai@gmail.com",
            f"☐ Hẹn trao đổi 20–30'  |  ☐ AUD-2 (trừ 100%)  |  ☐ Gói {package_code}\nĐại diện / Ngày xác nhận: ........................................",
        ],
    ]

    ops.extend([
        {
            "op": "heading",
            "text": "🛡️ 3. 10 Cam kết Minh bạch & Bước tiếp theo",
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
                {"text": "⚠️ CAM KẾT TRUNG THỰC: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": (
                        "Tối ưu chuẩn Google & giữ nguyên link cũ (301 Redirect), không đưa ra cam kết vô căn cứ về thứ hạng hay doanh thu. "
                        "Yêu cầu làm thêm ngoài hợp đồng báo giá rõ 500.000 ₫/giờ khi hai bên xác nhận bằng văn bản."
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
