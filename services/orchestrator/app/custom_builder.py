"""Multi-Page Custom Static Website Builder & Link/Smoke Verifier (Spec §6 — Giai đoạn 2).

Transforms a locked `WebsiteBlueprint` (and optional approved Stage 1 landing HTML)
into a complete, clean, production-ready 5-page B2B static website bundle:
  - dist/index.html        (approved landing page or Blueprint home)
  - dist/gioi-thieu.html   (Giới thiệu năng lực & doanh nghiệp)
  - dist/san-pham.html     (Sản phẩm & Dịch vụ chủ lực)
  - dist/du-an.html        (Dự án & Quy trình triển khai)
  - dist/lien-he.html      (Liên hệ & Yêu cầu báo giá)
  - dist/assets/styles.css (Brand color/font tokens from Blueprint)
  - dist/sitemap.xml       (Valid XML sitemap for Google indexing)
  - dist/robots.txt        (Production crawl policy)

Honesty guarantee:
- Uses ONLY verified company/blueprint facts; never fabricates phone numbers, awards, or metrics.
- Verifies zero broken internal relative links across all generated pages.
"""
from __future__ import annotations

import html as html_lib
import re
from typing import Any


def _esc(val: Any) -> str:
    return html_lib.escape(str(val or "").strip(), quote=True)


def _brand_tokens(blueprint: dict[str, Any] | None, proj: Any) -> dict[str, str]:
    bp = blueprint or {}
    brand = bp.get("brand") or {}
    ux = (getattr(proj, "ux_ui_package", None) or {}).get("design_tokens") or {}
    ux_colors = ux.get("colors") or {}
    return {
        "primary": str(brand.get("primary_color") or ux_colors.get("primary") or "#0F3D6E"),
        "accent": str(brand.get("accent_color") or ux_colors.get("accent") or "#D97706"),
        "font": str(brand.get("font_family") or '"Be Vietnam Pro", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'),
    }


def _company_info(blueprint: dict[str, Any] | None, proj: Any) -> dict[str, str]:
    bp = blueprint or {}
    comp = bp.get("company") or {}
    aa = getattr(proj, "admin_access", None) or {}
    clean_name = str(comp.get("name") or getattr(proj, "customer_name", "") or "").replace("[SIMULATION]", "").strip()
    domain = str(bp.get("domain") or getattr(proj, "domain", "") or "example.vn").strip().lower()
    return {
        "name": clean_name or domain,
        "domain": domain,
        "phone": str(comp.get("phone") or "").strip(),
        "email": str(comp.get("email") or aa.get("admin_email") or "").strip(),
        "address": str(comp.get("address") or "").strip(),
        "zalo": str(comp.get("zalo") or "").strip(),
    }


def _render_shared_css(tokens: dict[str, str]) -> str:
    return f""":root {{
  --primary: {tokens['primary']};
  --accent: {tokens['accent']};
  --ink: #0F172A;
  --muted: #475569;
  --surface: #F8FAFC;
  --border: #E2E8F0;
  --font: {tokens['font']};
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: var(--font); color: var(--ink); background: #fff; line-height: 1.6; }}
a {{ color: var(--primary); }}
.container {{ max-width: 1120px; margin: 0 auto; padding: 0 20px; }}
.site-header {{ background: var(--primary); color: #fff; position: sticky; top: 0; z-index: 20; border-bottom: 3px solid var(--accent); }}
.nav-row {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; min-height: 64px; flex-wrap: wrap; padding: 8px 0; }}
.brand {{ color: #fff; text-decoration: none; font-weight: 800; font-size: 18px; }}
.nav-links {{ display: flex; gap: 16px; flex-wrap: wrap; align-items: center; }}
.nav-links a {{ color: #E2E8F0; text-decoration: none; font-weight: 600; font-size: 14px; padding: 6px 8px; border-radius: 6px; }}
.nav-links a:hover, .nav-links a.active {{ color: #fff; background: rgba(255,255,255,.14); }}
.btn-cta {{ background: var(--accent); color: #fff !important; padding: 10px 16px; border-radius: 8px; text-decoration: none; font-weight: 700; display: inline-block; border: 0; cursor: pointer; }}
.hero {{ background: linear-gradient(135deg, var(--primary), #1E3A5F); color: #fff; padding: 56px 0; }}
.hero h1 {{ margin: 0 0 12px; font-size: clamp(26px, 4vw, 38px); line-height: 1.25; }}
.hero p {{ margin: 0 0 20px; max-width: 720px; color: #E2E8F0; font-size: 16px; }}
.section {{ padding: 48px 0; }}
.section-alt {{ background: var(--surface); border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 18px; }}
.card {{ background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 20px; }}
.card h2, .card h3 {{ margin: 0 0 8px; color: var(--primary); }}
.contact-form {{ display: grid; gap: 12px; max-width: 600px; }}
.contact-form input, .contact-form textarea {{ width: 100%; padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; font: inherit; }}
.site-footer {{ background: #0F172A; color: #CBD5E1; padding: 28px 0; font-size: 13.5px; }}
.site-footer a {{ color: #93C5FD; }}
"""


def _render_subpage_html(
    *,
    company: dict[str, str],
    active_slug: str,
    page_title: str,
    h1_text: str,
    lead_text: str,
    body_html: str,
    meta_desc: str,
) -> str:
    nav_specs = [
        ("index.html", "Trang chủ"),
        ("gioi-thieu.html", "Giới thiệu"),
        ("san-pham.html", "Sản phẩm & Dịch vụ"),
        ("du-an.html", "Dự án"),
        ("lien-he.html", "Liên hệ"),
    ]
    nav_html = "".join(
        f'<a href="{href}" class="{"active" if href == active_slug else ""}">{_esc(label)}</a>'
        for href, label in nav_specs
    )
    canonical = f"https://{company['domain']}/{'' if active_slug == 'index.html' else active_slug}"
    contact_bits = []
    if company["phone"]:
        tel_href = re.sub(r"[^\d+]", "", company["phone"])
        contact_bits.append(f'Hotline: <a href="tel:{_esc(tel_href)}">{_esc(company["phone"])}</a>')
    if company["email"]:
        contact_bits.append(f'Email: <a href="mailto:{_esc(company["email"])}">{_esc(company["email"])}</a>')
    if company["address"]:
        contact_bits.append(f'Địa chỉ: {_esc(company["address"])}')
    footer_contact = " · ".join(contact_bits) or f"Website chính thức: https://{_esc(company['domain'])}"

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(page_title)} — {_esc(company['name'])}</title>
  <meta name="description" content="{_esc(meta_desc)}" />
  <link rel="canonical" href="{_esc(canonical)}" />
  <link rel="stylesheet" href="assets/styles.css" />
</head>
<body>
  <header class="site-header">
    <div class="container nav-row">
      <a class="brand" href="index.html">{_esc(company['name'])}</a>
      <nav class="nav-links" aria-label="Điều hướng chính">
        {nav_html}
        <a class="btn-cta" href="lien-he.html">Nhận báo giá</a>
      </nav>
    </div>
  </header>
  <main>
    <section class="hero">
      <div class="container">
        <h1>{_esc(h1_text)}</h1>
        <p>{_esc(lead_text)}</p>
        <a class="btn-cta" href="lien-he.html">Liên hệ tư vấn ngay →</a>
      </div>
    </section>
    {body_html}
  </main>
  <footer class="site-footer">
    <div class="container">
      <div><strong>{_esc(company['name'])}</strong> · {footer_contact}</div>
      <div style="margin-top:6px;color:#94A3B8">Kiến trúc tĩnh tối ưu tốc độ &amp; bảo mật — Bàn giao bởi THIETKEVIP.</div>
    </div>
  </footer>
</body>
</html>
"""


def build_custom_static_site(
    proj: Any,
    *,
    blueprint: dict[str, Any] | None = None,
    primary_index_html: str | None = None,
) -> dict[str, str]:
    """Build a complete multi-page Custom Static website under `dist/`."""
    tokens = _brand_tokens(blueprint, proj)
    company = _company_info(blueprint, proj)
    bp = blueprint or {}
    pages_spec = bp.get("pages") or []
    domain = company["domain"]

    out: dict[str, str] = {
        "dist/assets/styles.css": _render_shared_css(tokens),
    }

    # 1. Primary index.html: use approved clean Stage 1/Staging HTML when present, else generate from Blueprint
    if primary_index_html and primary_index_html.strip():
        out["dist/index.html"] = primary_index_html
    else:
        home_cards = "".join(
            f'<article class="card"><h3>{_esc(p.get("title") or "Hạng mục")}</h3>'
            f'<p>Nội dung cấu trúc chuẩn B2B cho doanh nghiệp {_esc(company["name"])}.</p></article>'
            for p in (pages_spec[:4] or [{"title": "Giải pháp B2B"}, {"title": "Năng lực triển khai"}, {"title": "Tư vấn & Báo giá"}])
        )
        out["dist/index.html"] = _render_subpage_html(
            company=company,
            active_slug="index.html",
            page_title="Trang chủ",
            h1_text=f"{company['name']} — Giải pháp Doanh nghiệp B2B",
            lead_text=f"Cổng thông tin chính thức của {company['name']} ({domain}), tối ưu tốc độ trên di động và chuẩn tìm kiếm Google.",
            body_html=f'<section class="section"><div class="container"><div class="grid">{home_cards}</div></div></section>',
            meta_desc=f"Trang chủ chính thức của {company['name']} ({domain}).",
        )

    # 2. Subpage: Giới thiệu
    about_body = f"""
    <section class="section">
      <div class="container">
        <div class="grid">
          <article class="card">
            <h2>Hồ sơ doanh nghiệp</h2>
            <p><strong>{_esc(company['name'])}</strong> hoạt động trực tuyến tại <strong>{_esc(domain)}</strong>, tập trung cung cấp sản phẩm và dịch vụ chuẩn chất lượng cho khách hàng doanh nghiệp.</p>
          </article>
          <article class="card">
            <h2>Cam kết vận hành</h2>
            <p>Minh bạch thông số kỹ thuật, tiến độ rõ ràng và phản hồi yêu cầu báo giá nhanh chóng qua kênh liên hệ chính thức.</p>
          </article>
          <article class="card">
            <h2>Thông tin liên hệ</h2>
            <p>{_esc(company['address'] or 'Liên hệ trực tiếp để nhận hồ sơ năng lực đầy đủ.')}</p>
            <p><a href="lien-he.html">Xem kênh liên hệ &amp; gửi yêu cầu →</a></p>
          </article>
        </div>
      </div>
    </section>"""
    out["dist/gioi-thieu.html"] = _render_subpage_html(
        company=company,
        active_slug="gioi-thieu.html",
        page_title="Giới thiệu năng lực",
        h1_text=f"Giới thiệu {company['name']}",
        lead_text="Thông tin tổng quan về năng lực, định hướng chất lượng và cam kết đồng hành cùng đối tác B2B.",
        body_html=about_body,
        meta_desc=f"Giới thiệu năng lực doanh nghiệp {company['name']}.",
    )

    # 3. Subpage: Sản phẩm & Dịch vụ
    sitemap_items = (getattr(proj, "ux_ui_package", None) or {}).get("sitemap") or [
        "Danh mục sản phẩm / giải pháp chủ lực",
        "Tư vấn kỹ thuật & thiết kế theo yêu cầu",
        "Lắp đặt, bàn giao & bảo trì định kỳ",
    ]
    prod_cards = "".join(
        f'<article class="card"><h2>{_esc(str(item).split("(", 1)[0].strip())}</h2>'
        f'<p>Hỗ trợ tư vấn chi tiết thông số, báo giá minh bạch theo khối lượng thực tế.</p>'
        f'<p><a href="lien-he.html">Yêu cầu báo giá mục này →</a></p></article>'
        for item in sitemap_items[:6]
    )
    out["dist/san-pham.html"] = _render_subpage_html(
        company=company,
        active_slug="san-pham.html",
        page_title="Sản phẩm & Dịch vụ",
        h1_text=f"Sản phẩm & Dịch vụ — {company['name']}",
        lead_text="Danh mục giải pháp và dịch vụ trọng tâm được trình bày rõ ràng, dễ tra cứu trên cả máy tính và điện thoại.",
        body_html=f'<section class="section"><div class="container"><div class="grid">{prod_cards}</div></div></section>',
        meta_desc=f"Danh mục sản phẩm và dịch vụ của {company['name']}.",
    )

    # 4. Subpage: Dự án tiêu biểu
    proj_body = """
    <section class="section">
      <div class="container">
        <div class="grid">
          <article class="card">
            <h2>Quy trình triển khai chuẩn</h2>
            <p>Khảo sát yêu cầu thực tế → Đề xuất phương án kỹ thuật &amp; báo giá minh bạch → Thực hiện &amp; kiểm duyệt → Bàn giao và hỗ trợ sau bán hàng.</p>
          </article>
          <article class="card">
            <h2>Hồ sơ công trình &amp; đối tác</h2>
            <p>Quý khách hàng có thể yêu cầu bộ hồ sơ năng lực và hình ảnh dự án thực tế mới nhất qua trang <a href="lien-he.html">Liên hệ &amp; Báo giá</a>.</p>
          </article>
        </div>
      </div>
    </section>"""
    out["dist/du-an.html"] = _render_subpage_html(
        company=company,
        active_slug="du-an.html",
        page_title="Dự án & Quy trình",
        h1_text=f"Dự án & Quy trình Làm việc — {company['name']}",
        lead_text="Quy trình phối hợp rõ ràng từ tiếp nhận yêu cầu đến nghiệm thu bàn giao cho đối tác doanh nghiệp.",
        body_html=proj_body,
        meta_desc=f"Dự án tiêu biểu và quy trình triển khai của {company['name']}.",
    )

    # 5. Subpage: Liên hệ & Báo giá
    action_attr = f"mailto:{_esc(company['email'])}" if company["email"] else "#"
    contact_lines = []
    if company["phone"]:
        tel_clean = re.sub(r"[^\d+]", "", company["phone"])
        contact_lines.append(f'<p><strong>Hotline:</strong> <a href="tel:{_esc(tel_clean)}">{_esc(company["phone"])}</a></p>')
    if company["email"]:
        contact_lines.append(f'<p><strong>Email:</strong> <a href="mailto:{_esc(company["email"])}">{_esc(company["email"])}</a></p>')
    if company["zalo"]:
        contact_lines.append(f'<p><strong>Zalo:</strong> <a href="{_esc(company["zalo"])}" target="_blank" rel="noopener">{_esc(company["zalo"])}</a></p>')
    if company["address"]:
        contact_lines.append(f'<p><strong>Địa chỉ:</strong> {_esc(company["address"])}</p>')
    contact_card_html = "".join(contact_lines) or f'<p><strong>Website:</strong> https://{_esc(domain)}</p>'

    contact_body = f"""
    <section class="section">
      <div class="container">
        <div class="grid">
          <article class="card">
            <h2>Thông tin liên hệ trực tiếp</h2>
            {contact_card_html}
          </article>
          <article class="card">
            <h2>Gửi yêu cầu báo giá</h2>
            <form class="contact-form" action="{action_attr}" method="post" enctype="text/plain">
              <label>Họ tên / Doanh nghiệp<input type="text" name="name" required placeholder="Nhập tên công ty hoặc người liên hệ" /></label>
              <label>Số điện thoại / Email<input type="text" name="contact" required placeholder="Số điện thoại hoặc email nhận báo giá" /></label>
              <label>Nội dung yêu cầu<textarea name="message" rows="4" required placeholder="Mô tả nhu cầu sản phẩm / dịch vụ cần báo giá..."></textarea></label>
              <button class="btn-cta" type="submit">Gửi yêu cầu báo giá</button>
            </form>
          </article>
        </div>
      </div>
    </section>"""
    out["dist/lien-he.html"] = _render_subpage_html(
        company=company,
        active_slug="lien-he.html",
        page_title="Liên hệ & Báo giá",
        h1_text=f"Liên hệ {company['name']}",
        lead_text="Gửi yêu cầu tư vấn kỹ thuật và báo giá nhanh — đội ngũ phụ trách sẽ liên hệ lại sớm nhất.",
        body_html=contact_body,
        meta_desc=f"Liên hệ và yêu cầu báo giá tại {company['name']} ({domain}).",
    )

    # 6. Production sitemap.xml & robots.txt
    urls = [
        f"https://{domain}/",
        f"https://{domain}/gioi-thieu.html",
        f"https://{domain}/san-pham.html",
        f"https://{domain}/du-an.html",
        f"https://{domain}/lien-he.html",
    ]
    sitemap_entries = "\n".join(f"  <url><loc>{_esc(u)}</loc></url>" for u in urls)
    out["dist/sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{sitemap_entries}\n"
        "</urlset>\n"
    )
    out["dist/robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: https://{domain}/sitemap.xml\n"
    return out


def verify_custom_site_links(files_text: dict[str, str]) -> tuple[bool, list[str]]:
    """Verify every internal relative href/src inside `dist/*.html` resolves to a bundled file."""
    errors: list[str] = []
    dist_files = {k[len("dist/"):] for k in files_text if k.startswith("dist/")}
    for path, content in files_text.items():
        if not path.startswith("dist/") or not path.endswith(".html"):
            continue
        for attr in re.findall(r"""(?:href|src)=["']([^"']+)["']""", content, flags=re.I):
            ref = attr.strip()
            if (
                not ref
                or ref.startswith(("#", "http://", "https://", "mailto:", "tel:", "data:", "javascript:", "/"))
            ):
                continue
            clean_ref = ref.split("#", 1)[0].split("?", 1)[0].lstrip("./")
            if clean_ref and clean_ref not in dist_files:
                errors.append(f"Liên kết nội bộ bị thiếu trong {path}: {clean_ref}")
    return len(errors) == 0, errors
