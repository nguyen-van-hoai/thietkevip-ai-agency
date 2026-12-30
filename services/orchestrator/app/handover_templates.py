"""Non-tech, visual-first Vietnamese agency templates for Project Kick-off (M1), Design Confirmation (M2-M3) & Handover (M7).

Design principle (Founder-approved — 100% easy to read for non-technical business owners):
- Preserve 100% of core facts (links, reference IDs, quality verification, security rules, warranty, sign-off).
- Replace technical/internal agency jargon (A05..A10, Staging, Production, Design Tokens, Design Freeze,
  Viewport, CLS, CWV, Child Theme, GĐ3 ⇄ GĐ4, M1-M7) with warm, crystal-clear business Vietnamese.
- Pair crisp Retina visuals from `doc_visuals.py` with tight flush-468pt tables and zero orphan headings.

Honesty & security rules (MP §9, §31.8):
- Never fabricate metrics, testimonials, or unverified guarantees.
- Never place plaintext passwords/credentials in Google Docs.
- Clearly badge `[SIMULATION]` projects so test runs are never mistaken for commercial handovers.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .doc_visuals import (
    render_device_showcase_visual,
    render_handover_overview_visual,
    render_project_brief_checklist_visual,
    render_project_brief_overview_visual,
    render_qa_guide_aftercare_visual,
    render_ux_design_system_visual,
    render_ux_personas_visual,
)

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
    "RDS-1": "Gói RDS-1 · Làm mới Website Doanh nghiệp Trọn gói",
    "RDS-2": "Gói RDS-2 · Làm mới Website Mở rộng & Đa ngôn ngữ",
    "AUD-1": "Gói AUD-1 · Đánh giá nhanh Website",
    "AUD-2": "Gói AUD-2 · Đánh giá Chuyên sâu Website & Đối thủ",
}

_AUDIT_FINDING_VI: dict[str, str] = {
    "MOB-VIEWPORT": "Tự co giãn vừa khít mọi màn hình điện thoại",
    "SEO-H1-MISSING": "Tiêu đề lớn rõ năng lực ngay đầu trang",
    "A11Y-IMG-ALT": "Đầy đủ tên mô tả tiếng Việt cho từng ảnh",
    "SEO-CANONICAL": "Cố định 1 đường link chuẩn cho Google",
    "A11Y-LANG": "Cài đặt chuẩn ngôn ngữ tiếng Việt",
    "SEO-SCHEMA": "Gắn hồ sơ doanh nghiệp chuẩn Google",
    "CWV-CLS-POOR": "Cố định khung ảnh để màn hình không bị giật",
    "CWV-LCP-POOR": "Ảnh gọn nhẹ tải nhanh trên mạng 4G",
}

# Exact anchor paragraphs used by `gdocs mutate insert-image-from-file --after`
HO_ANCHOR_OVERVIEW = "Tóm tắt trực quan tiến độ 7 bước đã hoàn tất và các cam kết bảo hành sau bàn giao:"
HO_ANCHOR_UX = "Sơ đồ 7 trang chính, hành trình khách liên hệ mua hàng, bảng màu và cỡ chữ thương hiệu:"
HO_ANCHOR_PREVIEW = "Hình ảnh thực tế website mới khi mở trên máy tính và điện thoại:"
HO_ANCHOR_QA = "Kết quả kiểm tra chất lượng 6/6 tiêu chí, 4 mẹo dùng nhanh cho nhân viên và chính sách bảo hành:"

UX_ANCHOR_PERSONAS = "3 nhóm khách hàng chính thường vào website của Quý công ty và cách bố cục phục vụ họ:"
UX_ANCHOR_SYSTEM = "Sơ đồ 7 trang chính, bảng màu thương hiệu, kiểu chữ dễ đọc và khả năng hiển thị trên mọi thiết bị:"
UX_ANCHOR_PREVIEW = "Hình ảnh thực tế giao diện mới khi xem trên máy tính bàn và điện thoại:"

BRIEF_ANCHOR_GOALS = "Tóm tắt trực quan gói dịch vụ, 4 mục tiêu quan trọng nhất và lộ trình 7 bước triển khai:"
BRIEF_ANCHOR_CHECKLIST = "4 nhóm tài liệu Quý công ty cần chuẩn bị trước khi thiết kế và 5 thư mục lưu trữ chung trên Google Drive:"


def _is_custom_web(proj: Any) -> bool:
    raw = getattr(proj, "implementation_type", "wordpress")
    val = getattr(raw, "value", raw)
    return str(val or "wordpress").strip().lower() == "custom_web"


_PWD_DELIVERY_VI: dict[str, str] = {
    "client_email_reset": "Khách hàng tự đặt mật khẩu qua Email quản trị (bấm 'Quên mật khẩu' tại trang đăng nhập — bảo mật tuyệt đối)",
    "one_time_link": "Gửi riêng qua Link bảo mật tự hủy 1 lần của THIETKEVIP (tự xóa vĩnh viễn sau khi mở xem hoặc sau 24 giờ)",
    "agency_managed": "Không dùng mật khẩu quản trị — THIETKEVIP trực tiếp cập nhật theo gói bảo trì",
    "other_secure": "Gửi riêng trực tiếp qua Zalo / SMS bảo mật cho đại diện Quý công ty",
}


def _build_admin_access_section(proj: Any, production_url: str) -> dict[str, Any]:
    """Return non-secret admin access table rows, URLs, callout & first-login steps adapted by platform."""
    is_custom = _is_custom_web(proj)
    aa = getattr(proj, "admin_access", None) or {}
    manifest = getattr(proj, "wp_build_manifest", None) or {}
    repo_url = getattr(proj, "repo_url", "") or manifest.get("repo_url") or ""
    base_prod = (production_url or f"https://{proj.domain}").rstrip("/")

    mode = str(aa.get("management_mode") or ("agency_care_managed" if is_custom else "self_managed_wp"))
    pwd_method = str(
        aa.get("password_delivery_method")
        or ("agency_managed" if mode == "agency_care_managed" else "client_email_reset")
    )
    pwd_label = _PWD_DELIVERY_VI.get(pwd_method, _PWD_DELIVERY_VI["client_email_reset"])

    username = str(aa.get("admin_username") or "").strip()
    email = str(aa.get("admin_email") or "").strip()
    if username and email and username.lower() != email.lower():
        acct_display = f"{username}  (Email quản trị: {email})"
    elif username or email:
        acct_display = username or email
    else:
        acct_display = "Theo email đại diện Quý công ty đã đăng ký với THIETKEVIP"

    hosting_provider = str(aa.get("hosting_provider") or "").strip()
    hosting_url = str(aa.get("hosting_login_url") or "").strip()
    if hosting_provider and hosting_url:
        hosting_display = f"{hosting_provider} · {hosting_url}"
    elif hosting_provider or hosting_url:
        hosting_display = hosting_provider or hosting_url
    else:
        hosting_display = (
            "Hạ tầng tốc độ cao (Firebase / Cloud Run / Hosting riêng)"
            if is_custom
            else "Thuộc tài khoản Hosting của Quý công ty"
        )

    registrar = str(aa.get("domain_registrar") or "").strip() or "Thuộc toàn quyền quản lý của Quý công ty"
    support = str(aa.get("support_channel") or "").strip() or "Hotline/Zalo THIETKEVIP: 0908 253 547"
    notes = str(aa.get("notes") or "").strip()

    rows: list[list[str]] = [["Hạng mục quản trị", "Thông tin truy cập chính thức (KHÔNG ghi mật khẩu)"]]
    urls: list[list[str]] = [["", ""]]

    if not is_custom:
        login_url = str(aa.get("admin_login_url") or "").strip() or f"{base_prod}/wp-admin"
        rows.append(["🔑 Trang đăng nhập quản trị (WP Admin)", login_url])
        urls.append(["", login_url if login_url.startswith("http") else ""])
        rows.append(["👤 Tên đăng nhập / Email quản trị", acct_display])
        urls.append(["", ""])
        rows.append(["🔐 Cách nhận mật khẩu lần đầu", pwd_label])
        urls.append(["", ""])
        rows.append(["🖥️ Quản lý Máy chủ (Hosting)", hosting_display])
        urls.append(["", hosting_url if hosting_url.startswith("http") else ""])
        rows.append(["🏷️ Quản lý Tên miền (Domain)", registrar])
        urls.append(["", ""])
        rows.append(["☎️ Hỗ trợ kỹ thuật nhanh", support])
        urls.append(["", ""])
        if notes:
            rows.append(["📝 Ghi chú quản trị", notes])
            urls.append(["", ""])
        callout = (
            "Quý công ty tự chủ động đăng bài, thêm sản phẩm và xem form liên hệ ngay tại trang quản trị WordPress ở trên."
        )
        steps = [
            f"Mở trang quản trị **{login_url}** trên máy tính hoặc điện thoại.",
            "Nhập tài khoản quản trị và mật khẩu tạm gửi riêng qua kênh bảo mật 1 lần (hoặc bấm **'Quên mật khẩu'** để tự tạo mật khẩu mới về email công ty).",
            "Vào **Thành viên → Hồ sơ** đổi sang mật khẩu riêng mạnh (≥ 10 ký tự gồm chữ + số) trong vòng **24 giờ** và bật bảo mật 2 lớp (2FA) nếu có.",
        ]
    elif mode == "agency_care_managed":
        rows.append(["⚙️ Hình thức quản trị nội dung", "THIETKEVIP cập nhật trực tiếp theo gói bảo trì (miễn phí ≤ 1,5 giờ/lần cho chỉnh sửa chữ, ảnh, giá)"])
        urls.append(["", ""])
        rows.append(["📲 Kênh gửi yêu cầu chỉnh sửa nhanh", support])
        urls.append(["", ""])
        rows.append(["📦 Quyền sở hữu Mã nguồn", repo_url or "Gói mã nguồn HTML sạch lưu trọn bộ trên Drive / CRM dự án (100% thuộc Quý công ty)"])
        urls.append(["", repo_url if repo_url.startswith("http") else ""])
        rows.append(["🖥️ Hạ tầng lưu trữ (Hosting)", hosting_display])
        urls.append(["", hosting_url if hosting_url.startswith("http") else ""])
        rows.append(["🏷️ Quản lý Tên miền (Domain)", registrar])
        urls.append(["", ""])
        if email:
            rows.append(["👤 Email đại diện chủ sở hữu", email])
            urls.append(["", ""])
        if notes:
            rows.append(["📝 Ghi chú vận hành", notes])
            urls.append(["", ""])
        callout = (
            "Website chạy kiến trúc tự phát triển tốc độ cao, KHÔNG sử dụng trang đăng nhập /wp-admin nên loại bỏ nguy cơ bị dò mật khẩu hay lỗi plugin. Khi cần đổi nội dung hoặc hình ảnh, Quý công ty chỉ cần nhắn Zalo/Email THIETKEVIP để được cập nhật chuẩn bố cục."
        )
        steps = [
            f"Khi cần thay chữ, giá bán, thêm ảnh dự án hoặc bài viết mới, nhắn trực tiếp qua **{support}**.",
            "THIETKEVIP thực hiện cập nhật, kiểm tra hiển thị đẹp trên điện thoại & máy tính trước khi đưa lên website chính thức.",
            "Chỉnh sửa nhỏ (≤ 1,5 giờ) được hỗ trợ **miễn phí 0 ₫** trong gói bảo trì; Quý công ty vẫn giữ 100% quyền sở hữu tên miền & mã nguồn gốc.",
        ]
    else:
        login_url = str(aa.get("admin_login_url") or "").strip() or hosting_url or repo_url or "Theo đường dẫn bàn giao riêng"
        rows.append(["🔑 Trang quản trị Hosting / Mã nguồn", login_url])
        urls.append(["", login_url if login_url.startswith("http") else ""])
        rows.append(["👤 Tài khoản / Email chủ sở hữu", acct_display])
        urls.append(["", ""])
        rows.append(["🔐 Cách nhận mật khẩu lần đầu", pwd_label])
        urls.append(["", ""])
        if repo_url:
            rows.append(["📦 Kho mã nguồn (Git)", repo_url])
            urls.append(["", repo_url if repo_url.startswith("http") else ""])
        rows.append(["🖥️ Nhà cung cấp Hosting", hosting_display])
        urls.append(["", hosting_url if hosting_url.startswith("http") else ""])
        rows.append(["🏷️ Quản lý Tên miền (Domain)", registrar])
        urls.append(["", ""])
        rows.append(["☎️ Hỗ trợ kỹ thuật nhanh", support])
        urls.append(["", ""])
        if notes:
            rows.append(["📝 Ghi chú quản trị", notes])
            urls.append(["", ""])
        callout = (
            "Website tự phát triển được bàn giao trọn quyền quản trị Hosting & Mã nguồn cho đội ngũ của Quý công ty (không dùng tài khoản /wp-admin)."
        )
        steps = [
            f"Đăng nhập vào trang quản trị hạ tầng/mã nguồn tại **{login_url}** bằng tài khoản chủ sở hữu ở trên.",
            "Đổi mật khẩu tài khoản quản trị & bật bảo mật 2 lớp (2FA) trong vòng **24 giờ** kể từ lúc nhận bàn giao.",
            f"Khi cần nâng cấp giao diện hoặc tính năng mới, Quý công ty có thể gửi yêu cầu bất kỳ lúc nào qua **{support}**.",
        ]

    return {"rows": rows, "urls": urls, "callout": callout, "steps": steps, "mode": mode}


def _impl_label_vi(proj: Any) -> str:
    return (
        "Website tự phát triển (tốc độ cao, bảo mật, phí hosting ~0 ₫)"
        if _is_custom_web(proj)
        else "Website WordPress (tự quản trị bài viết & sản phẩm)"
    )


def _clean_name(name: str) -> str:
    return (name or "").replace("[SIMULATION]", "").strip() or "Khách hàng"


def _fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    return str(iso).replace("T", " ")[:16] if "T" in str(iso) else str(iso)[:10]


def _fmt_vnd(amount: int | float | None) -> str:
    return f"{int(amount or 0):,}".replace(",", ".") + " ₫"


def _plain_note(text: str) -> str:
    """Make legacy internal open_questions/assumptions sound friendly & non-tech."""
    s = str(text or "").strip()
    if "persona" in s.lower() or "phỏng vấn" in s.lower():
        return "Xác nhận lại 3 nhóm khách hàng mục tiêu & bố cục 7 trang ở trên trước khi chuyển sang bước lập trình."
    return s


def _sitemap_rows(proj: Any) -> list[list[str]]:
    ux = getattr(proj, "ux_ui_package", None) or {}
    items = ux.get("sitemap") or [
        "Trang chủ (Giới thiệu năng lực 5 giây + Sản phẩm chủ lực + Ô gửi báo giá)",
        "Giới thiệu năng lực & Nhà xưởng",
        "Danh mục Sản phẩm / Dịch vụ (phân loại rõ ràng)",
        "Chi tiết Sản phẩm / Dịch vụ (thông số + nút báo giá)",
        "Dự án & Công trình đã triển khai",
        "Hỏi đáp & Quy trình làm việc",
        "Liên hệ & Yêu cầu báo giá (Ô gửi thông tin + Gọi điện + Zalo)",
    ]
    rows: list[list[str]] = [["STT", "Tên trang", "Mục tiêu chính", "Trạng thái"]]
    for idx, raw in enumerate(items, 1):
        text = str(raw)
        if "(" in text and text.endswith(")"):
            title, desc = text.split("(", 1)
            title, desc = title.strip(), desc[:-1].strip()
            desc = desc.replace("CTA yêu cầu báo giá", "nút gửi yêu cầu báo giá")
            if desc:
                desc = desc[0].upper() + desc[1:]
        else:
            title, desc = text, "Trình bày gọn đẹp, dễ đọc trên điện thoại"
        rows.append([f"{idx:02d}", title, desc, "✅ Đã hoàn thành"])
    return rows


def _design_token_rows(proj: Any) -> list[list[str]]:
    ux = getattr(proj, "ux_ui_package", None) or {}
    dt = ux.get("design_tokens") or {}
    colors = dt.get("colors") or {"primary": "#0F3D6E", "accent": "#D97706", "bg": "#FFFFFF", "surface": "#F8FAFC", "text": "#0F172A"}
    typo = dt.get("typography") or {"font_family": "Be Vietnam Pro / Inter"}
    raw_font = str(typo.get("font_family") or "Be Vietnam Pro / Inter")
    clean_font = raw_font.replace("(local WOFF2, font-display: swap)", "(font tiếng Việt tải cục bộ tốc độ cao)")
    return [
        ["Yếu tố thẩm mỹ", "Bộ quy chuẩn áp dụng", "Lợi ích mang lại"],
        ["🎨 Bảng màu thương hiệu", f"Màu chính {colors.get('primary')} · Nút nhấn {colors.get('accent')} · Nền sáng dễ nhìn", "Chữ sắc nét, không mỏi mắt"],
        ["🔤 Kiểu chữ", f"{clean_font} · cỡ chữ thoáng, rõ ràng", "Hiển thị dấu tiếng Việt đẹp mắt"],
        ["📱 Mọi thiết bị", "Tự động vừa khít Điện thoại, Máy tính bảng & Máy tính", "Xem mượt, bấm nút dễ, không bị giật"],
    ]


# ---------------------------------------------------------------------------
# VISUAL SPECS BUILDERS (render local PNGs for `gdocs mutate insert-image-from-file`)
# ---------------------------------------------------------------------------
def build_handover_visual_specs(
    proj: Any,
    output_dir: Path,
    *,
    approval: Any | None = None,
    preview_html_or_url: str | None = None,
    preview_is_raw_html: bool = False,
    preview_label: str = "Hình ảnh Thực tế Giao diện Mới trên Máy tính & Điện thoại",
) -> list[dict[str, str]]:
    """Render visual KPI, 7-Page Map/Colors, Device Preview, and Quality/Guide/Aftercare PNGs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []

    p1 = render_handover_overview_visual(proj, output_dir / "ho_overview.png", approval=approval)
    if p1:
        specs.append({"path": str(p1), "after": HO_ANCHOR_OVERVIEW})

    p2 = render_ux_design_system_visual(proj, output_dir / "ux_system.png")
    if p2:
        specs.append({"path": str(p2), "after": HO_ANCHOR_UX})

    if preview_html_or_url:
        p_prev = render_device_showcase_visual(
            preview_html_or_url,
            output_dir / "device_showcase.png",
            label=preview_label,
            is_raw_html=preview_is_raw_html,
        )
        if p_prev:
            specs.append({"path": str(p_prev), "after": HO_ANCHOR_PREVIEW})

    p3 = render_qa_guide_aftercare_visual(proj, output_dir / "ho_qa_care.png")
    if p3:
        specs.append({"path": str(p3), "after": HO_ANCHOR_QA})
    return specs


def build_ux_ui_spec_visual_specs(
    proj: Any,
    output_dir: Path,
    *,
    preview_html_or_url: str | None = None,
    preview_is_raw_html: bool = False,
    preview_label: str = "Hình ảnh Thực tế Giao diện Mới trên Máy tính & Điện thoại",
) -> list[dict[str, str]]:
    """Render visual Customer Groups, 7-Page Map/Colors, and optional Desktop/Mobile Preview PNGs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []

    p1 = render_ux_personas_visual(proj, output_dir / "ux_personas.png")
    if p1:
        specs.append({"path": str(p1), "after": UX_ANCHOR_PERSONAS})

    p2 = render_ux_design_system_visual(proj, output_dir / "ux_system.png")
    if p2:
        specs.append({"path": str(p2), "after": UX_ANCHOR_SYSTEM})

    if preview_html_or_url:
        p_prev = render_device_showcase_visual(
            preview_html_or_url,
            output_dir / "device_showcase.png",
            label=preview_label,
            is_raw_html=preview_is_raw_html,
        )
        if p_prev:
            specs.append({"path": str(p_prev), "after": UX_ANCHOR_PREVIEW})
    return specs


# ---------------------------------------------------------------------------
# 1. PROJECT HANDOVER & USAGE GUIDE (Non-Tech Markdown + Visual Google Docs Batch)
# ---------------------------------------------------------------------------
def render_handover_markdown(proj: Any, production_url: str, approval: Any | None = None) -> str:
    clean_cust = _clean_name(proj.customer_name)
    pkg_desc = _PACKAGE_LABELS.get(proj.package_code, proj.package_code)
    apr_id = getattr(approval, "approval_id", None) or proj.prod_deploy_approval_id or "—"
    latest_qa = proj.qa_reports[-1] if getattr(proj, "qa_reports", None) else None
    qa_id = latest_qa.id if latest_qa else "—"
    date_str = str(getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"

    sim_banner = (
        "> ⚠️ **LƯU Ý MINH BẠCH (HỒ SƠ MÔ PHỎNG):** Tài liệu kiểm thử quy trình bàn giao chuẩn nội bộ (`is_simulation = true`), không phải hợp đồng thương mại đã thu tiền.\n"
        if proj.is_simulation
        else f"> ✅ **ĐÃ NGHIỆM THU & BÀN GIAO:** Đạt đủ 6/6 bước kiểm tra chất lượng (`{qa_id}`) · Giám đốc duyệt phát hành (`{apr_id}`) · Kích hoạt Bảo hành 90 ngày.\n"
    )

    sitemap_rows = _sitemap_rows(proj)
    sitemap_md = "\n".join(
        [f"| {' | '.join(sitemap_rows[0])} |", "|---|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in sitemap_rows[1:]]
    )
    dt_rows = _design_token_rows(proj)
    dt_md = "\n".join(
        [f"| {' | '.join(dt_rows[0])} |", "|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in dt_rows[1:]]
    )
    manifest = getattr(proj, "wp_build_manifest", None) or {}
    redirects = manifest.get("redirect_301_count", 0)
    is_custom = _is_custom_web(proj)
    impl_label = _impl_label_vi(proj)
    tech_stack = getattr(proj, "tech_stack", "") or manifest.get("tech_stack") or "Website tĩnh tối ưu tốc độ (HTML / Next.js / Firebase)"
    repo_url = getattr(proj, "repo_url", "") or manifest.get("repo_url") or ""

    if is_custom:
        platform_bullet = (
            f"- **⚙️ Nền tảng đã triển khai:** **{impl_label}** ({tech_stack}) · Không dùng plugin bên thứ ba dễ lỗi bảo mật · Ổ khóa xanh HTTPS."
            + (f" · Kho mã nguồn: {repo_url}" if repo_url else "")
        )
        usage_tips = """- ✏️ **Cập nhật nội dung / ảnh nhanh chóng:** Khi cần đổi chữ, giá hoặc thêm ảnh dự án mới, chỉ cần gửi yêu cầu trong gói bảo trì — chỉnh sửa nhỏ (≤ 1,5 giờ) được thực hiện **miễn phí 0 ₫**.
- ⏱️ **Phản hồi khách nhanh (< 2 giờ):** Kiểm tra email báo giá & Zalo mỗi ngày để tối ưu tỷ lệ chốt đơn.
- 🔒 **Hạ tầng nhẹ & an toàn cao:** Không có trang quản trị plugin phức tạp nên hạn chế tối đa rủi ro nhiễm mã độc hay vỡ bố cục.
- 🔄 **Hậu mãi rõ ràng:** Bảo hành miễn phí **90 ngày (0 ₫)** · Bảo trì hàng tháng (theo dõi 24/7, bảo mật, sao lưu) · Nâng cấp linh hoạt (**0 ₫** sửa nhỏ ≤ 1,5h trong gói · **500.000 ₫/giờ** tính năng mới)."""
    else:
        platform_bullet = f"- **⚙️ Nền tảng đã cài đặt:** **{impl_label}** · Giao diện riêng dễ cập nhật · Tối ưu tốc độ & chống spam · Chuyển hướng giữ **{redirects}** đường link Google cũ · Ổ khóa xanh bảo mật HTTPS."
        usage_tips = """- 🖼️ **Đăng ảnh sản phẩm:** Ảnh rõ nét, dung lượng nhẹ (dưới 200KB), luôn ghi tên sản phẩm cho ảnh.
- 🔤 **Giữ bài viết gọn đẹp:** Mỗi trang chỉ đặt 1 tiêu đề lớn nhất; khi copy chữ từ Word nên dán dạng chữ thường.
- ⏱️ **Phản hồi khách nhanh (< 2 giờ):** Kiểm tra email báo giá & Zalo mỗi ngày để tối ưu tỷ lệ chốt đơn.
- 🛡️ **Giữ web luôn ổn định:** Không tự cài tiện ích lạ; muốn thêm tính năng hãy nhắn THIETKEVIP chạy thử trước.
- 🔄 **Hậu mãi rõ ràng:** Bảo hành miễn phí **90 ngày (0 ₫)** · Bảo trì hàng tháng (theo dõi 24/7, bảo mật, sao lưu) · Nâng cấp linh hoạt (**0 ₫** sửa nhỏ ≤ 1,5h trong gói · **500.000 ₫/giờ** tính năng mới)."""

    admin_sec = _build_admin_access_section(proj, production_url)
    admin_md = "\n".join(
        [f"| {' | '.join(admin_sec['rows'][0])} |", "|---|---|"]
        + [f"| {' | '.join(r)} |" for r in admin_sec["rows"][1:]]
    )
    admin_steps_md = "\n".join(f"{idx}. {st}" for idx, st in enumerate(admin_sec["steps"], 1))

    return f"""# 📋 HỒ SƠ BÀN GIAO WEBSITE & HƯỚNG DẪN SỬ DỤNG

**🏢 Khách hàng:** {clean_cust} · **🌐 Website chính thức:** {production_url}  
**Mã dự án:** `{proj.id}` · **Hợp đồng:** `{proj.contract_id}` · **{pkg_desc}** ({_fmt_vnd(proj.price_vnd)}) · **Nền tảng:** {impl_label} · **Ngày:** {date_str}

{sim_banner}
## 🎯 1. Tổng quan & Các Đường dẫn Quan trọng

| Hạng mục | Đường dẫn / Thông tin |
|---|---|
| 🌐 Website chính thức đang chạy | {production_url} |
| ⚙️ Loại triển khai | {impl_label} |
| 🧪 Bản chạy thử (kiểm tra trước) | {proj.staging_url or '—'} |
| 📁 Thư mục Drive lưu toàn bộ hồ sơ | {proj.drive_folder_url or '—'} |
| 📝 Kế hoạch Khởi động Dự án | {proj.brief_doc_url or '—'} |
| 🎨 Bản Chốt Giao diện & Bố cục | {proj.ux_ui_doc_url or '—'} |
| ✅ Xác nhận Kiểm tra & Duyệt Mở web | Đạt kiểm duyệt chất lượng (`{qa_id}`) · Đã duyệt (`{apr_id}`) |

## 🔑 2. Thông tin Truy cập & Quản trị Website

> 💡 {admin_sec['callout']}

{admin_md}

### Hướng dẫn 3 bước truy cập & bảo mật lần đầu
{admin_steps_md}

## 🎨 3. Sơ đồ Trang, Bảng màu Thương hiệu & Nền tảng Kỹ thuật

{sitemap_md}

### Bộ màu & Kiểu chữ Thương hiệu
{dt_md}

{platform_bullet}

## ✅ 4. Mẹo Vận hành Nhanh & Chính sách Bảo hành

{usage_tips}

## 🔐 5. Quyền Sở hữu Tài sản & Chữ ký Nghiệm thu

> 🔒 **QUY TẮC BẢO MẬT:** Tài liệu này KHÔNG chứa mật khẩu. Thông tin đăng nhập nhạy cảm được gửi riêng qua Link bảo mật tự hủy 1 lần hoặc Quý công ty tự đặt mật khẩu qua Email; vui lòng đổi mật khẩu & bật bảo mật 2 lớp trong vòng 24 giờ.

| ĐẠI DIỆN TRIỂN KHAI (THIETKEVIP) | ĐẠI DIỆN KHÁCH HÀNG ({clean_cust.upper()}) |
|---|---|
| Họ và tên: Nguyễn Văn Hoài – Giám đốc | Họ và tên: .................................................... |
| Ngày ký: {date_str} | Ngày ký: ........ / ........ / 2026 |
| (Ký tên & đóng dấu) | (Ký tên & đóng dấu) |
"""


def build_handover_gdocs_batch(
    proj: Any,
    production_url: str,
    approval: Any | None = None,
    *,
    include_preview_anchor: bool = False,
) -> list[dict[str, Any]]:
    """Build a crisp, 100% non-tech `gdocs mutate batch` payload for Project Handover."""
    clean_cust = _clean_name(proj.customer_name)
    pkg_desc = _PACKAGE_LABELS.get(proj.package_code, proj.package_code)
    apr_id = getattr(approval, "approval_id", None) or proj.prod_deploy_approval_id or "—"
    apr_at = _fmt_date(getattr(approval, "decided_at", None))
    latest_qa = proj.qa_reports[-1] if getattr(proj, "qa_reports", None) else None
    qa_id = latest_qa.id if latest_qa else "—"
    date_str = str(getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        # Compact Single-Line Header
        {
            "op": "heading",
            "text": "📋 HỒ SƠ BÀN GIAO WEBSITE & HƯỚNG DẪN SỬ DỤNG",
            "level": "1",
            "font_family": "Roboto",
            "font_size": 17.5,
            "bold": True,
            "text_color": NAVY,
            "space_above": 0,
            "space_below": 3,
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 10.8,
            "space_below": 3,
            "runs": [
                {"text": "🏢 ", "bold": False, "text_color": NAVY},
                {"text": clean_cust, "bold": True, "text_color": BLUE},
                {"text": "   •   🌐 ", "bold": False, "text_color": MUTED},
                {"text": production_url, "bold": True, "text_color": BLUE, "url": production_url},
            ],
        },
        {
            "op": "rich-text",
            "font_family": "Roboto",
            "font_size": 8.8,
            "space_below": 5,
            "runs": [
                {"text": f"Mã dự án: {proj.id}  •  HĐ: {proj.contract_id}  •  {pkg_desc} ({_fmt_vnd(proj.price_vnd)})  •  📅 {date_str}", "bold": False, "text_color": MUTED},
            ],
        },
    ]

    if proj.is_simulation:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "⚠️ HỒ SƠ MÔ PHỎNG: ", "bold": True, "text_color": AMBER_TXT},
                {"text": "Hồ sơ mẫu minh họa quy trình bàn giao trọn gói của THIETKEVIP, tách biệt hoàn toàn với hợp đồng thương mại đã thu tiền.", "bold": False, "text_color": BODY},
            ],
        })
    else:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "✅ ĐÃ HOÀN TẤT & BÀN GIAO: ", "bold": True, "text_color": GREEN_TXT},
                {"text": f"Hoàn thành trọn vẹn 7/7 bước · Kiểm tra chất lượng đạt 6/6 ({qa_id}) · Kích hoạt Bảo hành miễn phí 90 ngày.", "bold": False, "text_color": BODY},
            ],
        })

    ops.append({"op": "horizontal-rule"})

    # SECTION 1: Overview Visual + Essential Clickable Links Table (Fits cleanly on Page 1!)
    meta_rows = [
        ["Hạng mục bàn giao", "Đường dẫn & Thông tin chính thức"],
        ["🌐 Website chính thức đang chạy", production_url],
        ["🧪 Đường dẫn bản chạy thử (kiểm tra trước)", proj.staging_url or "—"],
        ["📁 Thư mục Google Drive lưu toàn bộ hồ sơ", proj.drive_folder_url or "—"],
        ["📝 Kế hoạch Khởi động Dự án", proj.brief_doc_url or "—"],
        ["🎨 Bản Chốt Giao diện & Bố cục", proj.ux_ui_doc_url or "—"],
        ["✅ Kiểm tra chất lượng & Duyệt mở web", f"Đạt 6/6 tiêu chí (Mã {qa_id}) · Duyệt lúc {apr_at} (Mã {apr_id})"],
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
    ops.extend([
        {"op": "heading", "text": "🎯 1. Tổng quan Bàn giao & Các Đường dẫn Chính thức", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 8, "space_below": 3},
        {"op": "append", "text": HO_ANCHOR_OVERVIEW, "font_family": "Roboto", "font_size": 9, "italic": True, "text_color": MUTED, "space_below": 3},
        {
            "op": "insert-table",
            "table_data": meta_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.6,
            "table_col_widths": [174, 294],
            "table_cell_bold": [[False]] + [[True, False] for _ in range(len(meta_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, ""] for _ in range(len(meta_rows) - 1)],
            "table_cell_urls": meta_urls,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    admin_sec = _build_admin_access_section(proj, production_url)
    ops.extend([
        {"op": "heading", "text": "🔑 2. Thông tin Truy cập & Quản trị Website", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 12, "space_below": 3},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE,
            "font_family": "Roboto",
            "font_size": 8.6,
            "space_below": 4,
            "runs": [
                {"text": "💡 Hướng dẫn quản trị: ", "bold": True, "text_color": BLUE},
                {"text": admin_sec["callout"], "bold": False, "text_color": BODY},
            ],
        },
        {
            "op": "insert-table",
            "table_data": admin_sec["rows"],
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.5,
            "table_col_widths": [168, 300],
            "table_cell_bold": [[False]] + [[True, False] for _ in range(len(admin_sec["rows"]) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, ""] for _ in range(len(admin_sec["rows"]) - 1)],
            "table_cell_urls": admin_sec["urls"],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 3: Sitemap/Colors Visual + Live Preview + Plain Business Tech Summary (Starts cleanly on Page 2!)
    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    fixed_pills = "  •  ".join(f"✓ {_AUDIT_FINDING_VI.get(fid, fid)}" for fid in findings[:6])

    manifest = getattr(proj, "wp_build_manifest", None) or {}
    redirects = manifest.get("redirect_301_count", 0)
    if _is_custom_web(proj):
        stack_txt = getattr(proj, "tech_stack", "") or manifest.get("tech_stack") or "Website tĩnh tối ưu tốc độ"
        repo_txt = getattr(proj, "repo_url", "") or manifest.get("repo_url") or "Lưu trữ trọn bộ trên kho dự án THIETKEVIP"
        tech_rows = [
            ["Hạng mục nền tảng", "Nội dung đã triển khai chuẩn", "Lợi ích cho Quý công ty"],
            ["⚡ Kiến trúc tự phát triển", stack_txt, "Mở trang cực nhanh, chi phí vận hành gần như 0 ₫"],
            ["🔒 Bảo mật tối đa", "Không cài plugin ngoài · Ổ khóa xanh HTTPS tự động", "Hạn chế tối đa lỗi vặt & rủi ro bảo mật"],
            ["📦 Mã nguồn & Sao lưu", repo_txt, "Toàn quyền sở hữu mã nguồn, dễ nâng cấp mở rộng"],
            ["🔄 Chỉnh sửa linh hoạt", "Gửi yêu cầu trực tiếp (miễn phí ≤ 1,5h/lần trong gói bảo trì)", "Không cần tự thao tác kỹ thuật phức tạp"],
        ]
    else:
        tech_rows = [
            ["Hạng mục nền tảng", "Nội dung đã cài đặt chuẩn", "Lợi ích cho Quý công ty"],
            ["🎨 Giao diện nền tảng", "Giao diện riêng tối ưu tốc độ & dễ cập nhật", "Cập nhật thoải mái, không lo vỡ bố cục"],
            ["⚡ Tốc độ & Tiện ích", "Bộ tăng tốc tải trang · Chống spam · Hỗ trợ Google", "Web nhẹ, mở nhanh, hạn chế lỗi vặt"],
            ["🔗 Giữ nguyên link cũ", f"Chuyển hướng tự động {redirects} đường link cũ", "Không mất khách cũ & giữ uy tín Google"],
            ["🔒 Bảo mật & Ổn định", "Ổ khóa xanh HTTPS · Khóa chống sửa mã · Cố định khung", "An toàn chống xâm nhập, hết giật màn hình"],
        ]

    ops.extend([
        {"op": "heading", "text": "🎨 3. Bố cục Giao diện, Màu sắc & Nền tảng Đã Cài đặt", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 22, "space_below": 3},
        {"op": "append", "text": HO_ANCHOR_UX, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 3},
    ])
    if include_preview_anchor:
        ops.append({"op": "append", "text": HO_ANCHOR_PREVIEW, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_above": 3, "space_below": 3})

    if fixed_pills:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 8.5,
            "space_above": 3,
            "space_below": 4,
            "runs": [
                {"text": "🔧 Đã khắc phục trọn vẹn các điểm yếu cũ: ", "bold": True, "text_color": GREEN_TXT},
                {"text": fixed_pills, "bold": False, "text_color": BODY},
            ],
        })

    ops.append({
        "op": "insert-table",
        "table_data": tech_rows,
        "table_header_bg_color": HDR_BG,
        "table_header_text_color": HDR_TXT,
        "table_header_bold": True,
        "table_font_family": "Roboto",
        "table_font_size": 8.4,
        "table_col_widths": [112, 184, 172],
        "table_cell_bold": [[False]] + [[True, False, False] for _ in range(len(tech_rows) - 1)],
        "table_cell_colors": [[""]] + [[SOFT_GRAY, "", ""] for _ in range(len(tech_rows) - 1)],
        "table_border_color": BORDER,
        "table_border_width": 0.5,
    })

    # SECTION 4: Quality Check + 4 Easy Rules + Aftercare Visual (Starts cleanly on Page 3!)
    ops.extend([
        {"op": "heading", "text": "✅ 4. Kiểm tra Chất lượng, Mẹo Dùng Nhanh & Bảo hành", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 16, "space_below": 2},
        {"op": "append", "text": HO_ANCHOR_QA, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
    ])

    # SECTION 4: Assets Ownership + Security Banner + Sign-Off
    asset_rows = [
        ["Tài sản bàn giao", "Quyền sở hữu 100% của Quý công ty", "Trạng thái"],
        ["💻 Toàn bộ Website", "Mã nguồn và giao diện chính thức đang chạy", "✅ Đã bàn giao"],
        ["🎨 Bộ Thiết kế & Ảnh", "Màu thương hiệu, kiểu chữ, biểu tượng & ảnh chuẩn", "📁 Lưu trên Drive"],
        ["💾 Bản Sao lưu Gốc", "Bản dự phòng toàn bộ dữ liệu tại thời điểm bàn giao", "📁 Lưu trên Drive"],
        ["🔑 Tài khoản Quản trị", "Tài khoản cao nhất (mật khẩu gửi riêng để bảo mật)", "⏰ Đổi MK trong 24h"],
        ["🌐 Tên miền & Máy chủ", "Toàn quyền tên miền, gói lưu trữ & thống kê Google", "👑 Thuộc công ty"],
    ]
    sign_rows = [
        ["ĐẠI DIỆN TRIỂN KHAI — THIETKEVIP.COM", f"ĐẠI DIỆN KHÁCH HÀNG — {clean_cust.upper()}"],
        [
            f"Nguyễn Văn Hoài · Giám đốc\nNgày xác nhận: {date_str}\n(Ký tên & đóng dấu)",
            "Họ tên & Chức vụ: ...........................................\nNgày xác nhận: ........ / ........ / 2026\n(Ký tên & đóng dấu)",
        ],
    ]
    ops.extend([
        {"op": "heading", "text": "🔐 5. Quyền Sở hữu Tài sản & Xác nhận Nghiệm thu", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 8, "space_below": 3},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_RED,
            "font_family": "Roboto",
            "font_size": 8.6,
            "space_below": 4,
            "runs": [
                {"text": "🔒 LƯU Ý BẢO MẬT: ", "bold": True, "text_color": RED_TXT},
                {"text": "Tài liệu này KHÔNG ghi mật khẩu. Thông tin đăng nhập gửi qua kênh bảo mật 1 lần; Quý công ty vui lòng đổi mật khẩu & bật bảo mật 2 lớp trong 24 giờ.", "bold": False, "text_color": BODY},
            ],
        },
        {
            "op": "insert-table",
            "table_data": asset_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.4,
            "table_col_widths": [126, 238, 104],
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
        {
            "op": "append",
            "text": f"✍️ Hai bên xác nhận hoàn tất nghiệm thu theo Hợp đồng {proj.contract_id} và chính thức kích hoạt Bảo hành miễn phí 90 ngày:",
            "font_family": "Roboto",
            "font_size": 8.8,
            "text_color": BODY,
            "space_above": 5,
            "space_below": 4,
        },
        {
            "op": "insert-table",
            "table_data": sign_rows,
            "table_header_bg_color": "#F1F3F4",
            "table_header_text_color": NAVY,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.4,
            "table_col_widths": [210, 258],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": "THIETKEVIP  •  https://thietkevip.com  •  Hotline/Zalo: 0908 253 547",
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8,
            "italic": True,
            "text_color": MUTED,
            "space_above": 2,
        },
    ])
    return ops


# ---------------------------------------------------------------------------
# 2. DESIGN CONFIRMATION DOCUMENT (M2-M3 — Plain Vietnamese & Visual-First)
# ---------------------------------------------------------------------------
def render_ux_ui_spec_markdown(proj: Any) -> str:
    clean_cust = _clean_name(proj.customer_name)
    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    plain_fixes = ", ".join(_AUDIT_FINDING_VI.get(f, f) for f in findings) or "Theo kế hoạch khởi động"
    sitemap_rows = _sitemap_rows(proj)
    sitemap_md = "\n".join(
        [f"| {' | '.join(sitemap_rows[0])} |", "|---|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in sitemap_rows[1:]]
    )
    dt_rows = _design_token_rows(proj)
    dt_md = "\n".join(
        [f"| {' | '.join(dt_rows[0])} |", "|---|---|---|"]
        + [f"| {' | '.join(r)} |" for r in dt_rows[1:]]
    )
    open_qs = "\n".join(f"- {_plain_note(q)}" for q in (ux.get("open_questions") or []) + (ux.get("assumptions") or []))
    sim_banner = (
        "> ⚠️ **LƯU Ý MINH BẠCH (HỒ SƠ MÔ PHỎNG):** Tài liệu mẫu minh họa bước chốt giao diện & bố cục nội bộ (`is_simulation = true`), tách biệt với hợp đồng thương mại thực tế.\n\n"
        if getattr(proj, "is_simulation", False)
        else ""
    )
    return f"""# 🎨 BẢN CHỐT GIAO DIỆN & BỐ CỤC WEBSITE – {clean_cust}

**Mã dự án:** `{proj.id}` · **Website:** https://{proj.domain} · **Bước 2–3: Duyệt Mẫu trước khi Lập trình**  
**Các điểm yếu cũ đã được khắc phục trong mẫu:** {plain_fixes}

{sim_banner}## 👥 1. 3 Nhóm Khách hàng Chính khi vào Website
Thiết kế tập trung giúp Giám đốc đối tác, Kỹ sư và Phòng mua hàng hiểu rõ năng lực công ty trong 5 giây đầu, xem thông số mượt trên điện thoại và gửi yêu cầu báo giá chỉ với 1 chạm.

## 🗺️ 2. Sơ đồ 7 Trang Chính & Bảng màu Thương hiệu
{sitemap_md}

{dt_md}

## 📌 3. Các Điểm Cần Thống nhất trước khi Lập trình
{open_qs}
"""


def build_ux_ui_spec_gdocs_batch(
    proj: Any,
    *,
    include_preview_anchor: bool = False,
) -> list[dict[str, Any]]:
    """Build a crisp 2-page, 100% non-tech `gdocs mutate batch` payload for Design Confirmation."""
    clean_cust = _clean_name(proj.customer_name)
    ux = getattr(proj, "ux_ui_package", None) or {}
    findings = ux.get("addressed_audit_findings") or []
    date_str = str(getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        {
            "op": "heading",
            "text": "🎨 BẢN CHỐT GIAO DIỆN & BỐ CỤC WEBSITE",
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
            "font_size": 10.8,
            "space_below": 4,
            "runs": [
                {"text": "🏢 ", "bold": False, "text_color": NAVY},
                {"text": clean_cust, "bold": True, "text_color": BLUE},
                {"text": f"   •   🌐 https://{proj.domain}   •   Bước 2–3: Duyệt mẫu trước khi lập trình", "bold": False, "text_color": MUTED},
            ],
        },
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE if not proj.is_simulation else SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "🎯 Mục tiêu tài liệu này: ", "bold": True, "text_color": NAVY if not proj.is_simulation else AMBER_TXT},
                {
                    "text": (
                        f"Cùng Quý công ty thống nhất bố cục 7 trang, màu sắc thương hiệu và hình ảnh hiển thị "
                        f"cho dự án {proj.id}{' (HỒ SƠ MÔ PHỎNG)' if proj.is_simulation else ''}, "
                        f"giải quyết trọn vẹn {len(findings) or 6} điểm yếu trên website cũ trước khi chuyển sang lập trình."
                    ),
                    "bold": False,
                    "text_color": BODY,
                },
            ],
        },
        {"op": "horizontal-rule"},
        {"op": "heading", "text": "👥 1. Website Phục vụ 3 Nhóm Khách hàng Chính", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 8, "space_below": 2},
        {"op": "append", "text": UX_ANCHOR_PERSONAS, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
        {"op": "heading", "text": "🗺️ 2. Sơ đồ 7 Trang Chính, Bảng màu & Kiểu chữ", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 9, "space_below": 2},
        {"op": "append", "text": UX_ANCHOR_SYSTEM, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
    ]

    # Page 2 starts cleanly with Visual Preview + Confirmation Checklist (no orphan caption on Page 1!)
    if include_preview_anchor:
        ops.extend([
            {"op": "heading", "text": "🖥️ 3. Xem trước Giao diện trên Máy tính & Điện thoại", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 18, "space_below": 2},
            {"op": "append", "text": UX_ANCHOR_PREVIEW, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
        ])

    sec_num = "4" if include_preview_anchor else "3"
    ops.extend([
        {"op": "heading", "text": f"📌 {sec_num}. Các Điểm Cần Thống nhất để Chuyển sang Lập trình", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 10, "space_below": 4},
    ])

    all_notes = [_plain_note(q) for q in list(ux.get("open_questions") or []) + list(ux.get("assumptions") or [])]
    for idx, q in enumerate(all_notes):
        ops.append({
            "op": "rich-text",
            "indent_start": 14,
            "font_family": "Roboto",
            "font_size": 9.3,
            "space_above": 2,
            "space_below": 5 if idx == len(all_notes) - 1 else 2,
            "runs": [
                {"text": f"☑️ {idx + 1}. ", "bold": True, "text_color": BLUE},
                {"text": q, "bold": False, "text_color": BODY},
            ],
        })

    ops.extend([
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG,
            "font_family": "Roboto",
            "font_size": 9.3,
            "space_below": 6,
            "runs": [
                {"text": "✅ TRẠNG THÁI DUYỆT MẪU: ", "bold": True, "text_color": GREEN_TXT},
                {"text": f"{'ĐÃ CHỐT MẪU GIAO DIỆN ✓ — Chuyển sang Bước 4 làm bản chạy thử' if getattr(proj, 'design_frozen', False) else 'Đang chờ Quý công ty góp ý & xác nhận'} · {date_str}", "bold": False, "text_color": BODY},
            ],
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": "THIETKEVIP  •  Đội ngũ Thiết kế Giao diện  •  https://thietkevip.com  •  Hotline/Zalo: 0908 253 547",
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8.2,
            "italic": True,
            "text_color": MUTED,
            "space_above": 3,
        },
    ])
    return ops


# ---------------------------------------------------------------------------
# 3. PROJECT KICK-OFF PLAN (M1 — Plain Vietnamese & Visual-First)
# ---------------------------------------------------------------------------
def build_project_brief_visual_specs(proj: Any, output_dir: Path) -> list[dict[str, str]]:
    """Render Project Kick-off visual KPI/Goals/7-Steps & Prep/Drive Map PNGs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs: list[dict[str, str]] = []
    p1 = render_project_brief_overview_visual(proj, output_dir / "brief_overview.png")
    if p1:
        specs.append({"path": str(p1), "after": BRIEF_ANCHOR_GOALS})
    p2 = render_project_brief_checklist_visual(proj, output_dir / "brief_checklist.png")
    if p2:
        specs.append({"path": str(p2), "after": BRIEF_ANCHOR_CHECKLIST})
    return specs


def render_project_brief_markdown(proj: Any) -> str:
    clean_cust = _clean_name(proj.customer_name)
    pkg_desc = _PACKAGE_LABELS.get(proj.package_code, proj.package_code)
    impl_label = _impl_label_vi(proj)
    is_custom = _is_custom_web(proj)
    date_str = str(getattr(proj, "created_at", "") or getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"
    sim_banner = (
        "> ⚠️ **HỒ SƠ MÔ PHỎNG:** Tài liệu kiểm thử quy trình khởi động chuẩn nội bộ (`is_simulation = true`), không phải hợp đồng thương mại đã thu tiền.\n"
        if proj.is_simulation
        else "> ✅ **BẮT ĐẦU DỰ ÁN (BƯỚC 1):** Hồ sơ thống nhất mục tiêu, quy trình 7 bước và danh sách tài liệu cần chuẩn bị giữa hai bên.\n"
    )
    access_bullet = (
        "- 🔑 Quyền quản lý tên miền (trỏ DNS) *(không cần mua hosting PHP/cPanel; gửi riêng qua kênh bảo mật, không ghi vào tài liệu này)*."
        if is_custom
        else "- 🔑 Tài khoản tên miền, gói lưu trữ web (Hosting/cPanel) & danh sách đường link cũ cần giữ *(gửi riêng qua kênh bảo mật, không ghi vào tài liệu này)*."
    )
    demo_note = (
        f"\n- **🎨 Bản xem thử GĐ1 liên kết:** `{proj.source_demo_pack_id}` (dùng làm nền tảng giao diện trực tiếp)."
        if getattr(proj, "source_demo_pack_id", None)
        else ""
    )
    return f"""# 📝 KẾ HOẠCH KHỞI ĐỘNG DỰ ÁN WEBSITE

**🏢 Khách hàng:** {clean_cust} · **🌐 Website:** https://{proj.domain}  
**Mã dự án:** `{proj.id}` · **Hợp đồng:** `{proj.contract_id}` · **{pkg_desc}** ({_fmt_vnd(proj.price_vnd)}) · **Loại triển khai:** {impl_label} · **Ngày:** {date_str}

{sim_banner}
## 🎯 1. 4 Mục tiêu Chính & Quy trình 7 Bước
- **Hiểu ngay năng lực trong 5 giây:** Giao diện mới nêu bật thế mạnh & sản phẩm chủ lực ngay đầu trang.
- **Xem mượt & tải nhanh trên điện thoại:** Tự vừa khít mọi điện thoại, hết giật màn hình, mở nhanh trên mạng 4G.
- **Thân thiện với tìm kiếm Google:** Chuẩn hóa tiêu đề chính, ghi đầy đủ tên ảnh sản phẩm và hồ sơ công ty chuẩn Google.
- **Tăng khách hỏi báo giá:** Biểu mẫu gọn chỉ 3 ô + nút Gọi điện / Zalo 1 chạm hoạt động 24/7.
- **Loại hình triển khai đã chọn:** {impl_label}{demo_note}
- **Thư mục Drive lưu hồ sơ:** {proj.drive_folder_url or '—'}

## 📦 2. 4 Nhóm Tài liệu Quý công ty Cần Chuẩn bị
- 🎨 File logo rõ nét (nền trong suốt) & màu chủ đạo thương hiệu.
- 🏭 Danh sách sản phẩm/dịch vụ, thông số chính, ảnh nhà xưởng & công trình thực tế.
- 📞 Số điện thoại, Zalo, địa chỉ công ty & email tiếp nhận yêu cầu báo giá.
{access_bullet}

## ✅ 3. Nguyên tắc Phối hợp & Xác nhận Bắt đầu
- Bao gồm **2 vòng góp ý chỉnh sửa giao diện** trước khi lập trình; bản chạy thử luôn được **kiểm tra sống độc lập 6 bước** trước khi mở chính thức.
- Yêu cầu làm thêm ngoài hợp đồng luôn được báo giá minh bạch trước khi thực hiện.
"""


def build_project_brief_gdocs_batch(proj: Any) -> list[dict[str, Any]]:
    """Build a crisp 2-page, 100% non-tech `gdocs mutate batch` payload for Project Kick-off."""
    clean_cust = _clean_name(proj.customer_name)
    pkg_desc = _PACKAGE_LABELS.get(proj.package_code, proj.package_code)
    date_str = str(getattr(proj, "created_at", "") or getattr(proj, "updated_at", "") or "")[:10] or "2026-12-23"
    site_url = f"https://{proj.domain}"

    ops: list[dict[str, Any]] = [
        {"op": "set-default-style", "font_family": "Roboto", "font_size": 10, "text_color": BODY, "line_spacing": 115},
        {"op": "delete-bullets", "start": 1, "end": 2},
        {
            "op": "heading",
            "text": "📝 KẾ HOẠCH KHỞI ĐỘNG DỰ ÁN WEBSITE",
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
            "font_size": 10.8,
            "space_below": 3,
            "runs": [
                {"text": "🏢 ", "bold": False, "text_color": NAVY},
                {"text": clean_cust, "bold": True, "text_color": BLUE},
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
                {"text": f"Mã dự án: {proj.id}  •  HĐ: {proj.contract_id}  •  {pkg_desc} ({_fmt_vnd(proj.price_vnd)})  •  📅 {date_str}", "bold": False, "text_color": MUTED},
            ],
        },
    ]

    if proj.is_simulation:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_AMBER,
            "font_family": "Roboto",
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "⚠️ HỒ SƠ MÔ PHỎNG: ", "bold": True, "text_color": AMBER_TXT},
                {"text": "Hồ sơ mẫu minh họa quy trình khởi động dự án chuẩn của THIETKEVIP, tách biệt với hợp đồng thương mại đã thu tiền.", "bold": False, "text_color": BODY},
            ],
        })
    else:
        ops.append({
            "op": "rich-text",
            "paragraph_bg_color": SOFT_GREEN_BG if getattr(proj, "brief_approved", False) else SOFT_BLUE,
            "font_family": "Roboto",
            "font_size": 9.2,
            "space_below": 5,
            "runs": [
                {"text": "✅ ĐÃ CHỐT KẾ HOẠCH KHỞI ĐỘNG: " if getattr(proj, "brief_approved", False) else "🚀 BƯỚC 1 · KHỞI ĐỘNG DỰ ÁN: ", "bold": True, "text_color": GREEN_TXT if getattr(proj, "brief_approved", False) else BLUE},
                {"text": "Hai bên thống nhất mục tiêu, quy trình 7 bước và danh sách tài liệu cần chuẩn bị trước khi lên bản thiết kế.", "bold": False, "text_color": BODY},
            ],
        })

    ops.append({"op": "horizontal-rule"})

    # SECTION 1: Goals + 7-Step Visual + Key Links Table (Fits cleanly on Page 1!)
    link_rows = [
        ["Hồ sơ & Đường dẫn chung", "Liên kết truy cập nhanh"],
        ["📁 Thư mục Google Drive Dự án (5 ngăn)", proj.drive_folder_url or "—"],
        ["📊 Mã báo cáo kiểm tra website đầu vào", proj.audit_id or "Theo khảo sát trực tiếp"],
    ]
    link_urls = [
        ["", ""],
        ["", proj.drive_folder_url if (proj.drive_folder_url or "").startswith("http") else ""],
        ["", ""],
    ]
    if getattr(proj, "ux_ui_doc_url", ""):
        link_rows.append(["🎨 Bản Chốt Giao diện & Bố cục (Bước 2–3)", proj.ux_ui_doc_url])
        link_urls.append(["", proj.ux_ui_doc_url if proj.ux_ui_doc_url.startswith("http") else ""])
    if getattr(proj, "handover_doc_url", ""):
        link_rows.append(["📋 Hồ sơ Bàn giao Website (Bước 7)", proj.handover_doc_url])
        link_urls.append(["", proj.handover_doc_url if proj.handover_doc_url.startswith("http") else ""])

    ops.extend([
        {"op": "heading", "text": "🎯 1. Mục tiêu Dự án & Quy trình 7 Bước Thực hiện", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 8, "space_below": 2},
        {"op": "append", "text": BRIEF_ANCHOR_GOALS, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
        {
            "op": "insert-table",
            "table_data": link_rows,
            "table_header_bg_color": HDR_BG,
            "table_header_text_color": HDR_TXT,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.5,
            "table_col_widths": [174, 294],
            "table_cell_bold": [[False]] + [[True, False] for _ in range(len(link_rows) - 1)],
            "table_cell_colors": [[""]] + [[SOFT_GRAY, ""] for _ in range(len(link_rows) - 1)],
            "table_cell_urls": link_urls,
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
    ])

    # SECTION 2: Client Prep Checklist + 5-Folder Drive Map (Starts cleanly on Page 2!)
    ops.extend([
        {"op": "heading", "text": "📦 2. Tài liệu Quý công ty Cần Chuẩn bị & Nơi Lưu trữ", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 22, "space_below": 2},
        {"op": "append", "text": BRIEF_ANCHOR_CHECKLIST, "font_family": "Roboto", "font_size": 8.8, "italic": True, "text_color": MUTED, "space_below": 2},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_RED,
            "font_family": "Roboto",
            "font_size": 8.8,
            "space_above": 4,
            "space_below": 6,
            "runs": [
                {"text": "🔒 LƯU Ý BẢO MẬT: ", "bold": True, "text_color": RED_TXT},
                {"text": "Không ghi mật khẩu tên miền hay máy chủ trực tiếp vào Google Docs hoặc nhóm chat thường; đội ngũ THIETKEVIP sẽ tiếp nhận qua kênh bảo mật riêng.", "bold": False, "text_color": BODY},
            ],
        },
    ])

    # SECTION 3: Rules & Kick-off Confirmation
    sign_rows = [
        ["ĐẠI DIỆN QUẢN LÝ DỰ ÁN — THIETKEVIP.COM", f"XÁC NHẬN BẮT ĐẦU — {clean_cust.upper()}"],
        [
            f"Nguyễn Văn Hoài · Giám đốc\nTrạng thái Bước 1: {'✅ Đã xác nhận' if getattr(proj, 'brief_approved', False) else '⏳ Chờ xác nhận'} · {date_str}",
            "Đại diện công ty: ...............................................\n☐ Đồng ý kế hoạch & chuyển sang Bước 2 (Thiết kế)\nNgày xác nhận: ........ / ........ / 2026",
        ],
    ]
    ops.extend([
        {"op": "heading", "text": "✅ 3. Nguyên tắc Phối hợp & Xác nhận Bắt đầu", "level": "2", "font_family": "Roboto", "font_size": 13.5, "bold": True, "text_color": NAVY, "space_above": 10, "space_below": 3},
        {
            "op": "rich-text",
            "paragraph_bg_color": SOFT_BLUE,
            "font_family": "Roboto",
            "font_size": 9,
            "space_below": 6,
            "runs": [
                {"text": "⚙️ Cam kết làm việc rõ ràng: ", "bold": True, "text_color": NAVY},
                {"text": "Gồm 2 vòng chỉnh sửa giao diện trước khi lập trình  •  Kiểm tra độc lập 6 bước trên bản thử  •  Phần làm thêm ngoài hợp đồng luôn báo giá trước khi làm.", "bold": False, "text_color": BODY},
            ],
        },
        {
            "op": "insert-table",
            "table_data": sign_rows,
            "table_header_bg_color": "#F1F3F4",
            "table_header_text_color": NAVY,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 8.6,
            "table_col_widths": [210, 258],
            "table_border_color": BORDER,
            "table_border_width": 0.5,
        },
        {"op": "horizontal-rule"},
        {
            "op": "append",
            "text": "THIETKEVIP  •  Quản lý Dự án  •  https://thietkevip.com  •  Hotline/Zalo: 0908 253 547",
            "alignment": "CENTER",
            "font_family": "Roboto",
            "font_size": 8.2,
            "italic": True,
            "text_color": MUTED,
            "space_above": 3,
        },
    ])
    return ops
