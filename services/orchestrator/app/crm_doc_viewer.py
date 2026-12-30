"""Built-in Executive HTML Document Viewer for Cloud Run (Brief, Design Spec, Handover).

Allows the Founder to view, print/save as PDF, or copy-to-Google-Docs directly from
the CRM web app even when local `gdrive`/`gdocs` workstation CLIs are not present.
"""
from __future__ import annotations

import html as html_lib
import re
from typing import Any


def _inline_md(text: str) -> str:
    s = html_lib.escape(text, quote=True)
    # 1. Markdown links [label](https://... or /projects/...)
    s = re.sub(
        r"\[([^\]]+)\]\(((?:https?://|/projects/)[^)\s]+)\)",
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        s,
    )
    # 2. Bold **...** and inline code `...` BEFORE bare URL autolinking so **https://...** never leaks **
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)

    # 3. Auto-link bare https://... and relative /projects/{id}/docs/{kind} paths outside existing <a>...</a>
    def _autolink(m: re.Match[str]) -> str:
        if m.group(1):
            return m.group(1)
        if m.group(2):
            url = m.group(2)
            trail = ""
            while url and url[-1] in ".,;:":
                trail = url[-1] + trail
                url = url[:-1]
            return f'<a href="{url}" target="_blank" rel="noopener">{url}</a>{trail}'
        rel_path = m.group(3)
        labels = {
            "brief": "Mở Kế hoạch Khởi động ↗",
            "ux-ui": "Mở Bản chốt Giao diện ↗",
            "handover": "Mở Hồ sơ Bàn giao ↗",
        }
        kind = rel_path.rsplit("/", 1)[-1].lower()
        lbl = labels.get(kind, rel_path)
        return f'<a href="{rel_path}" target="_blank" rel="noopener">{lbl}</a>'

    s = re.sub(
        r"(<a\b[^>]*>.*?</a>)|(https?://[^\s<)*`]+)|(/projects/[A-Za-z0-9_-]+/docs/[a-z-]+)",
        _autolink,
        s,
    )
    # 4. Italic *...*
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
    return s


def _markdown_to_clean_html(md: str) -> str:
    lines = (md or "").splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    in_table = False
    table_rows: list[list[str]] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table() -> None:
        nonlocal in_table, table_rows
        if not in_table or not table_rows:
            in_table = False
            table_rows = []
            return
        header = table_rows[0]
        body = [r for r in table_rows[1:] if not all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in r)]
        out.append('<div class="tbl-wrap"><table><thead><tr>')
        for cell in header:
            out.append(f"<th>{_inline_md(cell.strip())}</th>")
        out.append("</tr></thead><tbody>")
        for row in body:
            out.append("<tr>")
            for idx in range(len(header)):
                val = row[idx].strip() if idx < len(row) else ""
                out.append(f"<td>{_inline_md(val)}</td>")
            out.append("</tr>")
        out.append("</tbody></table></div>")
        in_table = False
        table_rows = []

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()

        if stripped.startswith("|") and stripped.endswith("|"):
            close_lists()
            in_table = True
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            table_rows.append(cells)
            continue
        if in_table:
            flush_table()

        if not stripped:
            close_lists()
            continue

        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            close_lists()
            out.append("<hr />")
            continue

        m_h = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if m_h:
            close_lists()
            lvl = len(m_h.group(1))
            out.append(f"<h{lvl}>{_inline_md(m_h.group(2).strip())}</h{lvl}>")
            continue

        if stripped.startswith(">"):
            close_lists()
            out.append(f"<blockquote>{_inline_md(stripped.lstrip('>').strip())}</blockquote>")
            continue

        m_ul = re.match(r"^[-*]\s+(.*)$", stripped)
        if m_ul:
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item = m_ul.group(1).strip()
            item = re.sub(r"^\[ \]\s*", "☐ ", item)
            item = re.sub(r"^\[x\]\s*", "☑ ", item, flags=re.I)
            out.append(f"<li>{_inline_md(item)}</li>")
            continue

        m_ol = re.match(r"^\d+\.\s+(.*)$", stripped)
        if m_ol:
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline_md(m_ol.group(1).strip())}</li>")
            continue

        close_lists()
        out.append(f"<p>{_inline_md(stripped)}</p>")

    close_lists()
    flush_table()
    return "\n".join(out)


def render_crm_document_html(
    *,
    title: str,
    subtitle: str,
    markdown_body: str,
    extra_visual_blocks: list[str] | None = None,
    meta_badges: list[str] | None = None,
) -> str:
    """Render a clean, printable, non-tech THIETKEVIP executive document right inside the CRM."""
    e_title = html_lib.escape(title, quote=True)
    e_sub = html_lib.escape(subtitle, quote=True)
    body_html = _markdown_to_clean_html(markdown_body)
    badges_html = "".join(f'<span class="badge">{html_lib.escape(b, quote=True)}</span>' for b in (meta_badges or []))
    visuals_html = "\n".join(f'<div class="vis-card">{v}</div>' for v in (extra_visual_blocks or []) if v)
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow, noarchive" />
  <title>{e_title} — THIETKEVIP</title>
  <style>
    :root {{ --navy:#0F3D6E; --accent:#2563EB; --ink:#0F172A; --mut:#475569; --line:#E2E8F0; --bg:#F1F5F9; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif; background:var(--bg); color:var(--ink); line-height:1.6; font-size:14.5px; }}
    .topbar {{
      position:sticky; top:0; z-index:20; background:#0F2942; color:#fff; padding:10px 20px;
      display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;
      border-bottom:3px solid var(--accent);
    }}
    .topbar .brand {{ font-weight:800; font-size:14px; letter-spacing:.3px; }}
    .topbar .actions {{ display:flex; gap:8px; flex-wrap:wrap; }}
    .btn {{
      border:0; border-radius:8px; padding:7px 12px; font-size:12.5px; font-weight:700; cursor:pointer;
      text-decoration:none; display:inline-flex; align-items:center; gap:5px;
    }}
    .btn-blue {{ background:var(--accent); color:#fff; }}
    .btn-blue:hover {{ background:#1D4ED8; }}
    .btn-ghost {{ background:#1E3A5F; color:#F8FAFC; border:1px solid #334155; }}
    .btn-ghost:hover {{ background:#2C4F7C; }}
    .sheet {{
      max-width:860px; margin:24px auto 48px; background:#fff; border-radius:14px;
      box-shadow:0 12px 32px rgba(15,23,42,.08); overflow:hidden; border:1px solid var(--line);
    }}
    .doc-hdr {{
      background:linear-gradient(135deg,#0F2942,#0F3D6E); color:#fff; padding:26px 34px 22px;
      border-bottom:4px solid #F59E0B;
    }}
    .doc-hdr .eyebrow {{ font-size:11px; font-weight:700; letter-spacing:1px; text-transform:uppercase; color:#93C5FD; }}
    .doc-hdr h1 {{ margin:6px 0 4px; font-size:22px; line-height:1.3; color:#fff; }}
    .doc-hdr .sub {{ color:#CBD5E1; font-size:13.5px; }}
    .badges {{ display:flex; flex-wrap:wrap; gap:6px; margin-top:12px; }}
    .badge {{ background:rgba(255,255,255,.14); color:#F8FAFC; padding:3px 10px; border-radius:999px; font-size:11.5px; font-weight:600; }}
    .doc-body {{ padding:28px 34px 36px; }}
    .doc-body h1 {{ display:none; }}
    .doc-body h2 {{
      margin:24px 0 10px; font-size:16.5px; color:var(--navy);
      padding-bottom:6px; border-bottom:2px solid #DBEAFE;
    }}
    .doc-body h3 {{ margin:16px 0 8px; font-size:14.5px; color:#1E293B; }}
    .doc-body p {{ margin:8px 0; }}
    .doc-body ul, .doc-body ol {{ margin:8px 0 12px; padding-left:22px; }}
    .doc-body li {{ margin:4px 0; }}
    .doc-body blockquote {{
      margin:12px 0; padding:10px 14px; background:#EFF6FF; border-left:4px solid var(--accent);
      border-radius:0 8px 8px 0; color:#1E3A8A; font-size:13.5px;
    }}
    .doc-body code {{ background:#F1F5F9; padding:1px 5px; border-radius:4px; font-size:12.5px; color:#0F3D6E; }}
    .doc-body hr {{ border:0; border-top:1px solid var(--line); margin:20px 0; }}
    .tbl-wrap {{ overflow-x:auto; margin:12px 0 16px; }}
    table {{ width:100%; border-collapse:collapse; font-size:13.5px; }}
    th, td {{ border:1px solid var(--line); padding:8px 10px; text-align:left; vertical-align:top; }}
    th {{ background:#0F3D6E; color:#fff; font-weight:700; font-size:12.5px; }}
    tr:nth-child(even) td {{ background:#F8FAFC; }}
    .vis-card {{ margin:14px 0 20px; border:1px solid var(--line); border-radius:10px; overflow:hidden; background:#fff; }}
    .doc-ftr {{
      padding:14px 34px; background:#F8FAFC; border-top:1px solid var(--line);
      font-size:12px; color:var(--mut); display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px;
    }}
    #toast {{
      position:fixed; bottom:18px; right:18px; background:#15803D; color:#fff; padding:10px 14px;
      border-radius:9px; font-size:13px; font-weight:600; display:none; box-shadow:0 8px 20px rgba(0,0,0,.2);
    }}
    @media print {{
      body {{ background:#fff; }}
      .topbar, #toast {{ display:none !important; }}
      .sheet {{ margin:0; box-shadow:none; border:0; border-radius:0; max-width:none; }}
    }}
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">THIETKEVIP · Tài liệu Dự án Trực tuyến</div>
    <div class="actions">
      <button class="btn btn-blue" onclick="window.print()">🖨 In / Lưu thành PDF</button>
      <button class="btn btn-ghost" onclick="copyRich()">📋 Copy dán sang Google Docs</button>
      <a class="btn btn-ghost" href="/">← Quay lại CRM</a>
    </div>
  </div>
  <article class="sheet" id="doc-content">
    <div class="doc-hdr">
      <div class="eyebrow">THIETKEVIP · HỒ SƠ KHÁCH HÀNG</div>
      <h1>{e_title}</h1>
      <div class="sub">{e_sub}</div>
      {f'<div class="badges">{badges_html}</div>' if badges_html else ''}
    </div>
    <div class="doc-body">
      {body_html}
      {visuals_html}
    </div>
    <div class="doc-ftr">
      <span><strong>THIETKEVIP</strong> · https://thietkevip.com · Hotline/Zalo: 0908 253 547</span>
      <span>Tài liệu nội bộ / gửi khách hàng — tuyệt đối không chứa mật khẩu</span>
    </div>
  </article>
  <div id="toast">Đã copy nội dung — anh mở Google Docs và nhấn Ctrl+V!</div>
  <script>
    async function copyRich() {{
      const el = document.getElementById('doc-content');
      try {{
        if (navigator.clipboard && window.ClipboardItem) {{
          const blob = new Blob([el.innerHTML], {{ type: 'text/html' }});
          const txt = new Blob([el.innerText], {{ type: 'text/plain' }});
          await navigator.clipboard.write([new ClipboardItem({{ 'text/html': blob, 'text/plain': txt }})]);
        }} else {{
          await navigator.clipboard.writeText(el.innerText);
        }}
        const t = document.getElementById('toast');
        t.style.display = 'block';
        setTimeout(() => t.style.display = 'none', 4000);
      }} catch (e) {{
        alert('Không copy tự động được — anh hãy bôi đen nội dung hoặc bấm In / Lưu PDF.');
      }}
    }}
  </script>
</body>
</html>
"""
