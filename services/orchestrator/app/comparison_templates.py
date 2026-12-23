"""Visual-first, concise Stage 1 Comparison Report template (Old Website vs Redesign Demo).

Design principle (Founder-approved):
- Show measured metrics with bar charts, KPI delta cards, and real Before/After website
  screenshots instead of long paragraphs or dense 4-column prose tables.
- Preserve 100% factual honesty (zero fabricated numbers, transparent `noindex` SEO note,
  explicit `[Cần khách cung cấp]` disclosure).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .doc_visuals import (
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
    SOFT_GREEN_BG,
    SOFT_RED,
)
from .models import utc_now_iso

PLACEHOLDER = "[Cần khách cung cấp]"

CMP_ANCHOR_SCORES = "Biểu đồ đo lường thực tế trên di động bằng cùng một công cụ (Google PageSpeed Insights + THIETKEVIP Audit Engine):"
CMP_ANCHOR_SCREENSHOTS = "Hình ảnh trực quan đối chiếu giao diện website hiện tại và bản Redesign Demo đề xuất:"
CMP_ANCHOR_ROADMAP = "6 nâng cấp UX/UI cốt lõi cho khách mua B2B và lộ trình hợp tác 3 bước:"

_METRIC_VI: dict[str, tuple[str, str]] = {
    "performance": ("Hiệu năng di động (Performance)", "score"),
    "accessibility": ("Khả năng truy cập (Accessibility)", "score"),
    "best-practices": ("Chuẩn kỹ thuật web (Best Practices)", "score"),
    "seo": ("SEO kỹ thuật* (xem ghi chú noindex)", "seo"),
    "LCP (s)": ("Tốc độ hiển thị chính – LCP (giây)", "lower"),
    "CLS": ("Độ ổn định bố cục – CLS (chuẩn ≤ 0,1)", "lower"),
    "TBT (ms)": ("Thời gian chờ phản hồi – TBT (ms)", "lower"),
}

_SEV_VI: dict[str, tuple[str, str, str]] = {
    "critical": ("🔴 NGHIÊM TRỌNG", SOFT_RED, RED_TXT),
    "high": ("🔴 CAO", SOFT_RED, RED_TXT),
    "medium": ("🟡 TRUNG BÌNH", SOFT_AMBER, AMBER_TXT),
    "low": ("⚪ THẤP", SOFT_GRAY, MUTED),
}

_BENEFIT_BY_FINDING: dict[str, tuple[str, str]] = {
    "MOB-VIEWPORT": ("Chuẩn hiển thị điện thoại", "Xem thông số mượt trên smartphone tại nhà xưởng, không cần phóng to/thu nhỏ."),
    "CWV-CLS-POOR": ("Hết nhảy khung (CLS = 0)", "Đọc thông số và bấm nút gọi/báo giá chính xác, giảm thoát trang sớm."),
    "CWV-LCP-POOR": ("Tải nhanh trên mạng 4G", "Nội dung chính hiển thị tức thì, giữ chân khách tìm kiếm từ Google."),
    "PERF-SCRIPTS": ("Gọn nhẹ mã nguồn", "Loại bỏ script thừa gây nặng máy khi truy cập bằng điện thoại."),
    "SEO-H1-MISSING": ("Định vị rõ trong 5 giây đầu", "Khách B2B nhận diện ngay năng lực cốt lõi ngay khi mở trang."),
    "SEO-SCHEMA": ("Google hiểu rõ doanh nghiệp", "Chuẩn hóa dữ liệu công ty (JSON-LD Organization) tăng uy tín tìm kiếm."),
    "A11Y-IMG-ALT": ("Tối ưu SEO hình ảnh", "Hình ảnh máy móc/sản phẩm có mô tả Alt rõ ràng cho Google Hình ảnh."),
    "A11Y-LANG": ("Chuẩn ngôn ngữ tiếng Việt", "Tối ưu nhận diện thị trường mục tiêu và khả năng truy cập."),
    "CRO-NO-FORM": ("Nhận báo giá 24/7", "Biểu mẫu 3 trường gọn nhẹ giúp khách gửi nhu cầu cả ngoài giờ hành chính."),
    "CRO-NO-CONTACT": ("Kết nối 1 chạm", "Nút Gọi điện & Zalo cố định dễ bấm trên mọi kích thước màn hình."),
}


def _fmt_num(v: Any) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return str(v)


def _fmt_delta(metric: str, old_v: Any, new_v: Any, delta: Any) -> tuple[str, str, str]:
    if delta is None or old_v is None or new_v is None:
        return ("—", "", MUTED)
    kind = _METRIC_VI.get(metric, ("", "score"))[1]
    if kind == "seo":
        return (f"{delta:+g} (do noindex*)", SOFT_BLUE, BLUE) if delta < 0 else (f"{delta:+g} ✓", SOFT_GREEN, GREEN_TXT)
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
    return ("0 (Đạt chuẩn) ✓", SOFT_GREEN, GREEN_TXT)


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
    """Render visual KPI bar chart, real Before/After screenshots, and UX+Roadmap cards."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []

    p1 = render_comparison_scores_visual(comparison, output_dir / "cmp_scores.png")
    if p1:
        specs.append({
            "path": str(p1),
            "after": CMP_ANCHOR_SCORES,
            "alt_title": "BIỂU ĐỒ ĐIỂM GOOGLE PAGESPEED & CWV",
            "alt_description": "Biểu đồ so sánh điểm Performance, Accessibility, Best Practices, LCP, CLS và điểm rủi ro giữa website cũ và bản Demo",
        })

    p2 = render_before_after_screenshot_visual(
        source_url,
        demo_url,
        comparison,
        output_dir / "cmp_before_after.png",
        old_shot_path=old_shot_path,
        new_shot_path=new_shot_path,
    )
    if p2:
        specs.append({
            "path": str(p2),
            "after": CMP_ANCHOR_SCREENSHOTS,
            "alt_title": "SO SÁNH GIAO DIỆN TRƯỚC VÀ SAU",
            "alt_description": f"Ảnh chụp thực tế website hiện tại ({source_url}) đặt cạnh bản Redesign Demo ({demo_url})",
        })

    p3 = render_comparison_ux_roadmap_visual(
        comparison,
        output_dir / "cmp_ux_roadmap.png",
        has_source_images=has_source_images,
    )
    if p3:
        specs.append({
            "path": str(p3),
            "after": CMP_ANCHOR_ROADMAP,
            "alt_title": "6 NÂNG CẤP UX/UI & LỘ TRÌNH 3 BƯỚC",
            "alt_description": "6 trụ cột nâng cấp trải nghiệm người dùng B2B và lộ trình hợp tác 3 bước của THIETKEVIP",
        })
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
    remaining = comparison.get("remaining_finding_ids") or []
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)

    score_lines = ["| Chỉ số đo lường (Mobile) | Website hiện tại | Bản Demo mới | Chênh lệch |", "|---|---|---|---|"]
    for r in comparison.get("score_rows") or []:
        vi_name = _METRIC_VI.get(r["metric"], (r["metric"], "score"))[0]
        delta_txt, _, _ = _fmt_delta(r["metric"], r["old"], r["new"], r["delta"])
        score_lines.append(f"| {vi_name} | {_fmt_num(r['old'])} | {_fmt_num(r['new'])} | {delta_txt} |")
    diff_cnt = n["findings_total"] - o["findings_total"]
    diff_sev = comparison["severity_points_new"] - comparison["severity_points_old"]
    score_lines.append(f"| Số nhóm lỗi phát hiện | {o['findings_total']} | {n['findings_total']} | {diff_cnt:+d} lỗi |")
    score_lines.append(f"| Điểm rủi ro kỹ thuật | {comparison['severity_points_old']} | {comparison['severity_points_new']} | {diff_sev:+d} điểm |")

    old_issues = "\n".join(
        f"- **{_SEV_VI.get(f['severity'], (f['severity'], '', ''))[0]} · {f['issue']}** (`{f['id']}`) → {'✅ Đã khắc phục' if f['id'] in resolved else '🔧 Xử lý khi go-live'}"
        for f in o.get("findings") or []
    ) or "- Không ghi nhận lỗi tự động."

    benefits = "\n".join(
        f"- **{_BENEFIT_BY_FINDING[i][0]}:** {_BENEFIT_BY_FINDING[i][1]}" for i in resolved if i in _BENEFIT_BY_FINDING
    ) or "- Cải thiện toàn diện giao diện và tốc độ trên di động."
    fit = "\n".join(f"- {x}" for x in content.get("industry_fit_notes") or [])

    return f"""# 📊 BÁO CÁO PHÂN TÍCH UX/UI & SO SÁNH BẢN REDESIGN DEMO – {display_name}

- **🌐 Website hiện tại:** {profile.get('final_url')}
- **✨ Bản Redesign Demo (riêng tư, noindex):** {demo_url}
- **📅 Ngày đo:** {utc_now_iso()[:10]} · **🏭 Ngành:** {niche_label} · **🎯 Khách mua:** {buyer_label}

## 📈 1. Bảng điểm Đo lường Thực tế (Mobile)

{chr(10).join(score_lines)}

> ℹ️ *Ghi chú SEO:* Link demo chủ đích gắn thẻ `noindex` để giữ riêng tư và không trùng lặp với website thật; bản chính thức sẽ mở index đầy đủ.

## 🔍 2. Chẩn đoán Hạn chế Hiện tại ({len(resolved)}/{o['findings_total']} lỗi đã khắc phục)

{old_issues}

- **Định vị 5 giây đầu (Hero):** 1 thẻ H1 rõ năng lực + CTA nổi bật + Form báo giá 3 trường + chuẩn di động.
- **Cần cấu hình khi go-live:** {", ".join(f"`{i}`" for i in remaining) or "không"}.

## 🎯 3. Lợi ích Kinh doanh & Mức độ Phù hợp Ngành

{benefits}

**Phù hợp mô hình kinh doanh:**
{fit}

## 🛡️ 4. Minh bạch & Lộ trình 3 Bước

- Có **{placeholders}** vị trí `{PLACEHOLDER}` (tuyệt đối không bịa số liệu/chứng chỉ). Link demo riêng tư (`noindex`), hết hạn sau 30 ngày.
- **Bước 1:** Trao đổi 20 phút chốt phạm vi → **Bước 2:** Triển khai & QA độc lập GĐ2 → **Bước 3:** Bảo hành 90 ngày + Bảo trì GĐ3 ⇄ Nâng cấp GĐ4.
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
    """Build a concise, visual-first `gdocs mutate batch` JSON payload for the Stage 1 Comparison Report."""
    o = comparison["old"]
    display_name = content.get("brand_name") or profile.get("site_name") or profile.get("domain") or "Doanh nghiệp"
    source_url = profile.get("final_url") or f"https://{profile.get('domain', '')}"
    resolved = comparison.get("resolved_finding_ids") or []
    remaining = comparison.get("remaining_finding_ids") or []
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)
    date_str = utc_now_iso()[:10]

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Compact Executive Header
        {
            "op": "heading",
            "text": "📊 BÁO CÁO PHÂN TÍCH UX/UI & SO SÁNH REDESIGN DEMO",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 20,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 4,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 11,
            "space_below": 4,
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
            "font_size": 10,
            "space_below": 4,
            "runs": [
                {"text": "✨ Bản Demo đề xuất (riêng tư, noindex): ", "bold": True, "text_color": GREEN_TXT},
                {"text": demo_url, "bold": True, "text_color": BLUE, "url": demo_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 9,
            "space_below": 6,
            "runs": [
                {"text": f"📅 {date_str}  •  🏭 {niche_label}  •  🎯 {buyer_label}", "bold": False, "italic": True, "text_color": MUTED},
            ],
        },
        {"op": "horizontal-rule"},
    ]

    # SECTION 1: Visual Mobile Score Chart & KPI Gauges
    ops.extend([
        {"op": "heading", "text": "📈 1. Kết quả Đo lường Thực tế trên Di động", "level": "2", "font_family": "Roboto", "font_size": 14, "bold": True, "text_color": NAVY, "space_above": 10, "space_below": 4},
        {"op": "append", "text": CMP_ANCHOR_SCORES, "font_family": "Roboto", "font_size": 9.5, "italic": True, "text_color": MUTED, "space_below": 4},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE,
            "font_family": "Roboto",
            "font_size": 9,
            "space_above": 4,
            "space_below": 6,
            "runs": [
                {"text": "ℹ️ Ghi chú minh bạch về điểm SEO* bản Demo: ", "bold": True, "text_color": BLUE},
                {
                    "text": "Link demo chủ đích gắn thẻ noindex để giữ riêng tư và không cạnh tranh/trùng lặp với website thật trên Google; khi triển khai bản chính thức sẽ mở index & Canonical chuẩn 100%.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
    ])

    # SECTION 2: Real Before vs After Website Screenshots
    ops.extend([
        {"op": "heading", "text": "🖼️ 2. Trực quan Trước & Sau Redesign", "level": "2", "font_family": "Roboto", "font_size": 14, "bold": True, "text_color": NAVY, "space_above": 12, "space_below": 4},
        {"op": "append", "text": CMP_ANCHOR_SCREENSHOTS, "font_family": "Roboto", "font_size": 9.5, "italic": True, "text_color": MUTED, "space_below": 4},
    ])

    # SECTION 3: Compact Audit Findings Table + 6 Visual UX Cards & 3-Step Roadmap
    find_rows: list[list[str]] = [["Mức độ", "Hạn chế trên website hiện tại", "Mã lỗi", "Bản Demo mới"]]
    find_bg: list[list[str]] = [[""]]
    find_tc: list[list[str]] = [[""]]
    find_bold: list[list[bool]] = [[False]]
    for f in o.get("findings") or []:
        sev_label, s_bg, s_tc = _SEV_VI.get(f.get("severity", "low"), ("⚪ THẤP", SOFT_GRAY, MUTED))
        is_fixed = f.get("id") in resolved
        find_rows.append([
            sev_label,
            str(f.get("issue") or ""),
            str(f.get("id") or ""),
            "✅ Đã khắc phục" if is_fixed else "🔧 Khi go-live",
        ])
        find_bg.append([s_bg, "", "", SOFT_GREEN if is_fixed else SOFT_AMBER])
        find_tc.append([s_tc, BODY, MUTED, GREEN_TXT if is_fixed else AMBER_TXT])
        find_bold.append([True, False, False, True])

    services_list = [str(s.get("title") or "").strip() for s in (content.get("services") or []) if s.get("title")]
    ops.extend([
        {"op": "heading", "text": f"🔍 3. Chẩn đoán Lỗi ({len(resolved)}/{o.get('findings_total', 0)} đã sửa) & Lộ trình Nâng cấp", "level": "2", "font_family": "Roboto", "font_size": 14, "bold": True, "text_color": NAVY, "space_above": 12, "space_below": 4},
        {
            "op": "insert-table",
            "table_data": find_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_col_widths": [88, 188, 96, 96],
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
            "font_size": 9,
            "space_above": 5,
            "space_below": 6,
            "runs": [
                {"text": "🏭 Nhóm sản phẩm / dịch vụ cấu trúc lại trên Demo: ", "bold": True, "text_color": NAVY},
                {"text": " • ".join(services_list), "bold": False, "text_color": BODY},
            ],
        })

    ops.append({"op": "append", "text": CMP_ANCHOR_ROADMAP, "font_family": "Roboto", "font_size": 9.5, "italic": True, "text_color": MUTED, "space_above": 4, "space_below": 4})

    # SECTION 4: Compact Business Fit + Transparency Callout + Footer
    fit_notes = [str(x).strip() for x in (content.get("industry_fit_notes") or []) if str(x).strip()]
    img_short = (
        "Bản demo dùng ảnh công khai trên website công ty; bản chính thức thay ảnh gốc độ phân giải cao."
        if has_source_images
        else "Bản demo tập trung kiểm chứng UX/UI & tốc độ; bản chính thức tích hợp ảnh nhà xưởng thật, trang con & CRM."
    )
    ops.extend([
        {"op": "heading", "text": "🛡️ 4. Phù hợp Doanh nghiệp & Cam kết Minh bạch", "level": "2", "font_family": "Roboto", "font_size": 14, "bold": True, "text_color": NAVY, "space_above": 12, "space_below": 4},
    ])
    for idx, note in enumerate(fit_notes[:3]):
        ops.append({
            "op": "rich-text",
            "indent_start": 14,
            "font_family": "Roboto",
            "font_size": 9.5,
            "space_above": 1,
            "space_below": 4 if idx == len(fit_notes[:3]) - 1 else 2,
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
            "font_size": 9.5,
            "space_above": 4,
            "space_below": 6,
            "runs": [
                {"text": "⚠️ CAM KẾT TRUNG THỰC: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": (
                        f"Tuyệt đối không bịa số năm, chứng chỉ hay đối tác ({placeholders} vị trí {PLACEHOLDER}). "
                        f"{img_short} Link demo miễn phí, riêng tư noindex, hết hạn sau 30 ngày và gỡ ngay nếu yêu cầu. "
                        f"Hạng mục xử lý khi go-live: {', '.join(remaining) or 'không'}."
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
            "font_size": 8.5,
            "italic": True,
            "text_color": MUTED,
            "space_above": 4,
        },
    ])
    return ops
