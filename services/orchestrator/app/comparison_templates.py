"""Non-tech, visual-first Stage 1 Comparison Report template (Current Website vs Proposed Redesign).

Design principle (Founder-approved — 100% understandable for non-technical business owners):
- Replace developer jargon (viewport, CLS, LCP, H1, canonical, schema, noindex) with everyday
  Vietnamese showing real customer impact, visual Google score charts, and Before/After screenshots.
- Preserve 100% factual honesty (zero fabricated numbers, transparent private-preview Google note,
  explicit `[Cần khách cung cấp]` disclosure).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .doc_visuals import (
    plain_finding_vi,
    render_before_after_screenshot_visual,
    render_comparison_scores_visual,
    render_comparison_ux_roadmap_visual,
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
    SOFT_RED,
)
from .models import utc_now_iso

PLACEHOLDER = "[Cần khách cung cấp]"

CMP_ANCHOR_SCORES = "Kết quả đo thực tế trên điện thoại bằng cùng công cụ kiểm tra của Google (trước và sau nâng cấp):"
CMP_ANCHOR_SCREENSHOTS = "Ảnh chụp thực tế so sánh trực tiếp website hiện tại (trái) và bản mẫu đề xuất (phải):"
CMP_ANCHOR_ROADMAP = "6 điểm nâng cấp đáng giá nhất giúp tăng khách liên hệ và quy trình hợp tác 3 bước đơn giản:"

_METRIC_VI: dict[str, tuple[str, str]] = {
    "performance": ("Tốc độ mở trang trên điện thoại", "score"),
    "accessibility": ("Độ dễ đọc & dễ bấm nút", "score"),
    "best-practices": ("Độ an toàn & chuẩn web hiện đại", "score"),
    "seo": ("Hiển thị tìm kiếm Google* (bản mẫu tạm ẩn)", "seo"),
    "LCP (s)": ("Thời gian hiện nội dung chính (giây)", "lower"),
    "CLS": ("Mức độ giật màn hình khi tải (chuẩn ≤ 0,1)", "lower"),
    "TBT (ms)": ("Độ trễ khi bấm nút (ms)", "lower"),
}

_SEV_VI: dict[str, tuple[str, str, str]] = {
    "critical": ("🔴 NẶNG", SOFT_RED, RED_TXT),
    "high": ("🔴 NẶNG", SOFT_RED, RED_TXT),
    "medium": ("🟡 VỪA", SOFT_AMBER, AMBER_TXT),
    "low": ("⚪ NHẸ", SOFT_GRAY, MUTED),
}


def _fmt_num(v: Any) -> str:
    if v is None:
        return "chưa đo"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return str(v)


def _fmt_delta(metric: str, old_v: Any, new_v: Any, delta: Any) -> tuple[str, str, str]:
    if delta is None or old_v is None or new_v is None:
        return ("—", "", MUTED)
    kind = _METRIC_VI.get(metric, ("", "score"))[1]
    if kind == "seo":
        return ("Tạm ẩn bản mẫu*", SOFT_BLUE, BLUE) if delta < 0 else (f"+{delta:g} điểm ✓", SOFT_GREEN, GREEN_TXT)
    if kind == "score":
        if delta > 0:
            return (f"+{delta} điểm ✓", SOFT_GREEN, GREEN_TXT)
        if delta < 0:
            return (f"{delta} điểm", SOFT_AMBER, AMBER_TXT)
        return ("Giữ nguyên", SOFT_GRAY, MUTED)
    if delta < 0:
        return (f"{_fmt_num(delta)} (Tốt hơn) ✓", SOFT_GREEN, GREEN_TXT)
    if delta > 0:
        return (f"+{_fmt_num(delta)}", SOFT_AMBER, AMBER_TXT)
    return ("0 (Đứng yên) ✓", SOFT_GREEN, GREEN_TXT)


def build_comparison_visual_specs(
    source_url: str,
    demo_url: str,
    comparison: dict[str, Any],
    output_dir: Path,
    *,
    has_source_images: bool = False,
    old_shot_path: Path | None = None,
    new_shot_path: Path | None = None,
) -> list[dict[str, str]]:
    """Render visual Google score chart, real Before/After screenshots, and 6-upgrade + 3-step visual."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []

    p1 = render_comparison_scores_visual(comparison, output_dir / "cmp_scores.png")
    if p1:
        specs.append({"path": str(p1), "after": CMP_ANCHOR_SCORES})

    p2 = render_before_after_screenshot_visual(
        source_url,
        demo_url,
        comparison,
        output_dir / "cmp_before_after.png",
        old_shot_path=old_shot_path,
        new_shot_path=new_shot_path,
    )
    if p2:
        specs.append({"path": str(p2), "after": CMP_ANCHOR_SCREENSHOTS})

    p3 = render_comparison_ux_roadmap_visual(
        comparison,
        output_dir / "cmp_ux_roadmap.png",
        has_source_images=has_source_images,
    )
    if p3:
        specs.append({"path": str(p3), "after": CMP_ANCHOR_ROADMAP})
    return specs


def render_comparison_report_markdown(
    profile: dict[str, Any],
    content: dict[str, Any],
    comparison: dict[str, Any],
    demo_url: str,
    niche_label: str,
    buyer_label: str,
    *,
    has_source_images: bool = False,
) -> str:
    o, n = comparison["old"], comparison["new"]
    display_name = content.get("brand_name") or profile.get("site_name") or profile.get("domain") or "Doanh nghiệp"
    resolved = comparison.get("resolved_finding_ids") or []
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)

    score_lines = ["| Tiêu chí đo trên điện thoại | Website hiện tại | Bản mẫu mới | Cải thiện |", "|---|---|---|---|"]
    for r in comparison.get("score_rows") or []:
        vi_name = _METRIC_VI.get(r["metric"], (r["metric"], "score"))[0]
        delta_txt, _, _ = _fmt_delta(r["metric"], r["old"], r["new"], r["delta"])
        score_lines.append(f"| {vi_name} | {_fmt_num(r['old'])} | {_fmt_num(r['new'])} | {delta_txt} |")
    diff_cnt = n["findings_total"] - o["findings_total"]
    score_lines.append(f"| Tổng số vấn đề cần sửa | {o['findings_total']} | {n['findings_total']} | {diff_cnt:+d} lỗi |")

    old_issues = []
    for f in o.get("findings") or []:
        plain_issue, plain_impact, _ = plain_finding_vi(f)
        sev_lbl = _SEV_VI.get(f.get("severity", "low"), ("⚪ NHẸ", "", ""))[0]
        status_txt = "✅ Đã sửa trên bản mẫu" if f.get("id") in resolved else "🔧 Cài khi lên web thật"
        old_issues.append(f"- **{sev_lbl} · {plain_issue}:** {plain_impact} → {status_txt}")
    old_issues_md = "\n".join(old_issues) or "- Không ghi nhận lỗi tự động."

    fit = "\n".join(f"- {x}" for x in content.get("industry_fit_notes") or [])

    return f"""# 📊 BÁO CÁO ĐÁNH GIÁ WEBSITE & BẢN MẪU NÂNG CẤP – {display_name}

- **🌐 Website hiện tại:** {profile.get('final_url')}
- **✨ Xem thử bản mẫu mới (riêng tư, tạm ẩn Google):** {demo_url}
- **📅 Ngày đo:** {utc_now_iso()[:10]} · **🏭 Ngành:** {niche_label} · **🎯 Khách hàng mục tiêu:** {buyer_label}

## 📈 1. Kết quả Đo Thực tế trên Điện thoại

{chr(10).join(score_lines)}

> ℹ️ *Lưu ý về tìm kiếm Google:* Bản xem thử chủ đích tạm ẩn khỏi Google (chế độ riêng tư `noindex`) để bảo vệ website thật; khi triển khai bản chính thức sẽ mở tìm kiếm đầy đủ 100%.

## 🔍 2. Những Hạn chế Hiện tại ({len(resolved)}/{o['findings_total']} vấn đề đã xử lý)

{old_issues_md}

- **Ấn tượng 5 giây đầu:** Tiêu đề lớn rõ năng lực công ty + nút Gọi điện / Zalo nổi bật + ô gửi báo giá gọn chỉ 3 dòng.

## 🎯 3. Phù hợp Doanh nghiệp & Cam kết Minh bạch

{fit}

- Tuyệt đối không bịa số năm, chứng chỉ hay đối tác (**{placeholders}** vị trí ghi `{PLACEHOLDER}`). Bản xem thử miễn phí, riêng tư, hết hạn sau 30 ngày và gỡ ngay nếu Quý công ty yêu cầu.
- **Lộ trình 3 bước:** Trao đổi 20 phút chốt nhu cầu → Làm web & kiểm tra kỹ 6 bước → Bảo hành 90 ngày + chăm sóc & nâng cấp khi cần.
"""


def build_comparison_report_gdocs_batch(
    profile: dict[str, Any],
    content: dict[str, Any],
    comparison: dict[str, Any],
    demo_url: str,
    niche_label: str,
    buyer_label: str,
    *,
    has_source_images: bool = False,
) -> list[dict[str, Any]]:
    """Build a crisp, 100% non-tech `gdocs mutate batch` payload for the Stage 1 Comparison Report."""
    o = comparison["old"]
    display_name = content.get("brand_name") or profile.get("site_name") or profile.get("domain") or "Doanh nghiệp"
    raw_src = (
        profile.get("final_url")
        or o.get("final_url")
        or o.get("url")
        or (f"https://{profile['domain']}" if profile.get("domain") else "")
    )
    source_url = str(raw_src).strip() or "https://thietkevip.com"
    resolved = comparison.get("resolved_finding_ids") or []
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)
    date_str = utc_now_iso()[:10]

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Compact Single-Line Executive Header
        {
            "op": "heading",
            "text": "📊 BÁO CÁO ĐÁNH GIÁ WEBSITE & BẢN MẪU NÂNG CẤP",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 17,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 3,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 10.5,
            "space_below": 3,
            "runs": [
                {"text": "🏢 ", "bold": False, "text_color": NAVY},
                {"text": display_name, "bold": True, "text_color": BLUE},
                {"text": "   •   🌐 Hiện tại: ", "bold": False, "text_color": MUTED},
                {"text": source_url, "bold": True, "text_color": BLUE, "url": source_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 9.8,
            "space_below": 3,
            "runs": [
                {"text": "✨ Xem thử bản mẫu mới (link riêng tư): ", "bold": True, "text_color": GREEN_TXT},
                {"text": demo_url, "bold": True, "text_color": BLUE, "url": demo_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 8.8,
            "space_below": 5,
            "runs": [
                {"text": f"📅 {date_str}  •  🏭 {niche_label}  •  🎯 Khách hàng: {buyer_label}", "bold": False, "italic": True, "text_color": MUTED},
            ],
        },
        {"op": "horizontal-rule"},
    ]

    # SECTION 1: Google Mobile Scores & Customer Experience (Page 1 Top)
    ops.extend([
        {"op": "heading", "text": "📈 1. Kết quả Đo Thực tế trên Điện thoại", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 7, "space_below": 2},
        {"op": "append", "text": CMP_ANCHOR_SCORES, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
    ])

    # SECTION 2: Real Before vs After Screenshots (Fits right under Section 1 on Page 1!)
    ops.extend([
        {"op": "heading", "text": "🖼️ 2. So sánh Trực quan Giao diện Trước & Sau", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 8, "space_below": 2},
        {"op": "append", "text": CMP_ANCHOR_SCREENSHOTS, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
    ])

    # SECTION 3: Plain-Vietnamese Findings Table (Page 2 Top — NO technical error codes!)
    find_rows: list[list[str]] = [["Mức độ", "Điểm yếu trên website hiện tại", "Ảnh hưởng tới khách hàng", "Bản mẫu mới"]]
    find_bg: list[list[str]] = [[""]]
    find_tc: list[list[str]] = [[""]]
    find_bold: list[list[bool]] = [[False]]
    for f in o.get("findings") or []:
        sev_label, s_bg, s_tc = _SEV_VI.get(f.get("severity", "low"), ("⚪ NHẸ", SOFT_GRAY, MUTED))
        plain_issue, plain_impact, _ = plain_finding_vi(f)
        is_fixed = f.get("id") in resolved
        find_rows.append([
            sev_label,
            plain_issue,
            plain_impact,
            "✅ Đã sửa xong" if is_fixed else "🔧 Cài khi mở thật",
        ])
        find_bg.append([s_bg, "", "", SOFT_GREEN if is_fixed else SOFT_AMBER])
        find_tc.append([s_tc, NAVY, BODY, GREEN_TXT if is_fixed else AMBER_TXT])
        find_bold.append([True, True, False, True])

    services_list = [str(s.get("title") or "").strip() for s in (content.get("services") or []) if s.get("title")]
    ops.extend([
        {"op": "heading", "text": f"🔍 3. Chi tiết Các Điểm cần Cải thiện ({len(resolved)}/{o.get('findings_total', 0)} đã xử lý)", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 3},
        {
            "op": "insert-table",
            "table_data": find_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.4,
            "table_col_widths": [62, 134, 184, 88],
            "table_cell_bold": find_bold,
            "table_cell_colors": find_bg,
            "table_cell_text_colors": find_tc,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])
    if services_list:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GRAY,
            "font_family": "Roboto",
            "font_size": 8.6,
            "space_above": 4,
            "space_below": 5,
            "runs": [
                {"text": "🏭 Nhóm sản phẩm / dịch vụ sắp xếp lại trên bản mẫu: ", "bold": True, "text_color": NAVY},
                {"text": " • ".join(services_list), "bold": False, "text_color": BODY},
            ],
        })

    # Visual 3: 6 Upgrades & 3-Step Roadmap
    ops.append({"op": "append", "text": CMP_ANCHOR_ROADMAP, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_above": 4, "space_below": 3})

    # SECTION 4: Business Fit + Honesty Guarantee
    fit_notes = [str(x).strip() for x in (content.get("industry_fit_notes") or []) if str(x).strip()]
    img_short = (
        "Bản mẫu dùng hình ảnh công khai trên website công ty; bản chính thức sẽ thay ảnh gốc độ phân giải cao."
        if has_source_images
        else "Bản mẫu minh họa bố cục & tốc độ thực tế; bản chính thức sẽ đưa toàn bộ ảnh nhà xưởng thật và các trang chi tiết vào."
    )
    ops.extend([
        {"op": "heading", "text": "🛡️ 4. Phù hợp Kinh doanh & Cam kết Minh bạch", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 8, "space_below": 3},
    ])
    for idx, note in enumerate(fit_notes[:3]):
        ops.append({
            "op": "rich-text",
            "indent_start": 12,
            "font_family": "Roboto",
            "font_size": 8.8,
            "space_above": 1,
            "space_below": 3 if idx == len(fit_notes[:3]) - 1 else 1,
            "runs": [
                {"text": "✓ ", "bold": True, "text_color": GREEN_TXT},
                {"text": note, "bold": False, "text_color": BODY},
            ],
        })

    ops.extend([
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 8.6,
            "space_above": 3,
            "space_below": 4,
            "runs": [
                {"text": "⚠️ CAM KẾT TRUNG THỰC: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": (
                        f"Tuyệt đối không tự bịa số năm hoạt động, chứng chỉ hay tên đối tác ({placeholders} chỗ để trống {PLACEHOLDER}). "
                        f"{img_short} Link xem thử hoàn toàn miễn phí, tạm ẩn khỏi Google để giữ riêng tư, tự hết hạn sau 30 ngày và gỡ ngay nếu Quý công ty yêu cầu."
                    ),
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": f"THIETKEVIP AI AGENCY  •  https://thietkevip.com  •  Hotline/Zalo: 0908 253 547  •  Lập riêng cho {display_name}",
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8.2,
            "italic": True,
            "text_color": MUTED,
            "space_above": 3,
        },
    ])
    return ops
