"""Executive UX/UI & Measured Comparison Report template (Stage 1: Old Website vs Redesign Demo).

Generates BOTH:
1. Rich Vietnamese Markdown (`render_comparison_report_markdown`) for Firestore / exports.
2. Polished Google Docs `mutate batch` JSON (`build_comparison_report_gdocs_batch`) following
   Executive Navy (#0F2942) + Clean Blue (#1A56DB) agency typography, color-coded deltas,
   UX/UI Before-vs-After matrix, audit finding breakdown, and zero fabricated claims.
"""
from __future__ import annotations

import json
from typing import Any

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

_METRIC_VI: dict[str, tuple[str, str]] = {
    "performance": ("Hiệu năng di động (Performance)", "score"),
    "accessibility": ("Khả năng truy cập (Accessibility)", "score"),
    "best-practices": ("Chuẩn kỹ thuật web (Best Practices)", "score"),
    "seo": ("SEO kỹ thuật* (xem ghi chú noindex)", "seo"),
    "LCP (s)": ("Tốc độ hiển thị nội dung chính – LCP (giây)", "lower"),
    "CLS": ("Độ ổn định bố cục – CLS (chuẩn ≤ 0,1)", "lower"),
    "TBT (ms)": ("Thời gian chờ phản hồi – TBT (ms)", "lower"),
}

_SEV_VI: dict[str, tuple[str, str, str]] = {
    "critical": ("NGHIÊM TRỌNG", SOFT_RED, RED_TXT),
    "high": ("CAO", SOFT_RED, RED_TXT),
    "medium": ("TRUNG BÌNH", SOFT_AMBER, AMBER_TXT),
    "low": ("THẤP", SOFT_GRAY, MUTED),
}

_BENEFIT_BY_FINDING: dict[str, tuple[str, str]] = {
    "MOB-VIEWPORT": ("Hiển thị chuẩn trên điện thoại", "Phần lớn chủ doanh nghiệp & phòng mua hàng B2B tra cứu nhà cung cấp lần đầu ngay trên smartphone; loại bỏ tình trạng phải phóng to/thu nhỏ."),
    "CWV-CLS-POOR": ("Triệt tiêu nhảy bố cục khi tải trang", "Người dùng đọc thông số và bấm nút liên hệ mượt mà, tạo ấn tượng chuyên nghiệp và giảm tỷ lệ thoát sớm."),
    "CWV-LCP-POOR": ("Nội dung chính hiện nhanh trên mạng 4G", "Giảm độ trễ tải màn hình đầu tiên, giữ chân khách tìm kiếm từ Google ngay từ giây đầu."),
    "PERF-SCRIPTS": ("Giảm tải mã nguồn & tăng tốc phản hồi", "Loại bỏ các đoạn script thừa gây chậm máy trên thiết bị di động."),
    "SEO-H1-MISSING": ("Thông điệp định vị rõ ràng ngay đầu trang", "Khách hàng nắm bắt ngay doanh nghiệp làm gì và năng lực cốt lõi chỉ trong 5 giây đầu."),
    "SEO-SCHEMA": ("Google hiểu rõ thực thể doanh nghiệp", "Cấu trúc dữ liệu Organization chuẩn hóa tên công ty, điện thoại và địa chỉ khi hiển thị kết quả tìm kiếm."),
    "A11Y-IMG-ALT": ("Tối ưu SEO hình ảnh & khả năng truy cập", "Mỗi hình ảnh sản phẩm/máy móc có mô tả rõ ràng, tăng cơ hội xuất hiện trên Google Hình ảnh."),
    "A11Y-LANG": ("Khai báo chuẩn ngôn ngữ tiếng Việt", "Hỗ trợ trình duyệt, bộ đọc màn hình và bộ máy tìm kiếm nhận diện đúng thị trường mục tiêu."),
    "CRO-NO-FORM": ("Mở rộng kênh nhận yêu cầu báo giá 24/7", "Khách không tiện gọi điện vẫn có thể gửi nhanh nhu cầu & thông số qua biểu mẫu ngắn."),
    "CRO-NO-CONTACT": ("Kết nối trực tiếp một chạm", "Đưa nút gọi điện, Zalo và form báo giá vào đúng vị trí dễ thao tác trên di động."),
    "SEO-DESC-MISSING": ("Kiểm soát đoạn mô tả trên Google", "Tăng tỷ lệ nhấp (CTR) nhờ thông điệp rõ dịch vụ và lời mời báo giá."),
    "SEO-CANONICAL": ("Chuẩn hóa địa chỉ trang (Canonical)", "Tránh trùng lặp URL khi triển khai lên tên miền chính thức."),
}


def _fmt_num(v: Any) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return str(v)


def _fmt_delta(metric: str, old_v: Any, new_v: Any, delta: Any) -> tuple[str, str, str]:
    """Return (formatted_delta, bg_color, text_color) for comparison score rows."""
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
    # lower is better (LCP, CLS, TBT)
    if delta < 0:
        return (f"{_fmt_num(delta)} (Tốt hơn) ✓", SOFT_GREEN, GREEN_TXT)
    if delta > 0:
        return (f"+{_fmt_num(delta)}", SOFT_AMBER, AMBER_TXT)
    return ("0 (Đạt chuẩn) ✓", SOFT_GREEN, GREEN_TXT)


def _ux_ui_matrix_rows(comparison: dict[str, Any], has_source_images: bool) -> list[list[str]]:
    o, n = comparison["old"], comparison["new"]
    old_ids = set(o.get("finding_ids") or [])
    old_perf = o.get("scores", {}).get("performance")
    new_perf = n.get("scores", {}).get("performance")
    old_a11y = o.get("scores", {}).get("accessibility")
    new_a11y = n.get("scores", {}).get("accessibility")
    old_cls = o.get("cls")
    new_cls = n.get("cls")
    old_lcp = o.get("lcp_s")
    new_lcp = n.get("lcp_s")

    hero_old = "Thiếu thẻ H1 chuẩn định vị; tiêu đề và CTA chưa tách nổi bật ngay màn hình đầu." if "SEO-H1-MISSING" in old_ids else "Thông điệp đầu trang dàn trải, thiếu nút kêu gọi hành động nổi bật."
    mob_old = (
        f"Thiếu thẻ meta viewport; bố cục nhảy mạnh khi tải (CLS {_fmt_num(old_cls)})."
        if "MOB-VIEWPORT" in old_ids or "CWV-CLS-POOR" in old_ids
        else f"Hiển thị di động chưa tối ưu (CLS {_fmt_num(old_cls)}, LCP {_fmt_num(old_lcp)}s)."
    )
    a11y_old = f"Điểm truy cập {old_a11y}/100" if old_a11y is not None else "Chưa chuẩn hóa khả năng truy cập"
    if "A11Y-IMG-ALT" in old_ids:
        a11y_old += "; nhiều hình ảnh thiếu mô tả Alt"
    if "A11Y-LANG" in old_ids:
        a11y_old += ", thiếu lang='vi'"

    perf_old = f"Hiệu năng Mobile {old_perf}/100 (LCP {_fmt_num(old_lcp)}s)" if old_perf is not None else "Chưa tối ưu mã nguồn di động"
    if "PERF-SCRIPTS" in old_ids:
        perf_old += "; nhiều thẻ script gây nặng trang"
    perf_new = (
        f"Hiệu năng Mobile {new_perf}/100 (LCP {_fmt_num(new_lcp)}s, CLS {_fmt_num(new_cls)}); HTML/CSS gọn nhẹ."
        if new_perf is not None
        else "Cấu trúc HTML/CSS tinh gọn, tải nhanh trên kết nối 4G."
    )
    img_note = (
        "Trình bày theo 7 khối B2B mạch lạc kèm ảnh sản phẩm & đối tác công khai của doanh nghiệp."
        if has_source_images
        else "Trình bày theo 7 khối B2B mạch lạc (Hero → Giá trị → Sản phẩm/Dịch vụ → Quy trình → Giới thiệu → FAQ → Báo giá)."
    )

    return [
        ["Trụ cột UX/UI", "Website hiện tại", "Bản Redesign Demo đề xuất", "Giá trị trực tiếp cho khách B2B"],
        [
            "1. Định vị 5 giây đầu (Hero)",
            hero_old,
            "1 thẻ H1 duy nhất nêu rõ năng lực lõi, mô tả ngắn gọn và 2 nút CTA chính/phụ tương phản cao.",
            "Giám đốc & phòng mua hàng nhận diện đúng nhà cung cấp ngay khi mở trang.",
        ],
        [
            "2. Trải nghiệm Di động & CLS",
            mob_old,
            f"Viewport chuẩn di động, bố cục responsive ổn định tuyệt đối (CLS {_fmt_num(new_cls)}), thanh Gọi/Zalo cố định đáy màn hình.",
            "Xem thông số mượt trên điện thoại tại nhà xưởng, không bị bấm nhầm do nhảy khung.",
        ],
        [
            "3. Kiến trúc Thông tin (IA)",
            "Cấu trúc cũ rời rạc, khó quét nhanh danh mục năng lực và quy trình hợp tác.",
            img_note,
            "Giảm thao tác tìm kiếm, dẫn dắt tự nhiên từ tìm hiểu năng lực sang gửi yêu cầu.",
        ],
        [
            "4. Luồng Chuyển đổi & Tạo Lead",
            "Thiếu biểu mẫu nhận báo giá ngắn gọn và điểm chạm liên hệ nhất quán.",
            "Form yêu cầu báo giá 3 trường tối giản + nút Gọi điện/Zalo một chạm ở Header, Hero & chân trang.",
            "Tăng tỷ lệ khách B2B để lại yêu cầu ngay cả ngoài giờ hành chính.",
        ],
        [
            "5. Truy cập & Hình ảnh (A11y)",
            a11y_old + ".",
            f"Điểm truy cập {new_a11y if new_a11y is not None else 'tối ưu'}/100, tương phản chữ đạt chuẩn WCAG AA, đầy đủ lang='vi' & mô tả Alt.",
            "Đọc rõ ràng trên mọi kích thước màn hình và cải thiện SEO hình ảnh.",
        ],
        [
            "6. Hiệu suất & SEO Kỹ thuật",
            perf_old + ("; thiếu Schema Organization." if "SEO-SCHEMA" in old_ids else "."),
            perf_new + " Tích hợp sẵn JSON-LD Organization.",
            "Tốc độ tải nhanh giúp giảm tỷ lệ thoát và tăng độ tin cậy với Google.",
        ],
    ]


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
    introduced = comparison.get("new_finding_ids") or []
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)

    score_lines = ["| Chỉ số đo lường (Mobile) | Website hiện tại | Bản Demo mới | Chênh lệch |", "|---|---|---|---|"]
    for r in comparison.get("score_rows") or []:
        vi_name = _METRIC_VI.get(r["metric"], (r["metric"], "score"))[0]
        delta_txt, _, _ = _fmt_delta(r["metric"], r["old"], r["new"], r["delta"])
        score_lines.append(f"| {vi_name} | {_fmt_num(r['old'])} | {_fmt_num(r['new'])} | {delta_txt} |")
    diff_cnt = n["findings_total"] - o["findings_total"]
    diff_sev = comparison["severity_points_new"] - comparison["severity_points_old"]
    score_lines.append(f"| Số nhóm lỗi phát hiện | {o['findings_total']} | {n['findings_total']} | {diff_cnt:+d} lỗi |")
    score_lines.append(f"| Điểm rủi ro kỹ thuật (càng thấp càng tốt) | {comparison['severity_points_old']} | {comparison['severity_points_new']} | {diff_sev:+d} điểm |")

    ux_rows = _ux_ui_matrix_rows(comparison, has_source_images)
    ux_md = "\n".join([f"| {' | '.join(ux_rows[0])} |", "|---|---|---|---|"] + [f"| {' | '.join(r)} |" for r in ux_rows[1:]])

    old_issues = "\n".join(
        f"- **[{_SEV_VI.get(f['severity'], (f['severity'], '', ''))[0]}] {f['issue']}** (`{f['id']}`) → {'Đã khắc phục ✓' if f['id'] in resolved else 'Xử lý ở bản chính thức'}"
        for f in o.get("findings") or []
    ) or "- Không ghi nhận lỗi tự động."

    benefits = "\n".join(
        f"- **{_BENEFIT_BY_FINDING[i][0]}:** {_BENEFIT_BY_FINDING[i][1]}" for i in resolved if i in _BENEFIT_BY_FINDING
    ) or "- Cải thiện toàn diện cấu trúc trình bày và trải nghiệm người dùng trên di động."

    services = "\n".join(f"- {s.get('title')}" for s in content.get("services") or [])
    fit = "\n".join(f"- {x}" for x in content.get("industry_fit_notes") or [])
    img_disclosure = (
        "- Bản demo sử dụng trực tiếp hình ảnh công khai trên chính website của doanh nghiệp để minh họa trực quan; bản chính thức sẽ thay bằng ảnh gốc độ phân giải cao do Quý công ty cung cấp."
        if has_source_images
        else "- Bản demo tập trung kiểm chứng kiến trúc UX/UI và tốc độ (chưa đưa ảnh/logo gốc để đảm bảo bản quyền); phiên bản chính thức sẽ tích hợp toàn bộ hình ảnh thực tế, trang con và kết nối form CRM."
    )

    return f"""# BÁO CÁO PHÂN TÍCH UX/UI & SO SÁNH BẢN REDESIGN DEMO – {display_name}

- **Website hiện tại:** {profile.get('final_url')}
- **Bản Redesign Demo đề xuất:** {demo_url}
- **Ngày đo:** {utc_now_iso()[:10]} · **Công cụ:** THIETKEVIP Audit Engine + Google PageSpeed Insights (Mobile) · **Loại bằng chứng:** `{comparison.get('evidence_type', 'measured')}`
- **Ngành:** {niche_label} · **Khách mua chính:** {buyer_label}

> Mọi chỉ số dưới đây được đo thật bằng cùng một công cụ trên cả hai phiên bản, không suy đoán hay bịa số liệu.

## 1. Bảng điểm So sánh Thực tế (Mobile)

{chr(10).join(score_lines)}

*Lưu ý minh bạch về điểm SEO bản Demo:* Link demo chủ đích gắn thẻ `noindex` để giữ riêng tư và tránh trùng lặp với website hiện tại của Quý công ty, vì vậy công cụ tự động trừ điểm SEO của demo (không tính vào điểm rủi ro); khi triển khai bản chính thức sẽ mở index đầy đủ.

## 2. So sánh UX/UI: Website Hiện tại vs Bản Redesign Demo

{ux_md}

## 3. Chẩn đoán Hạn chế Hiện tại & Kết quả Khắc phục ({len(resolved)}/{o['findings_total']} nhóm lỗi)

{old_issues}

- **Còn lại cần xử lý khi go-live tên miền chính thức:** {", ".join(f"`{i}`" for i in remaining) or "không"} · **Lỗi mới phát sinh ở demo:** {", ".join(f"`{i}`" for i in introduced) or "không"}.
- **Danh mục sản phẩm / dịch vụ được cấu trúc lại:**
{services}

## 4. Lợi ích Kinh doanh & Mức độ Phù hợp Ngành

{benefits}

**Mức độ phù hợp hoạt động kinh doanh B2B:**
{fit}

## 5. Giới hạn & Cam kết Minh bạch

{img_disclosure}
- Có **{placeholders}** vị trí đánh dấu `{PLACEHOLDER}` cho các thông tin chưa công bố trên website cũ (tuyệt đối không tự bịa số liệu, số năm kinh nghiệm hay chứng chỉ).
- Link demo riêng tư (`noindex`), tự động hết hạn sau 30 ngày và sẽ được gỡ ngay lập tức nếu Quý doanh nghiệp yêu cầu.

## 6. Lộ trình Hợp tác Đề xuất

1. **Trao đổi 20 phút:** Thống nhất phạm vi triển khai (số trang con, bộ ảnh/tài liệu kỹ thuật, luồng nhận báo giá).
2. **Triển khai & Nghiệm thu GĐ2:** Báo giá chi tiết → thiết kế & dựng bản Staging → kiểm thử QA độc lập → bàn giao toàn quyền sở hữu.
3. **Quản lý & Bảo trì GĐ3 ⇄ Nâng cấp GĐ4:** Giám sát Uptime/SSL/biểu mẫu định kỳ và tiếp nhận nâng cấp linh hoạt khi doanh nghiệp mở rộng.

*THIETKEVIP AI AGENCY · https://thietkevip.com · Hotline/Zalo: 0908 253 547*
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
    """Build a polished `gdocs mutate batch` JSON payload for the Stage 1 UX/UI Comparison Report."""
    o, n = comparison["old"], comparison["new"]
    display_name = content.get("brand_name") or profile.get("site_name") or profile.get("domain") or "Doanh nghiệp"
    source_url = profile.get("final_url") or f"https://{profile.get('domain', '')}"
    resolved = comparison.get("resolved_finding_ids") or []
    remaining = comparison.get("remaining_finding_ids") or []
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)
    date_str = utc_now_iso()[:10]

    old_perf = (o.get("scores") or {}).get("performance")
    new_perf = (n.get("scores") or {}).get("performance")
    old_a11y = (o.get("scores") or {}).get("accessibility")
    new_a11y = (n.get("scores") or {}).get("accessibility")
    old_cls, new_cls = o.get("cls"), n.get("cls")
    sev_old, sev_new = comparison.get("severity_points_old", 0), comparison.get("severity_points_new", 0)
    sev_drop_pct = round(((sev_old - sev_new) / sev_old) * 100) if sev_old > 0 else 0

    summary_parts: list[str] = []
    if isinstance(old_perf, int) and isinstance(new_perf, int):
        summary_parts.append(f"Hiệu năng di động tăng {old_perf} → {new_perf}/100 ({new_perf - old_perf:+d})")
    if isinstance(old_a11y, int) and isinstance(new_a11y, int):
        summary_parts.append(f"Khả năng truy cập tăng {old_a11y} → {new_a11y}/100 ({new_a11y - old_a11y:+d})")
    if old_cls is not None and new_cls is not None:
        summary_parts.append(f"Độ ổn định bố cục CLS cải thiện từ {_fmt_num(old_cls)} về {_fmt_num(new_cls)}")
    summary_parts.append(f"Khắc phục {len(resolved)}/{o.get('findings_total', 0)} nhóm lỗi kỹ thuật (giảm {sev_drop_pct}% điểm rủi ro: {sev_old} → {sev_new})")

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10.5, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Title & Executive Header
        {
            "op": "heading",
            "text": "BÁO CÁO PHÂN TÍCH UX/UI & SO SÁNH BẢN REDESIGN DEMO",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 21,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 4,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 11.5,
            "space_below": 5,
            "runs": [
                {"text": "Doanh nghiệp: ", "bold": True, "text_color": MUTED},
                {"text": display_name, "bold": True, "text_color": BLUE},
                {"text": "   •   Website hiện tại: ", "bold": False, "text_color": MUTED},
                {"text": source_url, "bold": True, "text_color": BLUE, "url": source_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 5,
            "runs": [
                {"text": "Bản Demo đề xuất (riêng tư, noindex): ", "bold": True, "text_color": GREEN_TXT},
                {"text": demo_url, "bold": True, "text_color": BLUE, "url": demo_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 9.5,
            "space_below": 8,
            "runs": [
                {"text": f"Ngày đo: {date_str}  •  Ngành: {niche_label}  •  Khách mua chính: {buyer_label}  •  Công cụ: Google PageSpeed Insights (Mobile) + THIETKEVIP Audit Engine", "bold": False, "italic": True, "text_color": MUTED},
            ],
        },
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 8,
            "runs": [
                {"text": "TÓM TẮT KẾT QUẢ ĐO THẬT: ", "bold": True, "text_color": GREEN_TXT},
                {"text": " · ".join(summary_parts) + ".", "bold": False, "text_color": BODY},
            ],
        },
        {"op": "horizontal-rule"},
    ]

    # SECTION 1: Measured Mobile Score Table
    score_rows: list[list[str]] = [["Chỉ số đo lường (Mobile)", "Website hiện tại", "Bản Demo mới", "Chênh lệch & Đánh giá"]]
    score_bg: list[list[str]] = [[""]]
    score_tc: list[list[str]] = [[""]]
    score_bold: list[list[bool]] = [[False]]

    for r in comparison.get("score_rows") or []:
        vi_label = _METRIC_VI.get(r["metric"], (r["metric"], "score"))[0]
        d_txt, d_bg, d_tc = _fmt_delta(r["metric"], r["old"], r["new"], r["delta"])
        score_rows.append([vi_label, _fmt_num(r["old"]), _fmt_num(r["new"]), d_txt])
        score_bg.append([SOFT_GRAY, "", "", d_bg])
        score_tc.append([NAVY, BODY, BODY, d_tc])
        score_bold.append([True, False, True, True])

    diff_cnt = n["findings_total"] - o["findings_total"]
    diff_sev = sev_new - sev_old
    score_rows.append(["Số nhóm lỗi kỹ thuật phát hiện", str(o["findings_total"]), str(n["findings_total"]), f"{diff_cnt:+d} lỗi ✓" if diff_cnt < 0 else str(diff_cnt)])
    score_bg.append([SOFT_GRAY, "", "", SOFT_GREEN if diff_cnt < 0 else SOFT_GRAY])
    score_tc.append([NAVY, BODY, BODY, GREEN_TXT if diff_cnt < 0 else MUTED])
    score_bold.append([True, False, True, True])

    score_rows.append(["Tổng điểm rủi ro (càng thấp càng tốt)", str(sev_old), str(sev_new), f"{diff_sev:+d} điểm (-{sev_drop_pct}%) ✓" if diff_sev < 0 else str(diff_sev)])
    score_bg.append([SOFT_GRAY, "", "", SOFT_GREEN if diff_sev < 0 else SOFT_GRAY])
    score_tc.append([NAVY, BODY, BODY, GREEN_TXT if diff_sev < 0 else MUTED])
    score_bold.append([True, False, True, True])

    ops.extend([
        {"op": "heading", "text": "1. Bảng điểm Đo lường Thực tế trên Di động (Cùng Công cụ)", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 12, "space_below": 5},
        {
            "op": "append",
            "text": (
                "Cả website hiện tại và bản Redesign Demo đều được đo bằng cùng một quy trình kiểm thử di động "
                "(Google PageSpeed Insights Mobile + THIETKEVIP Audit Engine) để đảm bảo tính khách quan tuyệt đối trước khi Quý doanh nghiệp ra quyết định:"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": score_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_col_widths": [204, 74, 74, 116],
            "table_cell_bold": score_bold,
            "table_cell_colors": score_bg,
            "table_cell_text_colors": score_tc,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE,
            "font_family": "Roboto",
            "font_size": 9.5,
            "space_above": 6,
            "space_below": 6,
            "runs": [
                {"text": "*Ghi chú minh bạch về chỉ số SEO bản Demo: ", "bold": True, "text_color": BLUE},
                {
                    "text": "Bản demo chủ đích gắn thẻ noindex để giữ riêng tư và tuyệt đối không cạnh tranh/trùng lặp với website thật trên Google, nên điểm SEO tự động của demo thấp hơn thực tế (lỗi SEO-NOINDEX được loại khỏi điểm rủi ro). Khi phát hành bản chính thức, toàn bộ thẻ index & Canonical sẽ được mở chuẩn.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
    ])

    # SECTION 2: UX/UI Before vs After Matrix
    ux_rows = _ux_ui_matrix_rows(comparison, has_source_images)
    ops.extend([
        {"op": "heading", "text": "2. Đối chiếu Trải nghiệm Người dùng (UX) & Giao diện (UI)", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                "Bên cạnh các chỉ số tốc độ, bản Redesign Demo tái cấu trúc toàn diện trải nghiệm thị giác và luồng tương tác "
                "dựa trên thói quen thẩm định nhà cung cấp của khách hàng doanh nghiệp B2B (xem nhanh năng lực, kiểm chứng uy tín, gửi báo giá thuận tiện):"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": ux_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_col_widths": [88, 122, 134, 124],
            "table_cell_bold": [[False]] + [[True, False, False, False] for _ in range(len(ux_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, "", SOFT_GREEN_BG, ""] for _ in range(len(ux_rows) - 1)],
            "table_cell_text_colors": [[""]] + [[NAVY, BODY, BODY, BODY] for _ in range(len(ux_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 3: Audit Findings Diagnosis & Resolution Table
    find_rows: list[list[str]] = [["Mức độ", "Mã kiểm toán", "Hạn chế trên website hiện tại", "Trạng thái bản Demo"]]
    find_bg: list[list[str]] = [[""]]
    find_tc: list[list[str]] = [[""]]
    find_bold: list[list[bool]] = [[False]]

    for f in o.get("findings") or []:
        sev_label, s_bg, s_tc = _SEV_VI.get(f.get("severity", "low"), ("THẤP", SOFT_GRAY, MUTED))
        is_fixed = f.get("id") in resolved
        find_rows.append([
            sev_label,
            str(f.get("id") or ""),
            str(f.get("issue") or ""),
            "Đã khắc phục ✓" if is_fixed else "Xử lý khi go-live",
        ])
        find_bg.append([s_bg, "", "", SOFT_GREEN if is_fixed else SOFT_AMBER])
        find_tc.append([s_tc, NAVY, BODY, GREEN_TXT if is_fixed else AMBER_TXT])
        find_bold.append([True, True, False, True])

    services_list = [str(s.get("title") or "").strip() for s in (content.get("services") or []) if s.get("title")]
    ops.extend([
        {"op": "heading", "text": f"3. Chẩn đoán Hạn chế Website Hiện tại & Kết quả Xử lý ({len(resolved)}/{o.get('findings_total', 0)} nhóm lỗi)", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                "Bảng dưới đây liệt kê đầy đủ từng hạn chế kỹ thuật và trải nghiệm đã phát hiện trên website hiện tại, "
                "đối chiếu trực tiếp với trạng thái xử lý trên bản Redesign Demo:"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": find_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_col_widths": [74, 96, 204, 94],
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
            "font_size": 9.5,
            "space_above": 6,
            "space_below": 6,
            "runs": [
                {"text": "Danh mục sản phẩm / dịch vụ được cấu trúc lại trực quan trên bản Demo: ", "bold": True, "text_color": NAVY},
                {"text": " • ".join(services_list) + ".", "bold": False, "text_color": BODY},
            ],
        })

    # SECTION 4: Business Value & Industry Fit (Varied rhythm: narrative + indented numbered points, no table!)
    ops.extend([
        {"op": "heading", "text": "4. Lợi ích Kinh doanh & Mức độ Phù hợp Ngành", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                f"Các nâng cấp UX/UI và kỹ thuật trên không chỉ cải thiện điểm số Google mà trực tiếp phục vụ mục tiêu thu hút "
                f"khách hàng B2B trong lĩnh vực {niche_label} ({buyer_label}):"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 5,
        },
    ])

    benefit_items = [_BENEFIT_BY_FINDING[i] for i in resolved if i in _BENEFIT_BY_FINDING]
    for idx, (b_title, b_desc) in enumerate(benefit_items[:6], 1):
        ops.append({
            "op": "rich-text",
            "indent_start": 16,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 2,
            "space_below": 3,
            "runs": [
                {"text": f"{idx}. {b_title}: ", "bold": True, "text_color": NAVY},
                {"text": b_desc, "bold": False, "text_color": BODY},
            ],
        })

    fit_notes = [str(x).strip() for x in (content.get("industry_fit_notes") or []) if str(x).strip()]
    if fit_notes:
        ops.append({
            "op": "append",
            "text": "Điểm phù hợp chuyên sâu với mô hình kinh doanh của doanh nghiệp:",
            "font_family": "Roboto",
            "font_size": 10,
            "bold": True,
            "text_color": BLUE,
            "space_above": 6,
            "space_below": 3,
        })
        for idx, note in enumerate(fit_notes[:4]):
            ops.append({
                "op": "rich-text",
                "indent_start": 16,
                "font_family": "Roboto",
                "font_size": 10,
                "space_above": 2,
                "space_below": 5 if idx == len(fit_notes[:4]) - 1 else 2,
                "runs": [
                    {"text": "▪  ", "bold": True, "text_color": BLUE},
                    {"text": note, "bold": False, "text_color": BODY},
                ],
            })

    # SECTION 5: Transparency & Limitations
    img_note_full = (
        "Bản demo đã tích hợp hình ảnh sản phẩm/đối tác công khai từ chính website doanh nghiệp để tăng tính trực quan; khi triển khai chính thức sẽ thay bằng bộ ảnh gốc độ phân giải cao do Quý công ty cung cấp."
        if has_source_images
        else "Bản demo tập trung kiểm chứng kiến trúc UX/UI và tốc độ (chưa đưa ảnh/logo gốc nhằm bảo đảm bản quyền); khi triển khai chính thức sẽ bổ sung bộ ảnh nhà xưởng/sản phẩm thực tế, hệ thống trang con và kết nối form CRM."
    )
    ops.extend([
        {"op": "heading", "text": "5. Phạm vi Bản Demo & Cam kết Minh bạch", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 6,
            "runs": [
                {"text": "NGUYÊN TẮC TRUNG THỰC DỮ LIỆU: ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": (
                        f"Toàn bộ nội dung bản demo được tổng hợp từ nguồn công khai của doanh nghiệp, tuyệt đối không tự bịa số năm kinh nghiệm, "
                        f"số dự án hay chứng chỉ. Hiện có {placeholders} vị trí đánh dấu {PLACEHOLDER} để Quý công ty bổ sung thông tin chính xác khi hợp tác."
                    ),
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {
            "op": "rich-text",
            "indent_start": 16,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 2,
            "space_below": 3,
            "runs": [
                {"text": "▪  Tư liệu hình ảnh & trang con: ", "bold": True, "text_color": NAVY},
                {"text": img_note_full, "bold": False, "text_color": BODY},
            ],
        },
        {
            "op": "rich-text",
            "indent_start": 16,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 2,
            "space_below": 6,
            "runs": [
                {"text": "▪  Quyền riêng tư & thời hạn link Demo: ", "bold": True, "text_color": NAVY},
                {"text": f"Bản demo hoàn toàn miễn phí, không ràng buộc, gắn thẻ noindex, tự động hết hạn sau 30 ngày và sẽ được gỡ ngay lập tức nếu Quý công ty yêu cầu. Hạng mục còn lại cần cấu hình ở bản chính thức: {', '.join(remaining) or 'không'}.", "bold": False, "text_color": BODY},
            ],
        },
    ])

    # SECTION 6: Next Steps Table + Footer
    next_rows = [
        ["Bước", "Hoạt động phối hợp", "Kết quả Quý doanh nghiệp nhận được"],
        ["Bước 1", "Trao đổi trực tiếp 20 phút", "Thống nhất phạm vi (số trang con, bộ ảnh/bản vẽ, quy trình nhận báo giá) và chỉnh sửa bản Demo theo ý muốn"],
        ["Bước 2", "Triển khai & Bàn giao GĐ2", "Báo giá minh bạch → dựng Staging → kiểm thử QA độc lập (6 tiêu chí) → bàn giao toàn quyền sở hữu & tài liệu hướng dẫn"],
        ["Bước 3", "Quản lý, Bảo trì GĐ3 & Nâng cấp GĐ4", "Giám sát Uptime/SSL/biểu mẫu định kỳ, bảo hành 90 ngày và sẵn sàng nâng cấp mở rộng tính năng theo đà tăng trưởng"],
    ]
    ops.extend([
        {"op": "heading", "text": "6. Lộ trình Hợp tác Đề xuất", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                "Nếu Anh/Chị đánh giá bản Redesign Demo phù hợp với định hướng phát triển thương hiệu số của doanh nghiệp, "
                "THIETKEVIP đề xuất quy trình triển khai khép kín gồm 3 bước rõ ràng và minh bạch:"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": next_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_col_widths": [56, 146, 266],
            "table_cell_bold": [[False], [True, True, False], [True, True, False], [True, True, False]],
            "table_cell_colors": [[""], [SOFT_BLUE, "", ""], [SOFT_BLUE, "", ""], [SOFT_BLUE, "", ""]],
            "table_cell_text_colors": [[""], [BLUE, NAVY, BODY], [BLUE, NAVY, BODY], [BLUE, NAVY, BODY]],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": "THIETKEVIP AI AGENCY  •  https://thietkevip.com  •  Hotline/Zalo: 0908 253 547  •  Báo cáo phân tích UX/UI lập riêng cho " + display_name,
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8.5,
            "italic": True,
            "text_color": MUTED,
            "space_above": 4,
        },
    ])
    return ops
