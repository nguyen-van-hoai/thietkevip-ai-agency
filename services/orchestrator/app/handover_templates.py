"""Professional Vietnamese agency templates for Project Handover & UX/UI Specification.

Provides BOTH:
1. Clean structured Markdown (`render_handover_markdown`, `render_ux_ui_spec_markdown`) for repo/exports.
2. Styled Google Docs `mutate batch` JSON (`build_handover_gdocs_batch`, `build_ux_ui_spec_gdocs_batch`)
   following Google Docs design best practices (Executive Navy/Blue palette, Roboto typography,
   line_spacing 115, colored status badges/tables, callouts, hyperlinks, and sign-off tables).

Honesty & security rules (MP §9, §31.8):
- Never fabricate metrics, testimonials, or unverified guarantees.
- Never place plaintext passwords/credentials in Google Docs.
- Clearly badge `[SIMULATION]` projects so test runs are never mistaken for commercial handovers.
"""
from __future__ import annotations

from typing import Any

# Visual theme tokens for Google Docs (Executive Navy + Clean Blue)
NAVY = "#0F2942"
BLUE = "#1A56DB"
BODY = "#202124"
MUTED = "#5F6368"
BORDER = "#DADCE0"
HDR_BG = "#0F2942"
HDR_TXT = "#FFFFFF"
SOFT_BLUE = "#E8F0FE"
SOFT_GREEN = "#D9EAD3"
SOFT_GREEN_BG = "#E6F4EA"
GREEN_TXT = "#137333"
SOFT_AMBER = "#FEF7E0"
AMBER_TXT = "#B06000"
SOFT_RED = "#FCE8E6"
RED_TXT = "#C5221F"
SOFT_GRAY = "#F8F9FA"

_PACKAGE_LABELS: dict[str, str] = {
    "RDS-1": "RDS-1 · Redesign Website Doanh nghiệp B2B Chuẩn",
    "RDS-2": "RDS-2 · Redesign Chuyên sâu & Đa ngôn ngữ",
    "AUD-1": "AUD-1 · Kiểm toán Kỹ thuật & UX/UI Cơ bản",
    "AUD-2": "AUD-2 · Kiểm toán Toàn diện & Chiến lược Chuyển đổi",
}

_MILESTONE_VI: dict[str, tuple[str, str]] = {
    "M1": ("Duyệt Hồ sơ Yêu cầu (Customer Brief)", "A10 – Quản lý dự án"),
    "M2": ("Duyệt Nghiên cứu UX & Kiến trúc thông tin (Sitemap)", "A05 – Chuyên gia UX"),
    "M3": ("Đóng băng Giao diện UI & Design System (Design Freeze)", "A06 – Thiết kế UI"),
    "M4": ("Hoàn thiện Bản dựng Staging & Tối ưu kỹ thuật", "A07 – Lập trình Web"),
    "M5": ("Nghiệm thu Kiểm thử Độc lập (QA Pass)", "A09 – Kiểm thử độc lập"),
    "M6": ("Founder Phê duyệt Phát hành Production (Gate 3)", "Founder"),
    "M7": ("Bàn giao Chính thức & Kích hoạt Bảo trì GĐ3", "A10 – Quản lý dự án"),
}

_QA_CHECK_VI: dict[str, str] = {
    "navigation_and_links_no_404": "Điều hướng & liên kết toàn trang (0 lỗi 404)",
    "contact_form_and_smtp_delivery": "Biểu mẫu liên hệ/báo giá & gửi thông báo SMTP",
    "responsive_375_768_1280": "Hiển thị đa thiết bị (Mobile 375px · Tablet 768px · Desktop 1280px)",
    "single_h1_meta_canonical_schema": "Chuẩn SEO kỹ thuật (1 thẻ H1, Meta, Canonical, Schema)",
    "mobile_cwv_lcp_cls_verified": "Core Web Vitals di động (LCP & CLS đạt chuẩn)",
    "https_and_backup_ready": "Bảo mật HTTPS/SSL & bản sao lưu trước phát hành",
}

_AUDIT_FINDING_VI: dict[str, str] = {
    "MOB-VIEWPORT": "Bổ sung thẻ viewport chuẩn di động, loại bỏ lỗi tràn khung mobile",
    "SEO-H1-MISSING": "Thiết lập đúng 1 thẻ H1 rõ định vị doanh nghiệp trên mỗi trang",
    "A11Y-IMG-ALT": "Chuẩn hóa thuộc tính Alt mô tả cho 100% hình ảnh sản phẩm/nhà xưởng",
    "SEO-CANONICAL": "Khai báo URL Canonical chuẩn hóa chống trùng lặp nội dung",
    "A11Y-LANG": "Khai báo ngôn ngữ tài liệu lang='vi' chuẩn truy cập",
    "SEO-SCHEMA": "Tích hợp dữ liệu có cấu trúc JSON-LD Organization",
    "CWV-CLS-POOR": "Khai báo cố định kích thước ảnh/banner để triệt tiêu nhảy bố cục (CLS ≤ 0.1)",
    "CWV-LCP-POOR": "Tối ưu ảnh Hero WebP ≤ 120KB & ưu tiên tải trên màn hình đầu",
}


def _clean_name(name: str) -> str:
    return (name or "").replace("[SIMULATION]", "").strip() or "Khách hàng"


def _fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    return str(iso).replace("T", " ")[:16] + " UTC" if "T" in str(iso) else str(iso)[:10]


def _fmt_vnd(amount: int | float | None) -> str:
    return f"{int(amount or 0):,}".replace(",", ".") + " ₫"


def _sitemap_rows(proj: Any) -> list[list[str]]:
    ux = getattr(proj, "ux_ui_package", None) or {}
    items = ux.get("sitemap") or [
        "Trang chủ (Hero định vị B2B + Năng lực + Sản phẩm chủ lực + Form báo giá nhanh)",
        "Giới thiệu năng lực & Nhà xưởng",
        "Danh mục Sản phẩm / Dịch vụ (bộ lọc theo ứng dụng)",
        "Chi tiết Sản phẩm / Dịch vụ (thông số kỹ thuật + CTA yêu cầu báo giá)",
        "Dự án đã triển khai / Case Study",
        "FAQ & Quy trình làm việc",
        "Liên hệ & Yêu cầu báo giá (Form + Hotline + Zalo)",
    ]
    cta_hints = [
        "Gửi yêu cầu báo giá / Gọi Hotline",
        "Tải hồ sơ năng lực / Liên hệ tư vấn",
        "Xem thông số kỹ thuật / Lọc sản phẩm",
        "Gửi bản vẽ & Nhận báo giá nhanh",
        "Đặt lịch tư vấn giải pháp tương tự",
        "Mở câu hỏi / Chuyển tới form báo giá",
        "Gửi biểu mẫu 3 trường / Chat Zalo",
    ]
    rows: list[list[str]] = [["STT", "Trang / Màn hình", "Mục tiêu trải nghiệm UX & Nội dung cốt lõi", "CTA chuyển đổi chính", "Trạng thái"]]
    for idx, raw in enumerate(items, 1):
        text = str(raw)
        if "(" in text and text.endswith(")"):
            title, desc = text.split("(", 1)
            title = title.strip()
            desc = desc[:-1].strip()
            if desc:
                desc = desc[0].upper() + desc[1:]
        else:
            title = text
            desc = "Cấu trúc theo chuẩn chuyển đổi B2B, ưu tiên quét thông tin nhanh trên di động"
        cta = cta_hints[idx - 1] if idx - 1 < len(cta_hints) else "Yêu cầu báo giá / Liên hệ"
        rows.append([f"{idx:02d}", title, desc, cta, "Đã bàn giao ✓"])
    return rows


def _design_token_rows(proj: Any) -> list[list[str]]:
    ux = getattr(proj, "ux_ui_package", None) or {}
    dt = ux.get("design_tokens") or {}
    colors = dt.get("colors") or {"primary": "#0F3D6E", "accent": "#D97706", "bg": "#FFFFFF", "surface": "#F8FAFC", "text": "#0F172A"}
    typo = dt.get("typography") or {
        "font_family": "Be Vietnam Pro / Inter (WOFF2, font-display: swap)",
        "h1_desktop": "40px",
        "h1_mobile": "28px",
        "body": "16px",
    }
    bps = ", ".join(dt.get("breakpoints") or ["375px", "768px", "1280px"])
    wcag = dt.get("wcag_contrast_target") or ">= 4.5:1 (WCAG 2.1 AA)"
    lcp = "; ".join(dt.get("lcp_guardrails") or ["Hero WebP ≤ 120KB", "fetchpriority=high", "Cố định width/height (CLS ≤ 0.1)"])
    color_str = (
        f"Chính {colors.get('primary', '#0F3D6E')} · Nhấn {colors.get('accent', '#D97706')} · "
        f"Nền {colors.get('bg', '#FFFFFF')} / {colors.get('surface', '#F8FAFC')} · Chữ {colors.get('text', '#0F172A')}"
    )
    typo_str = (
        f"{typo.get('font_family', 'Be Vietnam Pro / Inter')} · "
        f"H1 Desktop {typo.get('h1_desktop', '40px')} / Mobile {typo.get('h1_mobile', '28px')} · Body {typo.get('body', '16px')}"
    )
    return [
        ["Nhóm quy chuẩn UI", "Giá trị chuẩn áp dụng", "Tiêu chuẩn kiểm soát chất lượng"],
        ["Bảng màu thương hiệu", color_str, f"Tỷ lệ tương phản chữ/nền đạt {wcag}"],
        ["Hệ thống kiểu chữ", typo_str, "Tối ưu hiển thị tiếng Việt, không bị nhấp nháy font (FOIT)"],
        ["Lưới & Responsive", f"Breakpoints: {bps}", "Bắt buộc meta viewport, vùng chạm nút/link tối thiểu 44×44px"],
        ["Thư viện Component", "Header cố định · Hero 2 cột · Thẻ sản phẩm 4:3 · Dải đối tác · FAQ Accordion · Form 3 trường · Thanh gọi/Zalo mobile", "Đồng nhất bo góc, khoảng đệm, trạng thái hover/focus bàn phím"],
        ["Tối ưu hiệu năng UI", lcp, "Giữ bố cục ổn định khi tải ảnh, đạt chuẩn Core Web Vitals di động"],
    ]


# ---------------------------------------------------------------------------
# 1. PROJECT HANDOVER & UX/UI DOCUMENT (Markdown + Styled Google Docs Batch)
# ---------------------------------------------------------------------------
def render_handover_markdown(proj: Any, production_url: str, approval: Any | None = None) -> str:
    clean_cust = _clean_name(proj.customer_name)
    pkg_desc = _PACKAGE_LABELS.get(proj.package_code, proj.package_code)
    apr_id = getattr(approval, "approval_id", None) or proj.prod_deploy_approval_id or "—"
    apr_by = getattr(approval, "decided_by", None) or "founder"
    apr_at = _fmt_date(getattr(approval, "decided_at", None))
    latest_qa = proj.qa_reports[-1] if getattr(proj, "qa_reports", None) else None
    qa_id = latest_qa.id if latest_qa else "—"
    date_str = str(getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"

    sim_banner = (
        "> **LƯU Ý MINH BẠCH (DỰ ÁN MÔ PHỎNG):** Hồ sơ này thuộc lượt kiểm thử vận hành end-to-end (`is_simulation = true`) nhằm chuẩn hóa quy trình bàn giao của THIETKEVIP, không phải hợp đồng thương mại đã thu tiền.\n"
        if proj.is_simulation
        else "> **TRẠNG THÁI NGHIỆM THU:** Dự án đã vượt qua kiểm thử QA độc lập (A09), được Founder phê duyệt phát hành Production và chuyển sang giai đoạn Quản lý & Bảo trì định kỳ (GĐ3).\n"
    )

    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    findings_bullets = "\n".join(
        f"- **`{fid}`:** {_AUDIT_FINDING_VI.get(fid, 'Đã xử lý triệt để trong bản thiết kế & bản dựng Production.')}"
        for fid in findings
    ) or "- Đã rà soát và xử lý toàn bộ hạng mục UX/UI & SEO kỹ thuật theo Hồ sơ yêu cầu (Brief)."

    sitemap_rows = _sitemap_rows(proj)
    sitemap_md = "\n".join(
        [f"| {' | '.join(sitemap_rows[0])} |", "|---|---|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in sitemap_rows[1:]]
    )

    dt_rows = _design_token_rows(proj)
    dt_md = "\n".join(
        [f"| {' | '.join(dt_rows[0])} |", "|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in dt_rows[1:]]
    )

    ms_lines = ["| Mã | Mốc bàn giao | Đơn vị phụ trách | Thời điểm hoàn thành | Trạng thái |", "|---|---|---|---|---|"]
    for m in getattr(proj, "milestones", None) or []:
        vi_name, vi_owner = _MILESTONE_VI.get(m.code, (m.name, m.owner_agent))
        st = "Hoàn thành ✓" if m.status.value == "done" else "Đang thực hiện"
        ms_lines.append(f"| {m.code} | {vi_name} | {vi_owner} | {_fmt_date(m.completed_at)} | {st} |")
    ms_md = "\n".join(ms_lines)

    qa_lines = ["| Mã báo cáo | Phiên bản dựng | Số hạng mục đạt | Lỗi phát hiện / Khắc phục | Kết luận |", "|---|---|---|---|---|"]
    for qr in getattr(proj, "qa_reports", None) or []:
        def_str = (
            "; ".join(f"{d.id} ({d.severity}, {d.status}): {d.title}" for d in qr.defects)
            if qr.defects
            else "0 lỗi nghiêm trọng / cao"
        )
        verdict = "ĐẠT (Pass) ✓" if qr.release_recommendation == "pass" else "CHƯA ĐẠT (Fail – trả Dev sửa)"
        qa_lines.append(f"| {qr.id} | {qr.build_version} | {len(qr.checks_passed)} nhóm tiêu chí | {def_str} | {verdict} |")
    qa_md = "\n".join(qa_lines)

    manifest = getattr(proj, "wp_build_manifest", None) or {}
    theme = manifest.get("theme") or "Giao diện tùy biến chuẩn hiệu năng"
    plugins = ", ".join(manifest.get("plugins") or []) or "Cấu hình tối giản"
    redirects = manifest.get("redirect_301_count", 0)
    hardening = ", ".join(manifest.get("hardening") or []) or "HTTPS, vô hiệu hóa sửa file trực tiếp, cố định kích thước ảnh"

    return f"""# TÀI LIỆU BÀN GIAO DỰ ÁN WEBSITE & HỆ THỐNG UX/UI

**Khách hàng:** {clean_cust} · **Website:** {production_url}  
**Mã dự án:** `{proj.id}` · **Mã hợp đồng:** `{proj.contract_id}` · **Gói dịch vụ:** {pkg_desc} ({_fmt_vnd(proj.price_vnd)}) · **Ngày bàn giao:** {date_str}

{sim_banner}
## 1. Tổng quan Dự án & Hồ sơ Liên kết

Tài liệu này xác nhận việc hoàn tất triển khai, kiểm thử độc lập và bàn giao chính thức toàn bộ sản phẩm **Thiết kế Trải nghiệm Người dùng (UX), Hệ thống Giao diện (UI) và Cấu hình Kỹ thuật Website** giữa **THIETKEVIP AI AGENCY** và **{clean_cust}**. Toàn bộ tài liệu nguồn, biên bản duyệt mốc và tệp thiết kế đều được lưu trữ tập trung trên không gian làm việc Google Drive của dự án để khách hàng tra cứu và kế thừa lâu dài.

| Hạng mục hồ sơ | Thông tin & Liên kết chính thức |
|---|---|
| Website chính thức (Production) | {production_url} |
| Môi trường kiểm thử (Staging) | {proj.staging_url or '—'} |
| Thư mục Google Drive dự án (5 cấp) | {proj.drive_folder_url or '—'} |
| Hồ sơ yêu cầu (Project Brief – M1) | {proj.brief_doc_url or '—'} |
| Tài liệu Đặc tả UX/UI (M2–M3) | {proj.ux_ui_doc_url or '—'} |
| Phê duyệt phát hành (Gate 3) | `{apr_id}` — duyệt bởi `{apr_by}` lúc `{apr_at}` (Báo cáo QA: `{qa_id}`) |

## 2. Bàn giao Kiến trúc Trải nghiệm (UX) & Hệ thống Giao diện (UI Design System)

Thiết kế mới tập trung giải quyết trực tiếp các rào cản chuyển đổi B2B đã ghi nhận trong báo cáo kiểm toán ban đầu (`{proj.audit_id or 'Theo Brief'}`), bảo đảm khách mua hàng công nghiệp nắm rõ năng lực cốt lõi trong 5 giây đầu và có thể gửi yêu cầu báo giá một chạm trên cả máy tính lẫn điện thoại:

{findings_bullets}

### 2.1. Kiến trúc Thông tin (Sitemap) & Danh mục Màn hình Bàn giao

{sitemap_md}

**Luồng chuyển đổi B2B chuẩn hóa:** Khách hàng tìm kiếm từ Google/giới thiệu → Trang chủ định vị năng lực & sản phẩm chủ lực → Xem thông số kỹ thuật & dự án thực tế → Gửi biểu mẫu báo giá ngắn (3 trường) hoặc gọi Hotline / nhắn Zalo → Ghi nhận trực tiếp về hệ thống CRM để phản hồi nhanh.

### 2.2. Hệ thống Thiết kế (Design Tokens & Quy chuẩn UI)

{dt_md}

## 3. Tiến độ 7 Mốc Bàn giao & Kết quả Kiểm thử Độc lập (QA – A09)

THIETKEVIP áp dụng quy trình kiểm soát chất lượng hai lớp độc lập: kỹ sư phát triển (`A07`) không được tự duyệt bản dựng; bộ phận QA độc lập (`A09`) kiểm tra toàn diện 6 nhóm tiêu chí trên Staging trước khi mở Cổng phê duyệt phát hành Production cho Founder.

{ms_md}

### Lịch sử Kiểm thử Độc lập (A09)

{qa_md}

## 4. Cấu hình Kỹ thuật, Bảo mật & SEO Bàn giao

| Hạng mục kỹ thuật | Thông số đã cấu hình | Giá trị vận hành |
|---|---|---|
| Giao diện / Theme | `{theme}` (Build `{manifest.get('build_version', 'v1.0')}`) | Tách child-theme an toàn khi cập nhật |
| Bộ Plugin cốt lõi | `{plugins}` | Tối giản plugin, tránh xung đột & giảm tải server |
| Chuyển hướng 301 SEO | `{redirects}` quy tắc chuyển hướng | Bảo toàn thứ hạng từ khóa & tránh lỗi 404 từ URL cũ |
| Bảo mật & Core Web Vitals | `{hardening}` | Chống sửa mã trái phép, ép HTTPS, triệt tiêu nhảy bố cục CLS |

## 5. Danh mục Tài sản, Quyền Sở hữu & Bàn giao Tài khoản

> **QUY TẮC BẢO MẬT BẮT BUỘC:** Tài liệu này không chứa mật khẩu dạng văn bản thuần. Mọi thông tin đăng nhập quản trị được bàn giao qua kênh bảo mật 1 lần; Quý khách vui lòng đổi mật khẩu và bật xác thực 2 lớp (2FA) trong vòng 24 giờ kể từ khi tiếp nhận.

| Tài sản & Quyền quản trị | Phạm vi bàn giao cho Khách hàng | Trạng thái |
|---|---|---|
| Mã nguồn Website & Giao diện | Toàn quyền sở hữu bản dựng Production & Child Theme | Đã bàn giao ✓ |
| Tài sản Thiết kế UX/UI | Hệ thống Design Tokens, nguyên mẫu HTML/UI, font chữ, bộ icon & ảnh đã tối ưu | Đã lưu Drive `03_UX_UI_Design` ✓ |
| Bản sao lưu gốc (Pre-launch Backup) | Bản sao lưu toàn bộ mã nguồn + CSDL ngay tại thời điểm phát hành | Đã lưu `05_QA_and_Handover` ✓ |
| Tài khoản Quản trị Website (Admin) | Quyền Administrator cao nhất (bàn giao mật khẩu qua kênh riêng) | Chờ khách xác nhận đổi mật khẩu |
| Tên miền, Hosting, SSL & Công cụ đo | Quyền quản trị gốc trên Hosting/DNS, Google Search Console & Analytics | Thuộc quyền sở hữu khách hàng |

## 6. Hướng dẫn Quản trị Nội dung Nhanh cho Khách hàng

- **Cập nhật hình ảnh sản phẩm & bài viết:** Sử dụng ảnh định dạng WebP hoặc JPG đã nén (`≤ 200KB`), giữ tỷ lệ khung `4:3` đồng nhất cho ảnh sản phẩm và luôn nhập mô tả `Alt` bằng tiếng Việt để duy trì tốc độ tải di động và chuẩn SEO.
- **Theo dõi yêu cầu báo giá:** Kiểm tra hộp thư tiếp nhận biểu mẫu và danh sách liên hệ định kỳ; phản hồi trong 2 giờ làm việc để tối ưu tỷ lệ chốt đơn B2B.
- **Nguyên tắc an toàn vận hành:** Không tự cài đặt plugin không rõ nguồn gốc và không bấm cập nhật lớn (Major Update) trực tiếp trên Production khi chưa có bản sao lưu. Khi cần chỉnh sửa hoặc nâng cấp tính năng, vui lòng gửi yêu cầu qua kênh hỗ trợ GĐ4 để đội ngũ kỹ thuật thực hiện trên Staging trước.

## 7. Chính sách Bảo hành, Vận hành GĐ3 & Vòng lặp Nâng cấp GĐ4

| Giai đoạn hậu mãi | Nội dung cam kết | Biểu phí / Phạm vi |
|---|---|---|
| Bảo hành kỹ thuật (90 ngày) | Khắc phục miễn phí mọi lỗi phát sinh thuộc phạm vi mã nguồn/giao diện đã nghiệm thu | **0 ₫** (3 tháng kể từ ngày bàn giao) |
| Quản lý & Bảo trì GĐ3 (`WF10`) | Giám sát định kỳ Uptime HTTP, thời hạn SSL, tốc độ tải, tình trạng biểu mẫu & sao lưu | Theo gói chăm sóc hàng tháng |
| Nâng cấp & Mở rộng GĐ4 (`WF12`) | Tiếp nhận yêu cầu → phân tích giải pháp → duyệt báo giá → triển khai Staging → QA độc lập → bàn giao | **0 ₫** (lỗi/sửa nội dung ≤ 1,5h trong gói) · **500.000 ₫/giờ** (tính năng mới) |

## 8. Xác nhận Nghiệm thu & Chữ ký Hai Bên

Hai bên thống nhất xác nhận toàn bộ hạng mục thiết kế UX/UI, chức năng website, tài liệu hướng dẫn và quyền quản trị nêu trong tài liệu này đã được bàn giao đầy đủ, đúng phạm vi hợp đồng `{proj.contract_id}`. Kể từ thời điểm ký xác nhận, dự án chính thức chuyển sang giai đoạn **Quản lý & Bảo trì định kỳ (GĐ3)**.

| ĐẠI DIỆN ĐƠN VỊ TRIỂN KHAI (THIETKEVIP) | ĐẠI DIỆN KHÁCH HÀNG ({clean_cust.upper()}) |
|---|---|
| Họ và tên: Nguyễn Văn Hoài – Founder | Họ và tên: .................................................... |
| Chức vụ: Giám đốc điều hành | Chức vụ: ........................................................ |
| Ngày ký: {date_str} | Ngày ký: ........ / ........ / 2026 |
| Ký tên & đóng dấu: | Ký tên & đóng dấu: |

---
*THIETKEVIP AI AGENCY · https://thietkevip.com · Hotline/Zalo: 0908 253 547 · Tài liệu bàn giao chuẩn lưu hành giữa hai bên.*
"""


def build_handover_gdocs_batch(proj: Any, production_url: str, approval: Any | None = None) -> list[dict[str, Any]]:
    """Build a polished `gdocs mutate batch` JSON payload for Project Handover & UX/UI Documentation."""
    clean_cust = _clean_name(proj.customer_name)
    pkg_desc = _PACKAGE_LABELS.get(proj.package_code, proj.package_code)
    apr_id = getattr(approval, "approval_id", None) or proj.prod_deploy_approval_id or "—"
    apr_by = getattr(approval, "decided_by", None) or "founder"
    apr_at = _fmt_date(getattr(approval, "decided_at", None))
    latest_qa = proj.qa_reports[-1] if getattr(proj, "qa_reports", None) else None
    qa_id = latest_qa.id if latest_qa else "—"
    date_str = str(getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10.5, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Header Block
        {
            "op": "heading",
            "text": "TÀI LIỆU BÀN GIAO DỰ ÁN WEBSITE & HỆ THỐNG UX/UI",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 22,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 4,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 12,
            "space_below": 6,
            "runs": [
                {"text": "Khách hàng: ", "bold": True, "text_color": MUTED},
                {"text": clean_cust, "bold": True, "text_color": BLUE},
                {"text": "   •   Website: ", "bold": False, "text_color": MUTED},
                {"text": production_url, "bold": True, "text_color": BLUE, "url": production_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 9.5,
            "space_below": 8,
            "runs": [
                {"text": "Mã dự án: ", "bold": True, "text_color": MUTED},
                {"text": proj.id, "bold": False, "font_family": "Roboto Mono", "text_color": BODY},
                {"text": "  •  Hợp đồng: ", "bold": False, "font_family": "Roboto", "text_color": MUTED},
                {"text": proj.contract_id, "bold": False, "font_family": "Roboto Mono", "text_color": BODY},
                {"text": "  •  Gói: ", "bold": False, "font_family": "Roboto", "text_color": MUTED},
                {"text": f"{proj.package_code} ({_fmt_vnd(proj.price_vnd)})", "bold": True, "font_family": "Roboto", "text_color": BODY},
                {"text": f"  •  Ngày bàn giao: {date_str}", "bold": False, "font_family": "Roboto", "text_color": MUTED},
            ],
        },
    ]

    if proj.is_simulation:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 8,
            "runs": [
                {"text": "LƯU Ý MINH BẠCH (DỰ ÁN MÔ PHỎNG): ", "bold": True, "text_color": AMBER_TXT},
                {
                    "text": "Hồ sơ này thuộc lượt kiểm thử quy trình vận hành end-to-end (Simulation) nhằm chuẩn hóa mẫu bàn giao của THIETKEVIP AI AGENCY, tách biệt hoàn toàn với hợp đồng thương mại đã thu tiền.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        })
    else:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 8,
            "runs": [
                {"text": "TRẠNG THÁI NGHIỆM THU: ", "bold": True, "text_color": GREEN_TXT},
                {
                    "text": f"Đã hoàn tất kiểm thử QA độc lập ({qa_id}), được Founder phê duyệt phát hành Production ({apr_id}) và chính thức chuyển sang giai đoạn Quản lý & Bảo trì (GĐ3).",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        })

    ops.append({"op": "horizontal-rule"})

    # SECTION 1: Overview & Linked Artifacts
    ops.extend([
        {"op": "heading", "text": "1. Tổng quan Dự án & Hồ sơ Liên kết", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 6},
        {
            "op": "append",
            "text": (
                f"Tài liệu này xác nhận việc hoàn tất triển khai, kiểm thử độc lập và bàn giao chính thức toàn bộ hệ thống "
                f"Thiết kế Trải nghiệm Người dùng (UX), Hệ thống Giao diện (UI Design System) và Cấu hình Kỹ thuật Website "
                f"thuộc gói {pkg_desc} cho {clean_cust}. Mục tiêu cốt lõi là chuẩn hóa nhận diện số B2B, nâng cao tốc độ tải di động, "
                f"tối ưu hành trình yêu cầu báo giá và đảm bảo khả năng tự quản trị, mở rộng bền vững sau bàn giao."
            ),
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 8,
        },
    ])

    meta_rows = [
        ["Hạng mục hồ sơ", "Thông tin & Đường dẫn truy cập chính thức"],
        ["Website chính thức (Production)", production_url],
        ["Môi trường kiểm thử (Staging)", proj.staging_url or "—"],
        ["Thư mục Google Drive Dự án (5 cấp)", proj.drive_folder_url or "—"],
        ["Hồ sơ Yêu cầu Dự án (Brief – M1)", proj.brief_doc_url or "—"],
        ["Tài liệu Đặc tả Thiết kế UX/UI (M2–M3)", proj.ux_ui_doc_url or "—"],
        ["Phê duyệt phát hành (Gate 3 & QA)", f"{apr_id} (duyệt bởi {apr_by} lúc {apr_at}) · Báo cáo QA đạt chuẩn: {qa_id}"],
    ]
    meta_urls = [
        ["", ""],
        ["", production_url if production_url.startswith("http") else ""],
        ["", proj.staging_url if (proj.staging_url or "").startswith("http") else ""],
        ["", proj.drive_folder_url if (proj.drive_folder_url or "").startswith("http") else ""],
        ["", proj.brief_doc_url if (proj.brief_doc_url or "").startswith("http") else ""],
        ["", proj.ux_ui_doc_url if (proj.ux_ui_doc_url or "").startswith("http") else ""],
        ["", ""],
    ]
    ops.append({
        "op": "insert-table",
        "table_data": meta_rows,
        "table_header_bg_color": HDR_BG,
        "table_header_text_color": HDR_TXT,
        "table_header_bold": True,
        "table_font_family": "Roboto",
        "table_font_size": 9.5,
        "table_cell_bold": [[False]] + [[True, False] for _ in range(len(meta_rows) - 1)],
        "table_cell_colors": [[""]] + [[SOFT_GRAY, ""] for _ in range(len(meta_rows) - 1)],
        "table_cell_urls": meta_urls,
        "table_border_color": BORDER,
        "table_border_width": 0.5,
    })

    # SECTION 2: UX/UI Architecture & Design System Handover
    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    ops.extend([
        {"op": "heading", "text": "2. Bàn giao Kiến trúc Trải nghiệm (UX) & Hệ thống Giao diện (UI Design System)", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                f"Toàn bộ bố cục và hệ thống thành phần giao diện được xây dựng dựa trên dữ liệu kiểm toán thực tế "
                f"(mã Audit: {proj.audit_id or 'theo Brief'}) nhằm xử lý tận gốc các điểm nghẽn trải nghiệm trên thiết bị di động "
                f"và tối ưu tỷ lệ chuyển đổi khách hàng doanh nghiệp (B2B). Các nhóm vấn đề đầu vào đã được giải quyết triệt để trong bản bàn giao:"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 5,
        },
    ])

    for idx, fid in enumerate(findings[:8]):
        ops.append({
            "op": "rich-text",
            "indent_start": 16,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 2,
            "space_below": 5 if idx == len(findings[:8]) - 1 else 2,
            "runs": [
                {"text": "▪  ", "bold": True, "text_color": BLUE},
                {"text": f"{fid}: ", "bold": True, "text_color": BLUE},
                {"text": _AUDIT_FINDING_VI.get(fid, "Đã xử lý triệt để trong bản thiết kế và kiểm chứng trên Staging."), "bold": False, "text_color": BODY},
            ],
        })

    # 2.1 Sitemap & Screen Inventory
    sitemap_rows = _sitemap_rows(proj)
    ops.extend([
        {"op": "heading", "text": "2.1. Kiến trúc Thông tin (Sitemap) & Danh mục Màn hình Bàn giao", "level": "3", "font_family": "Roboto", "font_size": 12.5, "bold": True, "text_color": BLUE, "space_above": 12, "space_below": 4},
        {
            "op": "append",
            "text": (
                "Cấu trúc 7 nhóm màn hình dưới đây được sắp xếp theo đúng hành trình ra quyết định của phòng mua hàng, kỹ sư và chủ doanh nghiệp B2B — "
                "đảm bảo mọi trang đều có một mục tiêu rõ ràng và điểm kích hoạt liên hệ (CTA) không bị phân tán."
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": sitemap_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_col_widths": [30, 88, 166, 108, 76],
            "table_cell_bold": [[False]] + [[True, True, False, False, True] for _ in range(len(sitemap_rows) - 1)],
            "table_cell_colors": [[""]] + [["", "", "", "", SOFT_GREEN] for _ in range(len(sitemap_rows) - 1)],
            "table_cell_text_colors": [[""]] + [[MUTED, NAVY, BODY, BODY, GREEN_TXT] for _ in range(len(sitemap_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 6,
            "space_below": 8,
            "runs": [
                {"text": "Luồng chuyển đổi B2B chuẩn hóa: ", "bold": True, "text_color": NAVY},
                {
                    "text": "Tìm kiếm Google / Giới thiệu → Trang chủ định vị năng lực trong 5 giây → Xem thông số sản phẩm & dự án thực tế → Gửi biểu mẫu báo giá 3 trường / Gọi Hotline / Chat Zalo → Đồng bộ về CRM để phản hồi trong 2 giờ làm việc.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
    ])

    # 2.2 Design Tokens
    dt_rows = _design_token_rows(proj)
    ops.extend([
        {"op": "heading", "text": "2.2. Hệ thống Thiết kế (Design Tokens & Quy chuẩn Responsive)", "level": "3", "font_family": "Roboto", "font_size": 12.5, "bold": True, "text_color": BLUE, "space_above": 10, "space_below": 4},
        {
            "op": "append",
            "text": (
                "Bảng quy chuẩn Design Tokens dưới đây là bộ chuẩn chung để đội ngũ khách hàng hoặc đơn vị phát triển mở rộng sau này "
                "giữ nguyên tính nhất quán thương hiệu, khả năng đọc (WCAG AA) và điểm Core Web Vitals khi thêm trang hoặc sản phẩm mới."
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": dt_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_cell_bold": [[False]] + [[True, False, False] for _ in range(len(dt_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, "", ""] for _ in range(len(dt_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 3: 7 Milestones & Independent QA (A09)
    ms_rows = [["Mã", "Mốc bàn giao", "Đơn vị phụ trách", "Thời điểm hoàn thành", "Trạng thái"]]
    ms_colors = [[""]]
    ms_txt_colors = [[""]]
    for m in getattr(proj, "milestones", None) or []:
        vi_name, vi_owner = _MILESTONE_VI.get(m.code, (m.name, m.owner_agent))
        done = m.status.value == "done"
        ms_rows.append([m.code, vi_name, vi_owner, _fmt_date(m.completed_at), "Hoàn thành ✓" if done else "Đang triển khai"])
        ms_colors.append(["", "", "", "", SOFT_GREEN if done else SOFT_AMBER])
        ms_txt_colors.append([NAVY, BODY, MUTED, MUTED, GREEN_TXT if done else AMBER_TXT])

    qa_rows = [["Mã QA", "Bản dựng", "Tiêu chí kiểm tra", "Lỗi phát hiện & Xử lý", "Kết luận"]]
    qa_colors = [[""]]
    qa_txt_colors = [[""]]
    for qr in getattr(proj, "qa_reports", None) or []:
        is_pass = qr.release_recommendation == "pass"
        def_str = (
            "; ".join(f"{d.id} [{d.severity}/{d.status}]: {d.title}" for d in qr.defects)
            if qr.defects
            else "0 lỗi nghiêm trọng / cao"
        )
        qa_rows.append([qr.id, qr.build_version, f"{len(qr.checks_passed)}/6 nhóm tiêu chí đạt", def_str, "ĐẠT (Pass) ✓" if is_pass else "CHƯA ĐẠT (Trả sửa)"])
        qa_colors.append(["", "", "", "", SOFT_GREEN if is_pass else SOFT_RED])
        qa_txt_colors.append([NAVY, BODY, BODY, BODY, GREEN_TXT if is_pass else RED_TXT])

    ops.extend([
        {"op": "heading", "text": "3. Tiến độ 7 Mốc Triển khai & Kết quả Kiểm thử Độc lập (QA – A09)", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                "Dự án áp dụng cơ chế kiểm soát chất lượng phân tách trách nhiệm: kỹ sư lập trình (A07) không tự phê duyệt bản dựng; "
                "bộ phận QA độc lập (A09) thực hiện kiểm thử hồi quy trên Staging qua 6 nhóm tiêu chí (điều hướng 0 lỗi 404, gửi form SMTP, "
                "responsive 375/768/1280px, SEO kỹ thuật, Core Web Vitals di động, HTTPS & sao lưu) trước khi trình Founder duyệt phát hành."
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 5,
        },
        {
            "op": "insert-table",
            "table_data": ms_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_col_widths": [32, 166, 94, 96, 80],
            "table_cell_bold": [[False]] + [[True, False, False, False, True] for _ in range(len(ms_rows) - 1)],
            "table_cell_colors": ms_colors,
            "table_cell_text_colors": ms_txt_colors,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    if len(qa_rows) > 1:
        ops.extend([
            {
                "op": "append",
                "text": "Chi tiết lịch sử kiểm thử độc lập (A09) ghi nhận toàn bộ lỗi phát hiện trên Staging và xác nhận khắc phục trước khi phát hành:",
                "font_family": "Roboto",
                "font_size": 9.5,
                "text_color": MUTED,
                "space_above": 6,
                "space_below": 4,
            },
            {
                "op": "insert-table",
                "table_data": qa_rows,
                "table_header_bg_color": "#1E3A5F",
                "table_header_text_color": HDR_TXT,
                "table_header_bold": True,
                "table_font_family": "Roboto",
                "table_font_size": 9,
                "table_col_widths": [78, 72, 76, 164, 78],
                "table_cell_bold": [[False]] + [[True, False, False, False, True] for _ in range(len(qa_rows) - 1)],
                "table_cell_colors": qa_colors,
                "table_cell_text_colors": qa_txt_colors,
                "table_border_color": BORDER,
                "table_border_width": 0.5,
            },
        ])

    # SECTION 4: Technical Configuration, Security & SEO
    manifest = getattr(proj, "wp_build_manifest", None) or {}
    tech_rows = [
        ["Hạng mục kỹ thuật", "Thông số bàn giao", "Mục đích & Giá trị vận hành"],
        ["Giao diện / Theme", f"{manifest.get('theme') or 'Child Theme chuẩn'} (Build {manifest.get('build_version') or 'v1.0'})", "Tách lớp tùy biến an toàn khi cập nhật lõi hệ thống"],
        ["Bộ Plugin cốt lõi", ", ".join(manifest.get("plugins") or []) or "Cấu hình tối giản", "Chỉ cài plugin thiết yếu để giảm rủi ro bảo mật và tăng tốc tải"],
        ["Chuyển hướng 301 SEO", f"{manifest.get('redirect_301_count', 0)} quy tắc chuyển hướng", "Bảo toàn thứ hạng từ khóa & tránh lỗi 404 từ cấu trúc URL cũ"],
        ["Bảo mật & Core Web Vitals", ", ".join(manifest.get("hardening") or []) or "HTTPS, khóa sửa file, cố định kích thước ảnh", "Khóa sửa mã trái phép, ép HTTPS, duy trì ổn định bố cục CLS ≤ 0.1"],
    ]
    ops.extend([
        {"op": "heading", "text": "4. Cấu hình Kỹ thuật, Bảo mật & SEO Bàn giao", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 6},
        {
            "op": "append",
            "text": (
                "Hệ thống được tối ưu theo tiêu chuẩn nhẹ, bảo mật và thân thiện với bộ máy tìm kiếm. "
                "Các thông số dưới đây giúp đội ngũ kỹ thuật dễ dàng đối chiếu cấu hình chuẩn tại thời điểm nghiệm thu:"
            ),
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": tech_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_cell_bold": [[False]] + [[True, False, False] for _ in range(len(tech_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, "", ""] for _ in range(len(tech_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 5: Assets, Ownership & Accounts Handover
    asset_rows = [
        ["Tài sản & Quyền quản trị", "Phạm vi bàn giao cho Khách hàng", "Trạng thái"],
        ["Mã nguồn Website & Child Theme", "Toàn quyền sở hữu mã nguồn Production & cấu hình giao diện", "Đã bàn giao ✓"],
        ["Tài sản Thiết kế UX/UI", "Design Tokens, nguyên mẫu giao diện, font chữ, icon & ảnh đã tối ưu", "Lưu Drive 03_UX_UI ✓"],
        ["Bản sao lưu gốc (Pre-launch Backup)", "Bản sao lưu toàn phần mã nguồn + CSDL ngay thời điểm phát hành", "Lưu Drive 05_QA ✓"],
        ["Tài khoản Quản trị Website (Admin)", "Quyền Administrator cao nhất (mật khẩu gửi qua kênh bảo mật riêng)", "Đổi MK trong 24h"],
        ["Tên miền, Hosting, SSL & Công cụ đo", "Quyền sở hữu gốc tại nhà cung cấp, Google Search Console & Analytics", "Thuộc khách hàng ✓"],
    ]
    ops.extend([
        {"op": "heading", "text": "5. Danh mục Tài sản, Quyền Sở hữu & Bàn giao Tài khoản", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 6},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_RED,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 8,
            "runs": [
                {"text": "QUY TẮC BẢO MẬT TÀI KHOẢN: ", "bold": True, "text_color": RED_TXT},
                {
                    "text": "Tài liệu này tuyệt đối KHÔNG chứa mật khẩu dạng văn bản thuần. Toàn bộ thông tin đăng nhập quản trị được chuyển riêng qua kênh bảo mật 1 lần; Quý khách vui lòng đổi mật khẩu và kích hoạt xác thực 2 lớp (2FA) trong vòng 24 giờ sau khi tiếp nhận.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {
            "op": "insert-table",
            "table_data": asset_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_cell_bold": [[False]] + [[True, False, True] for _ in range(len(asset_rows) - 1)],
            "table_cell_colors": [
                [""],
                ["", "", SOFT_GREEN],
                ["", "", SOFT_GREEN],
                ["", "", SOFT_GREEN],
                ["", "", SOFT_AMBER],
                ["", "", SOFT_GREEN],
            ],
            "table_cell_text_colors": [
                [""],
                [NAVY, BODY, GREEN_TXT],
                [NAVY, BODY, GREEN_TXT],
                [NAVY, BODY, GREEN_TXT],
                [NAVY, BODY, AMBER_TXT],
                [NAVY, BODY, GREEN_TXT],
            ],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 6: Quick CMS Operations Guide (Varied structure: narrative + indented rich-text points)
    ops.extend([
        {"op": "heading", "text": "6. Hướng dẫn Quản trị Nội dung Nhanh cho Khách hàng", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 5},
        {
            "op": "append",
            "text": (
                "Để website duy trì hiệu suất tải nhanh và chuẩn thẩm mỹ UX/UI trong suốt quá trình đội ngũ nội bộ tự đăng tải "
                "sản phẩm hoặc tin tức mới, Quý khách vui lòng áp dụng 4 nguyên tắc vận hành ngắn gọn dưới đây:"
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 5,
        },
        {
            "op": "rich-text",
            "indent_start": 16,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 2,
            "space_below": 3,
            "runs": [
                {"text": "1. Chuẩn hóa hình ảnh trước khi đăng: ", "bold": True, "text_color": NAVY},
                {"text": "Nén ảnh về định dạng WebP hoặc JPG dung lượng ≤ 200KB, giữ đúng tỷ lệ khung 4:3 cho ảnh sản phẩm và luôn nhập mô tả Alt bằng tiếng Việt có dấu để bảo vệ tốc độ tải di động và thứ hạng SEO.", "bold": False, "text_color": BODY},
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
                {"text": "2. Giữ nguyên cấu trúc tiêu đề (Heading): ", "bold": True, "text_color": NAVY},
                {"text": "Mỗi trang chỉ giữ duy nhất 1 tiêu đề H1 (tên trang/sản phẩm), các mục con dùng H2 và H3 tuần tự; tránh copy định dạng phông chữ lạ trực tiếp từ Word/Zalo (nên dùng Ctrl+Shift+V dán văn bản thuần).", "bold": False, "text_color": BODY},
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
                {"text": "3. Tiếp nhận yêu cầu báo giá từ biểu mẫu: ", "bold": True, "text_color": NAVY},
                {"text": "Kiểm tra hộp thư tiếp nhận (kể cả mục Quảng cáo/Spam lần đầu để đánh dấu tin cậy) và phản hồi khách hàng B2B trong vòng 2 giờ làm việc để tối đa hóa tỷ lệ chuyển đổi.", "bold": False, "text_color": BODY},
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
                {"text": "4. Nguyên tắc an toàn kỹ thuật: ", "bold": True, "text_color": RED_TXT},
                {"text": "Không tự cài đặt plugin ngoài danh sách bàn giao và không cập nhật phiên bản lõi lớn trực tiếp trên Production khi chưa sao lưu. Mọi nhu cầu chỉnh sửa hoặc nâng cấp vui lòng gửi qua kênh hỗ trợ GĐ4 để đội ngũ kỹ thuật kiểm thử trên Staging trước.", "bold": False, "text_color": BODY},
            ],
        },
    ])

    # SECTION 7: Warranty, Stage 3 Maintenance & Stage 4 Upgrade Loop
    care_rows = [
        ["Hạng mục hậu mãi", "Phạm vi thực hiện & Cam kết chất lượng", "Chi phí áp dụng"],
        ["Bảo hành kỹ thuật (90 ngày)", "Khắc phục toàn bộ lỗi hiển thị/chức năng thuộc phạm vi đã nghiệm thu theo hợp đồng", "Miễn phí (0 ₫)"],
        ["Quản lý & Bảo trì GĐ3 (WF10)", "Giám sát định kỳ Uptime HTTP, thời hạn chứng chỉ SSL, tốc độ tải, biểu mẫu & sao lưu dữ liệu", "Theo gói bảo trì tháng"],
        ["Nâng cấp & Mở rộng GĐ4 (WF12)", "Phân tích yêu cầu → Báo giá minh bạch → Duyệt Gate 4 → Dựng Staging → QA độc lập → Bàn giao", "0 ₫ (sửa nhỏ ≤1,5h trong gói) · 500.000 ₫/giờ (tính năng mới)"],
    ]
    ops.extend([
        {"op": "heading", "text": "7. Chính sách Bảo hành, Vận hành GĐ3 & Quy trình Nâng cấp GĐ4", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 6},
        {
            "op": "append",
            "text": (
                "Sau khi hoàn tất bàn giao, website không dừng lại ở một sản phẩm bàn giao một lần mà bước sang chu trình "
                "Quản lý, Bảo trì và Phát triển liên tục (GĐ3 ⇄ GĐ4) của THIETKEVIP nhằm đảm bảo ổn định lâu dài và sẵn sàng mở rộng theo tăng trưởng doanh nghiệp:"
            ),
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": care_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_cell_bold": [[False]] + [[True, False, True] for _ in range(len(care_rows) - 1)],
            "table_cell_colors": [[""], [SOFT_GRAY, "", SOFT_GREEN], [SOFT_GRAY, "", SOFT_BLUE], [SOFT_GRAY, "", SOFT_AMBER]],
            "table_cell_text_colors": [[""], [NAVY, BODY, GREEN_TXT], [NAVY, BODY, BLUE], [NAVY, BODY, AMBER_TXT]],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 8: Formal Acceptance Sign-Off
    sign_rows = [
        ["ĐẠI DIỆN ĐƠN VỊ TRIỂN KHAI — THIETKEVIP", f"ĐẠI DIỆN KHÁCH HÀNG — {clean_cust.upper()}"],
        ["Họ và tên: Nguyễn Văn Hoài · Chức vụ: Founder\nNgày xác nhận: " + date_str + "\n\n(Ký tên & đóng dấu)", "Họ và tên: ......................................................\nChức vụ: ..........................................................\nNgày xác nhận: ........ / ........ / 2026\n\n(Ký tên & đóng dấu)"],
    ]
    ops.extend([
        {"op": "heading", "text": "8. Biên bản Xác nhận Nghiệm thu & Bàn giao", "level": "2", "font_family": "Roboto", "font_size": 14.5, "bold": True, "text_color": NAVY, "space_above": 12, "space_below": 4},
        {
            "op": "append",
            "text": (
                f"Hai bên cùng kiểm tra và xác nhận toàn bộ hạng mục Thiết kế UX/UI, chức năng website trên môi trường Production ({production_url}), "
                f"bộ tài liệu hướng dẫn và quyền quản trị theo Hợp đồng {proj.contract_id} đã được hoàn thiện và bàn giao đầy đủ. "
                f"Tài liệu này có giá trị làm căn cứ nghiệm thu GĐ2 và kích hoạt chính thức thời hạn bảo hành 90 ngày cùng chế độ Quản lý & Bảo trì GĐ3."
            ),
            "font_family": "Roboto",
            "font_size": 10,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": sign_rows,
            "table_header_bg_color": "#F1F3F4",
            "table_header_text_color": NAVY,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_col_widths": [234, 234],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": "THIETKEVIP AI AGENCY  •  https://thietkevip.com  •  Hotline/Zalo: 0908 253 547  •  Tài liệu bàn giao chuẩn lưu hành giữa hai bên",
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8.5,
            "italic": True,
            "text_color": MUTED,
            "space_above": 4,
        },
    ])
    return ops


# ---------------------------------------------------------------------------
# 2. UX/UI SPECIFICATION & DESIGN FREEZE DOCUMENT (Markdown + Styled Batch)
# ---------------------------------------------------------------------------
def render_ux_ui_spec_markdown(proj: Any) -> str:
    clean_cust = _clean_name(proj.customer_name)
    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    sitemap_rows = _sitemap_rows(proj)
    sitemap_md = "\n".join(
        [f"| {' | '.join(sitemap_rows[0])} |", "|---|---|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in sitemap_rows[1:]]
    )
    dt_rows = _design_token_rows(proj)
    dt_md = "\n".join(
        [f"| {' | '.join(dt_rows[0])} |", "|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in dt_rows[1:]]
    )
    open_qs = "\n".join(f"- {q}" for q in (ux.get("open_questions") or []) + (ux.get("assumptions") or []))
    return f"""# TÀI LIỆU ĐẶC TẢ & BÀN GIAO THIẾT KẾ UX/UI – {clean_cust}

**Mã dự án:** `{proj.id}` · **Website:** `https://{proj.domain}` · **Phụ trách:** A05 Nghiên cứu UX + A06 Thiết kế UI · **Mốc áp dụng:** M2–M3 (Đóng băng Thiết kế)  
**Phát hiện Audit đầu vào được xử lý:** {', '.join(findings) or 'Theo Hồ sơ yêu cầu (Brief)'}

## 1. Mục tiêu Trải nghiệm & Chân dung Khách mua B2B

Thiết kế mới hướng tới 3 nhóm người dùng quyết định trong giao dịch B2B (Chủ doanh nghiệp, Phòng mua hàng, Kỹ sư kỹ thuật): hiểu rõ năng lực lõi trong 5 giây đầu, dễ tra cứu thông số sản phẩm trên điện thoại tại nhà xưởng và gửi yêu cầu báo giá nhanh trong 1 chạm.

## 2. Kiến trúc Thông tin (Sitemap) & Hành trình Chuyển đổi

{sitemap_md}

- **Luồng chuyển đổi mục tiêu:** Tìm kiếm Google/Giới thiệu → Trang chủ định vị → Xem năng lực & thông số sản phẩm → Gửi biểu mẫu báo giá 3 trường / Gọi Hotline / Zalo → Ghi nhận CRM.

## 3. Hệ thống Thiết kế (Design Tokens & Quy chuẩn Responsive / Core Web Vitals)

{dt_md}

## 4. Giả định, Câu hỏi mở & Xác nhận Đóng băng Thiết kế (M2–M3)

{open_qs}

- Sau khi Khách hàng và Founder xác nhận đóng băng giao diện (Design Freeze), toàn bộ quy chuẩn trên được chuyển giao trực tiếp cho kỹ sư triển khai (`A07`) làm chuẩn nghiệm thu Staging (M4) và QA độc lập (M5).
"""


def build_ux_ui_spec_gdocs_batch(proj: Any) -> list[dict[str, Any]]:
    """Build a polished `gdocs mutate batch` JSON payload for the companion UX/UI Specification Doc."""
    clean_cust = _clean_name(proj.customer_name)
    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    date_str = str(getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"
    sitemap_rows = _sitemap_rows(proj)
    dt_rows = _design_token_rows(proj)

    persona_rows = [
        ["Nhóm khách mua B2B", "Mục tiêu khi vào website", "Yêu cầu UX/UI bắt buộc đáp ứng"],
        ["Chủ doanh nghiệp / Giám đốc", "Đánh giá nhanh uy tín, quy mô nhà xưởng & năng lực thực tế", "Hero rõ định vị 5 giây đầu, ảnh nhà xưởng thật, dải đối tác minh bạch"],
        ["Kỹ sư / Trưởng bộ phận kỹ thuật", "Kiểm tra thông số sản phẩm, vật liệu & phương án lắp đặt", "Danh mục lọc rõ ràng, bảng thông số dễ đọc, nút gửi bản vẽ nhanh"],
        ["Phòng mua hàng / Thu mua", "So sánh nhà cung cấp & nhận báo giá nhanh để trình duyệt", "Form báo giá tối giản 3 trường, Hotline/Zalo cố định trên mobile"],
    ]

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10.5, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        {
            "op": "heading",
            "text": "TÀI LIỆU ĐẶC TẢ & BÀN GIAO THIẾT KẾ UX/UI",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 22,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 4,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 11.5,
            "space_below": 6,
            "runs": [
                {"text": "Khách hàng: ", "bold": True, "text_color": MUTED},
                {"text": clean_cust, "bold": True, "text_color": BLUE},
                {"text": f"   •   Domain: https://{proj.domain}   •   Mốc M2–M3 (Design Freeze)", "bold": False, "text_color": MUTED},
            ],
        },
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE if not proj.is_simulation else SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 8,
            "runs": [
                {"text": "Phạm vi tài liệu: ", "bold": True, "text_color": NAVY if not proj.is_simulation else AMBER_TXT},
                {
                    "text": (
                        f"Chuẩn hóa kiến trúc UX, Sitemap, Design Tokens và tiêu chí nghiệm thu giao diện cho dự án {proj.id} "
                        f"({'MÔ PHỎNG' if proj.is_simulation else 'Chính thức'}). "
                        f"Phát hiện Audit được giải quyết: {', '.join(findings) or 'Theo Brief'}."
                    ),
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {"op": "horizontal-rule"},
        {"op": "heading", "text": "1. Chân dung Khách mua B2B & Mục tiêu Trải nghiệm", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 14, "space_below": 6},
        {
            "op": "append",
            "text": (
                "Giao diện mới được thiết kế xoay quanh hành vi tìm kiếm và thẩm định nhà cung cấp thực tế của khách hàng B2B tại Việt Nam. "
                "Mỗi nhóm người ra quyết định có một ưu tiên thông tin khác nhau và đều được dẫn dắt tới hành động liên hệ rõ ràng:"
            ),
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": persona_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_cell_bold": [[False]] + [[True, False, False] for _ in range(len(persona_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, "", ""] for _ in range(len(persona_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "heading", "text": "2. Kiến trúc Thông tin (Sitemap) & Luồng Chuyển đổi", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 6},
        {
            "op": "append",
            "text": (
                "Kiến trúc 7 nhóm trang được tinh gọn nhằm giảm độ sâu nhấp chuột (tối đa 2 lần chạm tới trang sản phẩm hoặc biểu mẫu báo giá) "
                "và bố trí phân cấp thông tin mạch lạc cho cả người dùng lẫn công cụ tìm kiếm:"
            ),
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": sitemap_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_col_widths": [30, 88, 166, 108, 76],
            "table_cell_bold": [[False]] + [[True, True, False, False, True] for _ in range(len(sitemap_rows) - 1)],
            "table_cell_colors": [[""]] + [["", "", "", "", SOFT_GREEN] for _ in range(len(sitemap_rows) - 1)],
            "table_cell_text_colors": [[""]] + [[MUTED, NAVY, BODY, BODY, GREEN_TXT] for _ in range(len(sitemap_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "heading", "text": "3. Hệ thống Thiết kế (Design Tokens) & Chuẩn Core Web Vitals", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 6},
        {
            "op": "append",
            "text": (
                "Các quy chuẩn dưới đây là nền tảng bắt buộc cho giai đoạn lập trình Staging (A07) và là tiêu chí nghiệm thu của QA độc lập (A09) "
                "nhằm đảm bảo độ tương phản WCAG 2.1 AA và triệt tiêu lỗi nhảy bố cục (CLS) trên di động:"
            ),
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 6,
        },
        {
            "op": "insert-table",
            "table_data": dt_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9.5,
            "table_cell_bold": [[False]] + [[True, False, False] for _ in range(len(dt_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, "", ""] for _ in range(len(dt_rows) - 1)],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "heading", "text": "4. Giả định, Câu hỏi mở & Tiêu chí Đóng băng Thiết kế (Design Freeze)", "level": "2", "font_family": "Roboto", "font_size": 15, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 6},
        {
            "op": "append",
            "text": "Các điểm cần hai bên thống nhất dứt điểm trước khi chuyển sang lập trình giao diện trên Staging:",
            "font_family": "Roboto",
            "font_size": 10.5,
            "text_color": BODY,
            "space_below": 4,
        },
    ]

    all_notes = list(ux.get("open_questions") or []) + list(ux.get("assumptions") or [])
    for idx, q in enumerate(all_notes):
        ops.append({
            "op": "rich-text",
            "indent_start": 16,
            "font_family": "Roboto",
            "font_size": 10,
            "space_above": 2,
            "space_below": 6 if idx == len(all_notes) - 1 else 2,
            "runs": [
                {"text": f"{idx + 1}. ", "bold": True, "text_color": BLUE},
                {"text": str(q), "bold": False, "text_color": BODY},
            ],
        })

    ops.extend([
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 10,
            "space_below": 8,
            "runs": [
                {"text": "Xác nhận Đóng băng Thiết kế (M2–M3): ", "bold": True, "text_color": GREEN_TXT},
                {
                    "text": f"Trạng thái hiện tại: {'ĐÃ ĐÓNG BĂNG THIẾT KẾ ✓' if getattr(proj, 'design_frozen', False) else 'Chờ khách hàng & Founder duyệt'} · Cập nhật ngày {date_str}.",
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": "THIETKEVIP AI AGENCY  •  A05 UX Research & A06 UI Design  •  https://thietkevip.com",
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8.5,
            "italic": True,
            "text_color": MUTED,
            "space_above": 4,
        },
    ])
    return ops
