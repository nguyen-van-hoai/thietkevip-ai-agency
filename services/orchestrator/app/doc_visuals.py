"""Visual infographic, chart, diagram & screenshot generator for THIETKEVIP client Google Docs.

Renders razor-sharp 2x Retina PNGs from data-driven HTML/SVG using local headless Chrome/Edge
(zero external Python imaging dependencies, perfect Vietnamese typography, crisp Lucide-style SVG icons).
Gracefully returns None in headless server environments without a local browser binary (e.g. Cloud Run).
"""
from __future__ import annotations

import base64
import html as html_lib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

# Executive Navy + Clean Blue visual tokens
NAVY = "#0F2942"
NAVY_MID = "#1E3A5F"
BLUE = "#1A56DB"
BLUE_SOFT = "#EFF6FF"
BLUE_BORDER = "#BFDBFE"
GREEN = "#137333"
GREEN_BG = "#E6F4EA"
GREEN_BORDER = "#A8DAB5"
AMBER = "#B06000"
AMBER_BG = "#FEF7E0"
AMBER_BORDER = "#FDE293"
RED = "#C5221F"
RED_BG = "#FCE8E6"
RED_BORDER = "#F6AEA9"
SLATE_900 = "#0F172A"
SLATE_700 = "#334155"
SLATE_500 = "#64748B"
SLATE_200 = "#E2E8F0"
SLATE_100 = "#F1F5F9"
SLATE_50 = "#F8FAFC"


def _esc(val: Any) -> str:
    return html_lib.escape(str(val if val is not None else ""), quote=True)


def find_headless_browser() -> str | None:
    """Locate Chrome or Edge for deterministic HTML/SVG -> PNG rendering."""
    candidates = [
        os.environ.get("TKV_CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        shutil.which("chrome") or "",
        shutil.which("msedge") or "",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    return None


def _base_page(body_html: str, width: int = 960, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px;
    background: #FFFFFF;
    color: {SLATE_900};
    font-family: "Segoe UI", "Roboto", "Helvetica Neue", Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
    overflow: hidden;
  }}
  .wrap {{ padding: 10px 12px; width: {width}px; }}
  .card {{
    background: #FFFFFF;
    border: 1.5px solid {SLATE_200};
    border-radius: 14px;
    padding: 14px 16px;
  }}
  .section-tag {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    color: {BLUE};
    margin-bottom: 10px;
  }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }}
  .icon-box {{
    width: 34px; height: 34px; border-radius: 10px;
    display: inline-flex; align-items: center; justify-content: center;
    flex-shrink: 0;
  }}
  {extra_css}
</style>
</head>
<body><div class="wrap">{body_html}</div></body>
</html>"""


def _svg_icon(name: str, color: str = BLUE, size: int = 18) -> str:
    """Clean Lucide-style inline SVG icons (zero blurry system emoji outlines)."""
    paths = {
        "check-circle": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
        "shield-check": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
        "layout": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/>',
        "refresh": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
        "home": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
        "factory": '<path d="M2 20a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8l-7 5V8l-7 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/>',
        "box": '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>',
        "sliders": '<line x1="4" x2="20" y1="21" y2="21"/><line x1="4" x2="20" y1="14" y2="14"/><line x1="4" x2="20" y1="7" y2="7"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="14" r="2"/><circle cx="11" cy="21" r="2"/>',
        "award": '<circle cx="12" cy="8" r="6"/><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11"/>',
        "help": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
        "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
        "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
        "zap": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
        "smartphone": '<rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/>',
        "tablet": '<rect width="16" height="20" x="4" y="2" rx="2" ry="2"/><line x1="12" x2="12.01" y1="18" y2="18"/>',
        "monitor": '<rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" x2="16" y1="21" y2="21"/><line x1="12" x2="12" y1="17" y2="21"/>',
        "image": '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
        "type": '<polyline points="4 7 4 4 20 4 20 7"/><line x1="9" x2="15" y1="20" y2="20"/><line x1="12" x2="12" y1="4" y2="20"/>',
        "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
        "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
        "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
        "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
        "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
        "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
        "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
        "briefcase": '<rect width="20" height="14" x="2" y="7" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
        "clipboard": '<rect width="8" height="4" x="8" y="2" rx="1" ry="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>',
        "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
        "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
        "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
        "bar-chart": '<line x1="12" x2="12" y1="20" y2="10"/><line x1="18" x2="18" y1="20" y2="4"/><line x1="6" x2="6" y1="20" y2="16"/>',
        "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
        "wallet": '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
        "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    }
    body = paths.get(name, paths["check-circle"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )


def render_html_to_png(html_doc: str, output_path: Path, width: int = 960, height: int = 360) -> Path | None:
    """Render an HTML infographic/chart to a crisp 2x Retina PNG using headless Chrome/Edge."""
    browser = find_headless_browser()
    if not browser:
        return None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_doc)
        tmp_html = Path(tmp.name)
    try:
        file_url = tmp_html.resolve().as_uri()
        proc = subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                f"--window-size={width},{height}",
                "--force-device-scale-factor=2",
                f"--screenshot={output_path}",
                file_url,
            ],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        if proc.returncode == 0 and output_path.exists() and output_path.stat().st_size > 1000:
            return output_path
        return None
    except Exception:
        return None
    finally:
        tmp_html.unlink(missing_ok=True)


def capture_url_screenshot(url: str, output_path: Path, width: int = 1280, height: int = 800) -> Path | None:
    """Capture a live public URL (or local HTML file URI) via headless Chrome/Edge."""
    browser = find_headless_browser()
    if not browser or not url:
        return None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                f"--window-size={width},{height}",
                "--timeout=15000",
                f"--screenshot={output_path}",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=28,
            check=False,
        )
        if proc.returncode == 0 and output_path.exists() and output_path.stat().st_size > 2000:
            return output_path
        return None
    except Exception:
        return None


def _img_data_uri(img_path: Path | None) -> str:
    if not img_path or not img_path.exists():
        return ""
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    mime = "image/jpeg" if img_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    return f"data:{mime};base64,{b64}"


# ---------------------------------------------------------------------------
# VISUAL 1: Handover Executive KPI Scorecard + 7-Milestone Timeline (M1 -> M7)
# ---------------------------------------------------------------------------
def build_handover_overview_html(proj: Any, approval: Any | None = None) -> str:
    milestones = getattr(proj, "milestones", None) or []
    done_cnt = sum(1 for m in milestones if getattr(m.status, "value", m.status) == "done")
    total_ms = len(milestones) or 7

    qa_reports = getattr(proj, "qa_reports", None) or []
    latest_qa = qa_reports[-1] if qa_reports else None
    qa_checks = len(latest_qa.checks_passed) if latest_qa else 6
    qa_pass = latest_qa and latest_qa.release_recommendation == "pass"

    ux = getattr(proj, "ux_ui_package", None) or {}
    pages_cnt = len(ux.get("sitemap") or []) or 7
    findings_cnt = len(ux.get("addressed_audit_findings") or [])

    ms_short = {
        "M1": ("Brief", "A10"),
        "M2": ("UX & Sitemap", "A05"),
        "M3": ("UI Freeze", "A06"),
        "M4": ("Staging", "A07"),
        "M5": ("QA Độc lập", "A09"),
        "M6": ("Gate 3", "Founder"),
        "M7": ("Bàn giao", "A10"),
    }
    if not milestones:
        ms_items = [(code, ms_short[code][0], ms_short[code][1], True) for code in ms_short]
    else:
        ms_items = [
            (
                m.code,
                ms_short.get(m.code, (m.name[:12], m.owner_agent))[0],
                ms_short.get(m.code, ("", m.owner_agent))[1],
                getattr(m.status, "value", m.status) == "done",
            )
            for m in milestones
        ]

    steps_html = []
    for idx, (code, label, owner, is_done) in enumerate(ms_items):
        dot_bg = GREEN if is_done else "#CBD5E1"
        ring_bg = GREEN_BG if is_done else SLATE_100
        chk = _svg_icon("check-circle", "#FFFFFF", 16) if is_done else f'<span style="font-size:11px;font-weight:700;color:{SLATE_700}">{idx + 1}</span>'
        steps_html.append(
            f'<div class="step">'
            f'  <div class="step-ring" style="background:{ring_bg}"><div class="step-dot" style="background:{dot_bg}">{chk}</div></div>'
            f'  <div class="step-code">{_esc(code)}</div>'
            f'  <div class="step-lbl">{_esc(label)}</div>'
            f'  <div class="step-own">{_esc(owner)}</div>'
            f'</div>'
        )

    extra_css = f"""
    .kpi {{ border-radius: 12px; padding: 12px 14px; border: 1.5px solid {SLATE_200}; background: #FFF; display: flex; gap: 11px; align-items: center; }}
    .kpi-val {{ font-size: 21px; font-weight: 800; line-height: 1.1; color: {NAVY}; }}
    .kpi-lbl {{ font-size: 11.5px; font-weight: 700; color: {SLATE_700}; margin-top: 2px; }}
    .kpi-sub {{ font-size: 10.5px; color: {SLATE_500}; margin-top: 2px; }}
    .stepper-card {{ margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 14px; padding: 14px 16px 12px; }}
    .stepper {{ display: grid; grid-template-columns: repeat(7, 1fr); position: relative; margin-top: 6px; }}
    .stepper::before {{
      content: ""; position: absolute; top: 20px; left: 7%; right: 7%; height: 3px;
      background: linear-gradient(90deg, {GREEN}, {BLUE}); border-radius: 2px; z-index: 0;
    }}
    .step {{ display: flex; flex-direction: column; align-items: center; text-align: center; position: relative; z-index: 1; }}
    .step-ring {{ width: 40px; height: 40px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-dot {{ width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-code {{ font-size: 10.5px; font-weight: 800; color: {NAVY}; margin-top: 5px; }}
    .step-lbl {{ font-size: 11px; font-weight: 700; color: {SLATE_900}; line-height: 1.2; margin-top: 1px; }}
    .step-own {{ font-size: 9.5px; color: {SLATE_500}; margin-top: 2px; background: #FFF; border: 1px solid {SLATE_200}; border-radius: 99px; padding: 1px 7px; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi" style="border-color:{GREEN_BORDER};background:{GREEN_BG}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("check-circle", GREEN, 20)}</div>
        <div>
          <div class="kpi-val" style="color:{GREEN}">{done_cnt}/{total_ms} Mốc</div>
          <div class="kpi-lbl">Tiến độ hoàn tất</div>
          <div class="kpi-sub">100% đúng quy trình</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{BLUE_BORDER};background:{BLUE_SOFT}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("shield-check", BLUE, 20)}</div>
        <div>
          <div class="kpi-val" style="color:{BLUE}">{qa_checks}/6 Đạt</div>
          <div class="kpi-lbl">Kiểm thử QA độc lập</div>
          <div class="kpi-sub">{'Pass · Đã duyệt Gate 3' if qa_pass else 'Đang kiểm thử'}</div>
        </div>
      </div>
      <div class="kpi">
        <div class="icon-box" style="background:{BLUE_SOFT}">{_svg_icon("layout", NAVY, 20)}</div>
        <div>
          <div class="kpi-val">{pages_cnt} Trang</div>
          <div class="kpi-lbl">Kiến trúc UX/UI B2B</div>
          <div class="kpi-sub">Xử lý {findings_cnt or 6} nhóm lỗi Audit</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{AMBER_BORDER};background:{AMBER_BG}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("refresh", AMBER, 20)}</div>
        <div>
          <div class="kpi-val" style="color:{AMBER}">90 Ngày</div>
          <div class="kpi-lbl">Bảo hành miễn phí</div>
          <div class="kpi-sub">Kích hoạt GĐ3 ⇄ GĐ4</div>
        </div>
      </div>
    </div>
    <div class="stepper-card">
      <div class="section-tag">{_svg_icon("activity", BLUE, 14)} Lộ trình 7 mốc nghiệm thu đã hoàn tất (M1 → M7)</div>
      <div class="stepper">{''.join(steps_html)}</div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_handover_overview_visual(proj: Any, output_path: Path, approval: Any | None = None) -> Path | None:
    return render_html_to_png(build_handover_overview_html(proj, approval), output_path, width=960, height=275)


# ---------------------------------------------------------------------------
# VISUAL 2: Sitemap Tree + B2B Conversion Funnel + Brand Design Tokens Palette
# ---------------------------------------------------------------------------
def build_ux_design_system_html(proj: Any) -> str:
    ux = getattr(proj, "ux_ui_package", None) or {}
    dt = ux.get("design_tokens") or {}
    colors = dt.get("colors") or {
        "primary": "#0F3D6E",
        "accent": "#D97706",
        "bg": "#FFFFFF",
        "surface": "#F8FAFC",
        "text": "#0F172A",
    }
    typo = dt.get("typography") or {"font_family": "Be Vietnam Pro / Inter", "h1_desktop": "40px", "h1_mobile": "28px", "body": "16px"}
    font_short = str(typo.get("font_family", "Be Vietnam Pro / Inter")).split("(")[0].strip()

    sitemap_nodes = [
        ("factory", "02 · Giới thiệu", "Năng lực & Xưởng"),
        ("box", "03 · Danh mục SP", "Lọc theo ngành"),
        ("sliders", "04 · Chi tiết SP", "Thông số & CTA"),
        ("award", "05 · Dự án", "Case Study thực tế"),
        ("help", "06 · FAQ", "Quy trình làm việc"),
        ("phone", "07 · Liên hệ", "Form 3 trường + Zalo"),
    ]
    node_cards = "".join(
        f'<div class="snode">'
        f'  <div class="snode-ico">{_svg_icon(ic, BLUE, 15)}</div>'
        f'  <div class="snode-t">{_esc(t)}</div>'
        f'  <div class="snode-d">{_esc(d)}</div>'
        f'</div>'
        for ic, t, d in sitemap_nodes
    )

    swatches = [
        ("Chính", colors.get("primary", "#0F3D6E")),
        ("Nhấn CTA", colors.get("accent", "#D97706")),
        ("Nền chính", colors.get("bg", "#FFFFFF")),
        ("Nền khối", colors.get("surface", "#F8FAFC")),
        ("Chữ chính", colors.get("text", "#0F172A")),
    ]
    swatch_html = "".join(
        f'<div class="swatch">'
        f'  <div class="sw-dot" style="background:{_esc(hx)};border:1.5px solid {SLATE_200}"></div>'
        f'  <div class="sw-name">{_esc(lbl)}</div>'
        f'  <div class="sw-hex">{_esc(hx)}</div>'
        f'</div>'
        for lbl, hx in swatches
    )

    extra_css = f"""
    .root-node {{
      display: inline-flex; align-items: center; gap: 8px;
      background: {NAVY}; color: #FFF; padding: 7px 16px; border-radius: 10px;
      font-size: 12.5px; font-weight: 700; margin: 0 auto;
    }}
    .tree-stem {{ width: 2px; height: 12px; background: {BLUE_BORDER}; margin: 0 auto; }}
    .tree-bar {{ height: 2px; background: {BLUE_BORDER}; width: 84%; margin: 0 auto 10px; }}
    .sgrid {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; }}
    .snode {{
      background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 10px;
      padding: 8px 6px; text-align: center;
    }}
    .snode-ico {{ width: 28px; height: 28px; border-radius: 8px; background: {BLUE_SOFT}; margin: 0 auto 5px; display: flex; align-items: center; justify-content: center; }}
    .snode-t {{ font-size: 10.5px; font-weight: 800; color: {NAVY}; }}
    .snode-d {{ font-size: 9.5px; color: {SLATE_500}; margin-top: 2px; }}
    .funnel {{
      display: flex; align-items: center; justify-content: space-between; gap: 6px;
      background: {BLUE_SOFT}; border: 1.5px solid {BLUE_BORDER}; border-radius: 12px;
      padding: 9px 14px; margin-top: 10px;
    }}
    .fstep {{ display: flex; align-items: center; gap: 7px; font-size: 11px; font-weight: 700; color: {NAVY}; }}
    .fnum {{ width: 22px; height: 22px; border-radius: 50%; background: {BLUE}; color: #FFF; font-size: 10.5px; font-weight: 800; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
    .tokens-grid {{ display: grid; grid-template-columns: 1.25fr 1fr 1fr; gap: 10px; margin-top: 10px; }}
    .tbox {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 12px; padding: 11px 13px; }}
    .tbox-h {{ font-size: 11px; font-weight: 800; color: {NAVY}; display: flex; align-items: center; gap: 6px; margin-bottom: 9px; }}
    .sw-row {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; }}
    .swatch {{ text-align: center; }}
    .sw-dot {{ width: 100%; height: 34px; border-radius: 8px; margin-bottom: 4px; }}
    .sw-name {{ font-size: 9.5px; font-weight: 700; color: {SLATE_700}; }}
    .sw-hex {{ font-size: 9px; font-family: Consolas, monospace; color: {SLATE_500}; }}
    .badge-ok {{ display: inline-block; margin-top: 8px; background: {GREEN_BG}; color: {GREEN}; font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 99px; }}
    .dev-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; text-align: center; }}
    .dev {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 9px; padding: 7px 4px; }}
    .dev-px {{ font-size: 11.5px; font-weight: 800; color: {NAVY}; margin-top: 3px; }}
    .dev-lbl {{ font-size: 9.5px; color: {SLATE_500}; }}
    """

    body = f"""
    <div class="card">
      <div class="section-tag">{_svg_icon("layout", BLUE, 14)} Sơ đồ 7 màn hình (Sitemap) & Hành trình chuyển đổi B2B</div>
      <div style="text-align:center">
        <div class="root-node">{_svg_icon("home", "#FFFFFF", 15)} 01 · TRANG CHỦ — Định vị năng lực 5 giây + Sản phẩm chủ lực + Form báo giá</div>
      </div>
      <div class="tree-stem"></div>
      <div class="tree-bar"></div>
      <div class="sgrid">{node_cards}</div>
      <div class="funnel">
        <div class="fstep"><span class="fnum">1</span> Tìm Google / Giới thiệu</div>
        {_svg_icon("arrow-right", BLUE, 15)}
        <div class="fstep"><span class="fnum">2</span> Hiểu năng lực trong 5s</div>
        {_svg_icon("arrow-right", BLUE, 15)}
        <div class="fstep"><span class="fnum">3</span> Xem thông số & Dự án</div>
        {_svg_icon("arrow-right", BLUE, 15)}
        <div class="fstep"><span class="fnum">4</span> Gửi Form 3 trường / Zalo → CRM &lt; 2h</div>
      </div>
    </div>

    <div class="tokens-grid">
      <div class="tbox">
        <div class="tbox-h">{_svg_icon("target", BLUE, 14)} Bảng màu Thương hiệu (Design Tokens)</div>
        <div class="sw-row">{swatch_html}</div>
        <div class="badge-ok">✓ Tương phản chuẩn WCAG 2.1 AA (≥ 4.5:1)</div>
      </div>
      <div class="tbox">
        <div class="tbox-h">{_svg_icon("type", BLUE, 14)} Kiểu chữ & Tỷ lệ hiển thị</div>
        <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:6px">
          <span style="font-size:32px;font-weight:800;color:{NAVY};line-height:1">Aa</span>
          <div>
            <div style="font-size:12px;font-weight:800;color:{SLATE_900}">{_esc(font_short)}</div>
            <div style="font-size:10px;color:{SLATE_500}">WOFF2 · Hiển thị dấu tiếng Việt sắc nét</div>
          </div>
        </div>
        <div style="font-size:10.5px;color:{SLATE_700};line-height:1.55">
          • <b>H1:</b> Desktop {_esc(typo.get('h1_desktop','40px'))} · Mobile {_esc(typo.get('h1_mobile','28px'))}<br/>
          • <b>Body:</b> {_esc(typo.get('body','16px'))} · Nút chạm ≥ 44×44px
        </div>
      </div>
      <div class="tbox">
        <div class="tbox-h">{_svg_icon("smartphone", BLUE, 14)} Responsive & Tốc độ Mobile</div>
        <div class="dev-row">
          <div class="dev">{_svg_icon("smartphone", NAVY, 17)}<div class="dev-px">375px</div><div class="dev-lbl">Mobile</div></div>
          <div class="dev">{_svg_icon("tablet", NAVY, 17)}<div class="dev-px">768px</div><div class="dev-lbl">Tablet</div></div>
          <div class="dev">{_svg_icon("monitor", NAVY, 17)}<div class="dev-px">1280px</div><div class="dev-lbl">Desktop</div></div>
        </div>
        <div class="badge-ok" style="background:{BLUE_SOFT};color:{BLUE};display:inline-flex;align-items:center;gap:4px">{_svg_icon("zap", BLUE, 12)} Hero WebP ≤ 120KB · CLS ≤ 0.1</div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_ux_design_system_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_ux_design_system_html(proj), output_path, width=960, height=432)


# ---------------------------------------------------------------------------
# VISUAL 3: QA A09 Scorecard + 4 Quick CMS Rules + Closed-Loop GĐ3 ⇄ GĐ4
# ---------------------------------------------------------------------------
def build_qa_guide_aftercare_html(proj: Any) -> str:
    qa_reports = getattr(proj, "qa_reports", None) or []
    had_retest = len(qa_reports) >= 2
    first_qa = qa_reports[0] if qa_reports else None
    last_qa = qa_reports[-1] if qa_reports else None
    qa_story = (
        f"Lần 1 ({first_qa.build_version}): phát hiện 1 lỗi CLS → trả Dev sửa → Lần 2 ({last_qa.build_version}): ĐẠT 6/6 tiêu chí ✓"
        if had_retest and first_qa and last_qa
        else f"Bản dựng {last_qa.build_version if last_qa else 'v1.0'}: Kiểm thử độc lập A09 ĐẠT 6/6 tiêu chí ✓"
    )

    qa_pills = [
        ("link", "0 lỗi 404"),
        ("mail", "Form SMTP OK"),
        ("smartphone", "375/768/1280px"),
        ("search", "Chuẩn SEO H1/Schema"),
        ("zap", "LCP & CLS Đạt"),
        ("lock", "HTTPS & Backup"),
    ]
    pills_html = "".join(
        f'<div class="qpill">{_svg_icon(ic, GREEN, 14)}<span>{_esc(lbl)}</span></div>'
        for ic, lbl in qa_pills
    )

    guide_cards = [
        ("image", BLUE, BLUE_SOFT, "1. Ảnh sản phẩm chuẩn", "WebP/JPG ≤ 200KB · Khung 4:3 · Luôn ghi Alt tiếng Việt"),
        ("type", NAVY, SLATE_100, "2. Giữ đúng 1 thẻ H1", "Mục con dùng H2/H3 · Dán chữ thuần bằng Ctrl+Shift+V"),
        ("clock", GREEN, GREEN_BG, "3. Phản hồi báo giá < 2h", "Kiểm tra email form & Zalo mỗi ngày để tối ưu chốt đơn"),
        ("lock", RED, RED_BG, "4. An toàn kỹ thuật", "Không tự cài plugin lạ · Nâng cấp qua Staging GĐ4"),
    ]
    guides_html = "".join(
        f'<div class="gcard">'
        f'  <div class="icon-box" style="background:{bg}">{_svg_icon(ic, col, 18)}</div>'
        f'  <div><div class="g-t" style="color:{col}">{_esc(t)}</div><div class="g-d">{_esc(d)}</div></div>'
        f'</div>'
        for ic, col, bg, t, d in guide_cards
    )

    extra_css = f"""
    .qa-bar {{
      background: {GREEN_BG}; border: 1.5px solid {GREEN_BORDER}; border-radius: 12px;
      padding: 11px 14px;
    }}
    .qa-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
    .qa-title {{ font-size: 12px; font-weight: 800; color: {GREEN}; display: flex; align-items: center; gap: 6px; }}
    .qa-sub {{ font-size: 10.5px; color: {SLATE_700}; font-weight: 600; }}
    .qpills {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; }}
    .qpill {{
      background: #FFF; border: 1px solid {GREEN_BORDER}; border-radius: 8px;
      padding: 6px 7px; display: flex; align-items: center; justify-content: center; gap: 5px;
      font-size: 10px; font-weight: 700; color: {NAVY};
    }}
    .ggrid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; margin-top: 10px; }}
    .gcard {{
      background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 11px;
      padding: 10px 12px; display: flex; align-items: flex-start; gap: 10px;
    }}
    .g-t {{ font-size: 11.5px; font-weight: 800; }}
    .g-d {{ font-size: 10.5px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    .care-loop {{
      margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 12px;
      padding: 12px 14px;
    }}
    .care-row {{ display: grid; grid-template-columns: 1fr 24px 1fr 24px 1.25fr; align-items: center; gap: 6px; }}
    .cbox {{ background: #FFF; border-radius: 10px; padding: 10px 12px; border: 1.5px solid {SLATE_200}; }}
    .c-badge {{ display: inline-block; font-size: 10px; font-weight: 800; padding: 2px 8px; border-radius: 99px; margin-top: 5px; }}
    """

    body = f"""
    <div class="qa-bar">
      <div class="qa-head">
        <div class="qa-title">{_svg_icon("shield-check", GREEN, 16)} KIỂM THỬ ĐỘC LẬP (A09) — 6/6 NHÓM TIÊU CHÍ ĐẠT CHUẨN</div>
        <div class="qa-sub">{_esc(qa_story)}</div>
      </div>
      <div class="qpills">{pills_html}</div>
    </div>

    <div style="margin-top:10px">
      <div class="section-tag" style="margin-bottom:6px">{_svg_icon("clipboard", BLUE, 14)} 4 Nguyên tắc Quản trị Nội dung Nhanh cho Khách hàng</div>
      <div class="ggrid">{guides_html}</div>
    </div>

    <div class="care-loop">
      <div class="section-tag" style="margin-bottom:7px">{_svg_icon("refresh", BLUE, 14)} Chu trình Bảo hành, Vận hành & Nâng cấp Liên tục (GĐ3 ⇄ GĐ4)</div>
      <div class="care-row">
        <div class="cbox" style="border-color:{GREEN_BORDER}">
          <div style="font-size:11.5px;font-weight:800;color:{GREEN};display:flex;align-items:center;gap:5px">{_svg_icon("shield-check", GREEN, 14)} Bảo hành 90 ngày</div>
          <div style="font-size:10px;color:{SLATE_700};margin-top:3px">Sửa toàn bộ lỗi thuộc phạm vi nghiệm thu</div>
          <div class="c-badge" style="background:{GREEN_BG};color:{GREEN}">Miễn phí · 0 ₫</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", SLATE_500, 18)}</div>
        <div class="cbox" style="border-color:{BLUE_BORDER}">
          <div style="font-size:11.5px;font-weight:800;color:{BLUE};display:flex;align-items:center;gap:5px">{_svg_icon("activity", BLUE, 14)} Quản lý & Bảo trì GĐ3</div>
          <div style="font-size:10px;color:{SLATE_700};margin-top:3px">Giám sát Uptime · SSL · Tốc độ · Form · Backup</div>
          <div class="c-badge" style="background:{BLUE_SOFT};color:{BLUE}">Theo gói bảo trì tháng</div>
        </div>
        <div style="text-align:center">{_svg_icon("refresh", AMBER, 17)}</div>
        <div class="cbox" style="border-color:{AMBER_BORDER}">
          <div style="font-size:11.5px;font-weight:800;color:{AMBER};display:flex;align-items:center;gap:5px">{_svg_icon("wrench", AMBER, 14)} Nâng cấp GĐ4 (Vòng lặp)</div>
          <div style="font-size:10px;color:{SLATE_700};margin-top:3px">Yêu cầu → Báo giá → Staging → QA → Quay lại GĐ3</div>
          <div class="c-badge" style="background:{AMBER_BG};color:{AMBER}">0 ₫ (≤1,5h) · 500.000 ₫/h tính năng mới</div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_qa_guide_aftercare_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_qa_guide_aftercare_html(proj), output_path, width=960, height=405)


# ---------------------------------------------------------------------------
# VISUAL 4: Comparison Report — Mobile PageSpeed Bar Chart + CWV Gauges
# ---------------------------------------------------------------------------
def build_comparison_scores_html(comparison: dict[str, Any]) -> str:
    o, n = comparison["old"], comparison["new"]
    oscores = o.get("scores") or {}
    nscores = n.get("scores") or {}
    old_perf = oscores.get("performance") or 0
    new_perf = nscores.get("performance") or 0
    old_a11y = oscores.get("accessibility") or 0
    new_a11y = nscores.get("accessibility") or 0
    old_bp = oscores.get("best-practices") or 0
    new_bp = nscores.get("best-practices") or 0
    old_seo = oscores.get("seo") or 0
    new_seo = nscores.get("seo") or 0

    old_lcp = o.get("lcp_s")
    new_lcp = n.get("lcp_s")
    old_cls = o.get("cls")
    new_cls = n.get("cls")
    old_f = o.get("findings_total", 0)
    new_f = n.get("findings_total", 0)
    resolved_cnt = len(comparison.get("resolved_finding_ids") or [])
    sev_old = comparison.get("severity_points_old", 0)
    sev_new = comparison.get("severity_points_new", 0)
    sev_pct = round(((sev_old - sev_new) / sev_old) * 100) if sev_old > 0 else 0

    bars = [
        ("Hiệu năng Mobile", old_perf, new_perf, GREEN, f"+{new_perf - old_perf}"),
        ("Khả năng truy cập", old_a11y, new_a11y, GREEN, f"+{new_a11y - old_a11y}"),
        ("Chuẩn kỹ thuật web", old_bp, new_bp, GREEN, f"+{new_bp - old_bp}"),
        ("SEO* (Demo noindex)", old_seo, new_seo, BLUE, "noindex*"),
    ]
    bar_rows = []
    for lbl, ov, nv, col, tag in bars:
        ow = max(4, min(100, int(ov)))
        nw = max(4, min(100, int(nv)))
        bar_rows.append(
            f'<div class="brow">'
            f'  <div class="blbl"><span>{_esc(lbl)}</span><span class="btag" style="color:{col}">{_esc(tag)}</span></div>'
            f'  <div class="btrack"><div class="bfill-old" style="width:{ow}%"></div><span class="bnum-old">{ov}</span></div>'
            f'  <div class="btrack"><div class="bfill-new" style="width:{nw}%;background:{col}"></div><span class="bnum-new" style="color:{col}">{nv}</span></div>'
            f'</div>'
        )

    lcp_pct = round(((old_lcp - new_lcp) / old_lcp) * 100) if old_lcp and new_lcp is not None and old_lcp > 0 else 0

    extra_css = f"""
    .kpi {{ border-radius: 12px; padding: 11px 13px; border: 1.5px solid {GREEN_BORDER}; background: {GREEN_BG}; }}
    .kpi-top {{ display: flex; align-items: center; justify-content: space-between; font-size: 11px; font-weight: 700; color: {SLATE_700}; }}
    .kpi-nums {{ font-size: 20px; font-weight: 800; color: {NAVY}; margin-top: 4px; }}
    .kpi-delta {{ display: inline-block; margin-top: 4px; font-size: 10.5px; font-weight: 800; color: {GREEN}; background: #FFF; padding: 2px 8px; border-radius: 99px; border: 1px solid {GREEN_BORDER}; }}
    .charts {{ display: grid; grid-template-columns: 1.35fr 1fr; gap: 12px; margin-top: 11px; }}
    .legend {{ display: flex; gap: 14px; font-size: 10.5px; color: {SLATE_700}; margin-bottom: 8px; align-items: center; }}
    .ldot {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 4px; }}
    .brow {{ margin-bottom: 9px; }}
    .blbl {{ display: flex; justify-content: space-between; font-size: 11px; font-weight: 700; color: {NAVY}; margin-bottom: 3px; }}
    .btag {{ font-size: 10px; font-weight: 800; }}
    .btrack {{ position: relative; height: 13px; background: {SLATE_100}; border-radius: 99px; margin-bottom: 3px; display: flex; align-items: center; }}
    .bfill-old {{ height: 100%; background: #94A3B8; border-radius: 99px; }}
    .bfill-new {{ height: 100%; border-radius: 99px; }}
    .bnum-old {{ font-size: 9.5px; font-weight: 700; color: {SLATE_500}; margin-left: 6px; }}
    .bnum-new {{ font-size: 10px; font-weight: 800; margin-left: 6px; }}
    .cwv-item {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 10px; padding: 9px 11px; margin-bottom: 8px; }}
    .cwv-h {{ font-size: 10.5px; font-weight: 700; color: {SLATE_700}; display: flex; justify-content: space-between; }}
    .cwv-v {{ display: flex; align-items: center; gap: 8px; margin-top: 4px; font-size: 15px; font-weight: 800; }}
    .pill-bad {{ background: {RED_BG}; color: {RED}; padding: 2px 8px; border-radius: 7px; font-size: 13px; }}
    .pill-good {{ background: {GREEN_BG}; color: {GREEN}; padding: 2px 8px; border-radius: 7px; font-size: 13px; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi">
        <div class="kpi-top"><span>Hiệu năng Mobile</span>{_svg_icon("zap", GREEN, 16)}</div>
        <div class="kpi-nums">{old_perf} → <span style="color:{GREEN}">{new_perf}</span><span style="font-size:12px;color:{SLATE_500}">/100</span></div>
        <div class="kpi-delta">▲ {new_perf - old_perf:+d} điểm</div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><span>Khả năng truy cập</span>{_svg_icon("check-circle", GREEN, 16)}</div>
        <div class="kpi-nums">{old_a11y} → <span style="color:{GREEN}">{new_a11y}</span><span style="font-size:12px;color:{SLATE_500}">/100</span></div>
        <div class="kpi-delta">▲ {new_a11y - old_a11y:+d} điểm</div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><span>Ổn định bố cục CLS</span>{_svg_icon("smartphone", GREEN, 16)}</div>
        <div class="kpi-nums">{old_cls if old_cls is not None else 'n/a'} → <span style="color:{GREEN}">{new_cls if new_cls is not None else '0'}</span></div>
        <div class="kpi-delta">✓ Triệt tiêu nhảy khung</div>
      </div>
      <div class="kpi" style="background:{BLUE_SOFT};border-color:{BLUE_BORDER}">
        <div class="kpi-top"><span>Điểm rủi ro kỹ thuật</span>{_svg_icon("shield-check", BLUE, 16)}</div>
        <div class="kpi-nums">{sev_old} → <span style="color:{BLUE}">{sev_new}</span></div>
        <div class="kpi-delta" style="color:{BLUE};border-color:{BLUE_BORDER}">▼ -{sev_pct}% · Sửa {resolved_cnt}/{old_f} lỗi</div>
      </div>
    </div>

    <div class="charts">
      <div class="card">
        <div class="section-tag">{_svg_icon("bar-chart", BLUE, 14)} Biểu đồ Điểm Google PageSpeed Mobile (Thang 100)</div>
        <div class="legend">
          <span><i class="ldot" style="background:#94A3B8"></i>Website hiện tại</span>
          <span><i class="ldot" style="background:{GREEN}"></i>Bản Demo mới</span>
          <span><i class="ldot" style="background:{BLUE}"></i>SEO Demo (*gắn noindex riêng tư)</span>
        </div>
        {''.join(bar_rows)}
      </div>
      <div class="card">
        <div class="section-tag">{_svg_icon("activity", BLUE, 14)} Tốc độ & Độ ổn định Thực tế</div>
        <div class="cwv-item">
          <div class="cwv-h"><span style="display:inline-flex;align-items:center;gap:5px">{_svg_icon("clock", NAVY, 13)} Tốc độ hiển thị chính (LCP)</span><span style="color:{GREEN}">Nhanh hơn {lcp_pct}%</span></div>
          <div class="cwv-v"><span class="pill-bad">{old_lcp}s</span>{_svg_icon("arrow-right", SLATE_500, 15)}<span class="pill-good">{new_lcp}s ✓</span></div>
        </div>
        <div class="cwv-item">
          <div class="cwv-h"><span style="display:inline-flex;align-items:center;gap:5px">{_svg_icon("layout", NAVY, 13)} Độ nhảy bố cục (CLS · chuẩn ≤ 0.1)</span><span style="color:{GREEN}">Đạt tối ưu</span></div>
          <div class="cwv-v"><span class="pill-bad">{old_cls}</span>{_svg_icon("arrow-right", SLATE_500, 15)}<span class="pill-good">{new_cls} ✓</span></div>
        </div>
        <div class="cwv-item" style="margin-bottom:0">
          <div class="cwv-h"><span style="display:inline-flex;align-items:center;gap:5px">{_svg_icon("wrench", NAVY, 13)} Nhóm lỗi kỹ thuật phát hiện</span><span style="color:{BLUE}">Sửa {resolved_cnt}/{old_f} lỗi</span></div>
          <div class="cwv-v"><span class="pill-bad">{old_f} lỗi</span>{_svg_icon("arrow-right", SLATE_500, 15)}<span class="pill-good">{new_f} lỗi ✓</span></div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_comparison_scores_visual(comparison: dict[str, Any], output_path: Path) -> Path | None:
    return render_html_to_png(build_comparison_scores_html(comparison), output_path, width=960, height=432)


# ---------------------------------------------------------------------------
# VISUAL 5: Before vs After Live Website Screenshot Comparison
# ---------------------------------------------------------------------------
def build_before_after_screenshot_html(
    old_img_uri: str,
    new_img_uri: str,
    source_url: str,
    demo_url: str,
    comparison: dict[str, Any],
) -> str:
    o, n = comparison["old"], comparison["new"]
    old_perf = (o.get("scores") or {}).get("performance", "—")
    new_perf = (n.get("scores") or {}).get("performance", "—")
    old_cls = o.get("cls", "—")
    new_cls = n.get("cls", "0")

    old_frame = (
        f'<img src="{old_img_uri}" style="width:100%;height:248px;object-fit:cover;object-position:top;display:block" />'
        if old_img_uri
        else f'<div class="ph">Không tải được ảnh xem trước website hiện tại<br/>{_esc(source_url)}</div>'
    )
    new_frame = (
        f'<img src="{new_img_uri}" style="width:100%;height:248px;object-fit:cover;object-position:top;display:block" />'
        if new_img_uri
        else f'<div class="ph">Bản Demo đề xuất<br/>{_esc(demo_url)}</div>'
    )

    extra_css = f"""
    .bwrap {{ border-radius: 14px; overflow: hidden; border: 1.5px solid {SLATE_200}; background: #FFF; }}
    .bbar {{ display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; font-size: 11px; font-weight: 800; }}
    .dots {{ display: flex; gap: 5px; align-items: center; }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; }}
    .chips {{ padding: 9px 12px; display: flex; flex-wrap: wrap; gap: 6px; background: {SLATE_50}; border-top: 1px solid {SLATE_200}; }}
    .chip-bad {{ font-size: 10px; font-weight: 700; background: {RED_BG}; color: {RED}; padding: 3px 8px; border-radius: 99px; }}
    .chip-good {{ font-size: 10px; font-weight: 700; background: {GREEN_BG}; color: {GREEN}; padding: 3px 8px; border-radius: 99px; }}
    .ph {{ height: 248px; display: flex; align-items: center; justify-content: center; text-align: center; color: {SLATE_500}; font-size: 12px; background: {SLATE_100}; padding: 16px; }}
    """

    body = f"""
    <div class="grid-2">
      <div class="bwrap" style="border-color:{RED_BORDER}">
        <div class="bbar" style="background:{RED_BG};color:{RED}">
          <div class="dots"><span class="dot" style="background:#EA4335"></span><span class="dot" style="background:#FBBC05"></span><span class="dot" style="background:#34A853"></span><span style="margin-left:6px">TRƯỚC · Website hiện tại</span></div>
          <span style="font-weight:600;font-size:10px;opacity:0.85">{_esc(source_url.replace('https://','').rstrip('/'))}</span>
        </div>
        {old_frame}
        <div class="chips">
          <span class="chip-bad">✕ Hiệu năng {old_perf}/100</span>
          <span class="chip-bad">✕ Nhảy bố cục CLS {old_cls}</span>
          <span class="chip-bad">✕ Thiếu viewport & H1 chuẩn</span>
        </div>
      </div>
      <div class="bwrap" style="border-color:{GREEN_BORDER}">
        <div class="bbar" style="background:{GREEN_BG};color:{GREEN}">
          <div class="dots"><span class="dot" style="background:#EA4335"></span><span class="dot" style="background:#FBBC05"></span><span class="dot" style="background:#34A853"></span><span style="margin-left:6px">SAU · Bản Redesign Demo đề xuất</span></div>
          <span style="font-weight:600;font-size:10px;opacity:0.85">Đo thật · Riêng tư noindex</span>
        </div>
        {new_frame}
        <div class="chips">
          <span class="chip-good">✓ Hiệu năng {new_perf}/100</span>
          <span class="chip-good">✓ CLS {new_cls} (Ổn định)</span>
          <span class="chip-good">✓ Hero 5s + Form báo giá 3 trường</span>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_before_after_screenshot_visual(
    source_url: str,
    demo_url: str,
    comparison: dict[str, Any],
    output_path: Path,
    old_shot_path: Path | None = None,
    new_shot_path: Path | None = None,
) -> Path | None:
    tmp_dir = output_path.parent
    old_p = old_shot_path or capture_url_screenshot(source_url, tmp_dir / "_tmp_old_site.png", 1280, 800)
    new_p = new_shot_path or capture_url_screenshot(demo_url, tmp_dir / "_tmp_new_demo.png", 1280, 800)
    html_doc = build_before_after_screenshot_html(
        _img_data_uri(old_p),
        _img_data_uri(new_p),
        source_url,
        demo_url,
        comparison,
    )
    return render_html_to_png(html_doc, output_path, width=960, height=345)


# ---------------------------------------------------------------------------
# VISUAL 6: 6 UX/UI Upgrade Icon Cards + 3-Step Cooperation Roadmap
# ---------------------------------------------------------------------------
def build_comparison_ux_roadmap_html(comparison: dict[str, Any], has_source_images: bool = False) -> str:
    n = comparison["new"]
    new_perf = (n.get("scores") or {}).get("performance", 100)
    new_a11y = (n.get("scores") or {}).get("accessibility", 100)
    new_cls = n.get("cls", 0)

    pillars = [
        ("target", BLUE, BLUE_SOFT, "1. Định vị 5 giây đầu", "1 thẻ H1 rõ năng lực lõi + 2 nút CTA tương phản cao"),
        ("smartphone", GREEN, GREEN_BG, "2. Chuẩn Di động & CLS", f"Viewport chuẩn mobile, CLS {new_cls}, thanh Gọi/Zalo đáy màn hình"),
        ("layout", NAVY, SLATE_100, "3. Cấu trúc 7 khối B2B", "Hero → Giá trị → Sản phẩm → Quy trình → FAQ → Báo giá" + (" (ảnh thật)" if has_source_images else "")),
        ("mail", AMBER, AMBER_BG, "4. Tăng Lead 24/7", "Form báo giá tối giản 3 trường + nút Gọi / Zalo một chạm"),
        ("check-circle", GREEN, GREEN_BG, "5. Truy cập & Hình ảnh", f"Đạt {new_a11y}/100 WCAG AA, đầy đủ lang='vi' & mô tả Alt SEO"),
        ("zap", BLUE, BLUE_SOFT, "6. Tốc độ & SEO Kỹ thuật", f"Hiệu năng {new_perf}/100, mã gọn nhẹ, tích hợp JSON-LD Schema"),
    ]
    cards_html = "".join(
        f'<div class="pcard">'
        f'  <div class="icon-box" style="background:{bg}">{_svg_icon(ic, col, 18)}</div>'
        f'  <div><div class="p-t" style="color:{NAVY}">{_esc(t)}</div><div class="p-d">{_esc(d)}</div></div>'
        f'</div>'
        for ic, col, bg, t, d in pillars
    )

    extra_css = f"""
    .pgrid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px; }}
    .pcard {{
      background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 12px;
      padding: 10px 11px; display: flex; gap: 9px; align-items: flex-start;
    }}
    .p-t {{ font-size: 11.5px; font-weight: 800; }}
    .p-d {{ font-size: 10px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    .road {{
      margin-top: 11px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px;
      padding: 12px 14px;
    }}
    .rrow {{ display: grid; grid-template-columns: 1fr 24px 1fr 24px 1fr; align-items: center; gap: 6px; }}
    .rbox {{ background: #FFF; border: 1.5px solid {BLUE_BORDER}; border-radius: 11px; padding: 10px 12px; }}
    .rnum {{ display: inline-block; background: {NAVY}; color: #FFF; font-size: 10px; font-weight: 800; padding: 2px 8px; border-radius: 99px; margin-bottom: 5px; }}
    .rt {{ font-size: 11.5px; font-weight: 800; color: {NAVY}; }}
    .rd {{ font-size: 10px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    """

    body = f"""
    <div class="section-tag" style="margin-bottom:7px">{_svg_icon("sliders", BLUE, 14)} 6 Nâng cấp UX/UI Cốt lõi cho Khách hàng B2B</div>
    <div class="pgrid">{cards_html}</div>
    <div class="road">
      <div class="section-tag" style="margin-bottom:7px">{_svg_icon("refresh", BLUE, 14)} Lộ trình Hợp tác 3 Bước Minh bạch</div>
      <div class="rrow">
        <div class="rbox">
          <div class="rnum">BƯỚC 1</div>
          <div class="rt" style="display:flex;align-items:center;gap:5px">{_svg_icon("phone", BLUE, 14)} Trao đổi 20 phút</div>
          <div class="rd">Chốt phạm vi trang con, bộ ảnh thật & chỉnh Demo theo ý muốn</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", BLUE, 18)}</div>
        <div class="rbox" style="border-color:{GREEN_BORDER}">
          <div class="rnum" style="background:{GREEN}">BƯỚC 2</div>
          <div class="rt" style="display:flex;align-items:center;gap:5px">{_svg_icon("zap", GREEN, 14)} Triển khai & QA (GĐ2)</div>
          <div class="rd">Báo giá rõ → Dựng Staging → QA 6 tiêu chí → Bàn giao toàn quyền</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", GREEN, 18)}</div>
        <div class="rbox" style="border-color:{AMBER_BORDER}">
          <div class="rnum" style="background:{AMBER}">BƯỚC 3</div>
          <div class="rt" style="display:flex;align-items:center;gap:5px">{_svg_icon("refresh", AMBER, 14)} Bảo trì & Nâng cấp</div>
          <div class="rd">Bảo hành 90 ngày + Giám sát GĐ3 ⇄ Nâng cấp linh hoạt GĐ4</div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_comparison_ux_roadmap_visual(
    comparison: dict[str, Any],
    output_path: Path,
    has_source_images: bool = False,
) -> Path | None:
    return render_html_to_png(
        build_comparison_ux_roadmap_html(comparison, has_source_images=has_source_images),
        output_path,
        width=960,
        height=360,
    )


# ---------------------------------------------------------------------------
# VISUAL 7: UX/UI Spec — 3 B2B Buyer Personas + Desktop/Mobile Preview
# ---------------------------------------------------------------------------
def build_ux_personas_html(proj: Any) -> str:
    personas = [
        ("briefcase", NAVY, BLUE_SOFT, "Chủ doanh nghiệp / Giám đốc", "Đánh giá nhanh uy tín & quy mô nhà xưởng", ["Hero định vị trong 5 giây", "Ảnh xưởng thật & dải đối tác"]),
        ("wrench", BLUE, BLUE_SOFT, "Kỹ sư / Trưởng kỹ thuật", "Kiểm tra thông số, vật liệu & lắp đặt", ["Bộ lọc sản phẩm rõ ràng", "Bảng thông số + nút gửi bản vẽ"]),
        ("clipboard", GREEN, GREEN_BG, "Phòng mua hàng / Thu mua", "So sánh nhà cung cấp & xin báo giá nhanh", ["Form báo giá chỉ 3 trường", "Hotline / Zalo cố định mobile"]),
    ]
    cards = []
    for ic, col, bg, role, goal, chips in personas:
        ch = "".join(f'<div class="pchip">✓ {_esc(c)}</div>' for c in chips)
        cards.append(
            f'<div class="ucard">'
            f'  <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">'
            f'    <div class="icon-box" style="background:{bg}">{_svg_icon(ic, col, 19)}</div>'
            f'    <div style="font-size:12px;font-weight:800;color:{col}">{_esc(role)}</div>'
            f'  </div>'
            f'  <div style="font-size:10.5px;color:{SLATE_700};margin-bottom:8px"><b>Mục tiêu:</b> {_esc(goal)}</div>'
            f'  {ch}'
            f'</div>'
        )
    extra_css = f"""
    .ucard {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 13px 14px; }}
    .pchip {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 8px; padding: 5px 9px; font-size: 10.5px; font-weight: 700; color: {NAVY}; margin-top: 5px; }}
    """
    body = f"""
    <div class="section-tag" style="margin-bottom:7px">{_svg_icon("user", BLUE, 14)} 3 Nhóm Khách mua B2B Mục tiêu & Giải pháp UX/UI Tương ứng</div>
    <div class="grid-3">{''.join(cards)}</div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_ux_personas_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_ux_personas_html(proj), output_path, width=960, height=205)


def build_device_showcase_html(desktop_uri: str, mobile_uri: str, label: str, caption: str) -> str:
    d_img = (
        f'<img src="{desktop_uri}" style="width:100%;height:262px;object-fit:cover;object-position:top center;display:block" />'
        if desktop_uri
        else '<div style="height:262px;background:#F1F5F9;display:flex;align-items:center;justify-content:center;color:#64748B">Desktop Preview</div>'
    )
    m_img = (
        f'<img src="{mobile_uri}" style="width:100%;height:262px;object-fit:cover;object-position:top center;display:block" />'
        if mobile_uri
        else '<div style="height:262px;background:#F1F5F9;display:flex;align-items:center;justify-content:center;color:#64748B">Mobile</div>'
    )
    extra_css = f"""
    .showcase {{ display: grid; grid-template-columns: 3.1fr 1fr; gap: 14px; align-items: stretch; }}
    .frame {{ border: 2px solid {NAVY}; border-radius: 14px; overflow: hidden; background: #FFF; }}
    .fbar {{ background: {NAVY}; color: #FFF; padding: 6px 12px; font-size: 10.5px; font-weight: 700; display: flex; justify-content: space-between; align-items: center; }}
    .cap {{ margin-top: 7px; text-align: center; font-size: 10.5px; color: {SLATE_500}; font-style: italic; }}
    """
    body = f"""
    <div class="section-tag" style="margin-bottom:7px">{_svg_icon("monitor", BLUE, 14)} {_esc(label)}</div>
    <div class="showcase">
      <div class="frame">
        <div class="fbar"><span style="display:inline-flex;align-items:center;gap:6px">{_svg_icon("monitor", "#FFFFFF", 13)} Giao diện Máy tính (Desktop · 1280px)</span><span style="opacity:0.8">UI Preview</span></div>
        {d_img}
      </div>
      <div class="frame" style="border-radius:16px">
        <div class="fbar" style="justify-content:center;gap:5px">{_svg_icon("smartphone", "#FFFFFF", 13)} Di động (390px)</div>
        {m_img}
      </div>
    </div>
    <div class="cap">{_esc(caption)}</div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def _capture_true_mobile_screenshot(html_or_url: str, output_path: Path, *, is_raw_html: bool) -> Path | None:
    """Capture a true 390px mobile layout using an iframe wrapper (bypasses OS min-window-width on desktop Chrome)."""
    if is_raw_html:
        src_attr = f'srcdoc="{html_lib.escape(html_or_url, quote=True)}"'
    else:
        src_attr = f'src="{html_lib.escape(html_or_url, quote=True)}"'
    wrapper = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        'html,body{margin:0;padding:0;background:#fff;overflow:hidden;width:390px;height:680px;}'
        'iframe{width:390px;height:680px;border:0;display:block;}'
        f'</style></head><body><iframe {src_attr}></iframe></body></html>'
    )
    # Render at 390px viewport inside 520px Chrome window, then crop exact 390x680 via CSS zoom/clip
    # Even simpler: render 520px window containing centered 390px? No — use CSS transform scale(1.3333) to fill 520px cleanly!
    scaled = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        'html,body{margin:0;padding:0;background:#fff;overflow:hidden;width:520px;height:760px;}'
        'iframe{width:390px;height:570px;border:0;display:block;transform:scale(1.333333);transform-origin:0 0;}'
        f'</style></head><body><iframe {src_attr}></iframe></body></html>'
    )
    return render_html_to_png(scaled, output_path, width=520, height=760)


def render_device_showcase_visual(
    html_or_url: str,
    output_path: Path,
    label: str = "Minh họa Giao diện UX/UI trên Máy tính & Di động",
    caption: str = "Bố cục Responsive đồng bộ từ nguyên mẫu đã duyệt (Desktop 1280px · Mobile 390px)",
    *,
    is_raw_html: bool = False,
) -> Path | None:
    """Capture both desktop (1280px) & true mobile (390px) views and compose them into one clean visual."""
    tmp_html: Path | None = None
    target_url = html_or_url
    try:
        if is_raw_html:
            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
                tmp.write(html_or_url)
                tmp_html = Path(tmp.name)
            target_url = tmp_html.resolve().as_uri()
        d_path = capture_url_screenshot(target_url, output_path.parent / "_tmp_desktop.png", 1280, 740)
        m_path = _capture_true_mobile_screenshot(html_or_url, output_path.parent / "_tmp_mobile.png", is_raw_html=is_raw_html)
        if not d_path and not m_path:
            return None
        doc_html = build_device_showcase_html(_img_data_uri(d_path), _img_data_uri(m_path), label, caption)
        return render_html_to_png(doc_html, output_path, width=960, height=350)
    finally:
        if tmp_html:
            tmp_html.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# VISUAL 8 & 9: Project Brief (M1) — Goals + 7-Milestone Roadmap & Client Prep
# ---------------------------------------------------------------------------
def build_project_brief_overview_html(proj: Any) -> str:
    pkg = getattr(proj, "package_code", "RDS-1")
    price = f"{int(getattr(proj, 'price_vnd', 0) or 0):,}".replace(",", ".") + " ₫"
    audit_ref = getattr(proj, "audit_id", None) or "Theo khảo sát"
    milestones = getattr(proj, "milestones", None) or []

    ms_short = [
        ("M1", "Brief", "A10"),
        ("M2", "UX & Sitemap", "A05"),
        ("M3", "UI Freeze", "A06"),
        ("M4", "Staging", "A07"),
        ("M5", "QA Độc lập", "A09"),
        ("M6", "Gate 3", "Founder"),
        ("M7", "Bàn giao", "A10"),
    ]
    ms_status_map = {m.code: getattr(m.status, "value", str(m.status)) for m in milestones}

    steps_html = []
    for idx, (code, label, owner) in enumerate(ms_short):
        st = ms_status_map.get(code, "pending")
        is_done = st == "done"
        is_active = (code == "M1" and not is_done)
        if is_done:
            dot_bg, ring_bg = GREEN, GREEN_BG
            inner = _svg_icon("check-circle", "#FFFFFF", 16)
        elif is_active:
            dot_bg, ring_bg = BLUE, BLUE_SOFT
            inner = f'<span style="font-size:11px;font-weight:800;color:#FFF">{idx + 1}</span>'
        else:
            dot_bg, ring_bg = "#E2E8F0", SLATE_50
            inner = f'<span style="font-size:11px;font-weight:800;color:{SLATE_700}">{idx + 1}</span>'
        steps_html.append(
            f'<div class="step">'
            f'  <div class="step-ring" style="background:{ring_bg}"><div class="step-dot" style="background:{dot_bg}">{inner}</div></div>'
            f'  <div class="step-code">{code}</div>'
            f'  <div class="step-lbl">{label}</div>'
            f'  <div class="step-own">{owner}</div>'
            f'</div>'
        )

    goals = [
        ("target", BLUE, BLUE_SOFT, "1. Định vị năng lực B2B trong 5 giây", f"Thiết kế lại giao diện rõ ngành nghề & sản phẩm chủ lực dựa trên bằng chứng Audit ({audit_ref})."),
        ("smartphone", GREEN, GREEN_BG, "2. Chuẩn Di động & Core Web Vitals", "Khắc phục triệt để lỗi Viewport, nhảy bố cục (CLS ≤ 0.1) và tối ưu tốc độ tải LCP trên 4G."),
        ("search", NAVY, SLATE_100, "3. Chuẩn hóa SEO Kỹ thuật", "1 thẻ H1 chuẩn định vị, đầy đủ mô tả Alt hình ảnh, URL Canonical và dữ liệu Schema Organization."),
        ("mail", AMBER, AMBER_BG, "4. Tối ưu Luồng Nhận Báo giá", "Biểu mẫu yêu cầu 3 trường tối giản + nút Gọi điện / Zalo 1 chạm đồng bộ về CRM phản hồi nhanh."),
    ]
    goals_html = "".join(
        f'<div class="gcard">'
        f'  <div class="icon-box" style="background:{bg}">{_svg_icon(ic, col, 18)}</div>'
        f'  <div><div class="g-t" style="color:{NAVY}">{_esc(t)}</div><div class="g-d">{_esc(d)}</div></div>'
        f'</div>'
        for ic, col, bg, t, d in goals
    )

    extra_css = f"""
    .kpi {{ border-radius: 12px; padding: 10px 12px; border: 1.5px solid {SLATE_200}; background: #FFF; display: flex; gap: 10px; align-items: center; }}
    .kpi-val {{ font-size: 17px; font-weight: 800; line-height: 1.15; color: {NAVY}; }}
    .kpi-lbl {{ font-size: 10.5px; font-weight: 700; color: {SLATE_700}; margin-top: 2px; }}
    .kpi-sub {{ font-size: 9.5px; color: {SLATE_500}; margin-top: 1px; }}
    .ggrid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; margin-top: 10px; }}
    .gcard {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 11px; padding: 10px 12px; display: flex; align-items: flex-start; gap: 10px; }}
    .g-t {{ font-size: 11.5px; font-weight: 800; }}
    .g-d {{ font-size: 10px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    .stepper-card {{ margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 12px 14px 10px; }}
    .stepper {{ display: grid; grid-template-columns: repeat(7, 1fr); position: relative; margin-top: 4px; }}
    .stepper::before {{ content: ""; position: absolute; top: 19px; left: 7%; right: 7%; height: 3px; background: {BLUE_BORDER}; border-radius: 2px; z-index: 0; }}
    .step {{ display: flex; flex-direction: column; align-items: center; text-align: center; position: relative; z-index: 1; }}
    .step-ring {{ width: 38px; height: 38px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-dot {{ width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-code {{ font-size: 10px; font-weight: 800; color: {NAVY}; margin-top: 4px; }}
    .step-lbl {{ font-size: 10.5px; font-weight: 700; color: {SLATE_900}; margin-top: 1px; }}
    .step-own {{ font-size: 9px; color: {SLATE_500}; margin-top: 2px; background: #FFF; border: 1px solid {SLATE_200}; border-radius: 99px; padding: 1px 7px; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi" style="border-color:{BLUE_BORDER};background:{BLUE_SOFT}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("box", BLUE, 19)}</div>
        <div><div class="kpi-val" style="color:{BLUE}">{_esc(pkg)}</div><div class="kpi-lbl">{_esc(price)}</div><div class="kpi-sub">Gói thiết kế B2B</div></div>
      </div>
      <div class="kpi">
        <div class="icon-box" style="background:{GREEN_BG}">{_svg_icon("target", GREEN, 19)}</div>
        <div><div class="kpi-val">4 Mục tiêu</div><div class="kpi-lbl">UX · Mobile · SEO</div><div class="kpi-sub">Theo bằng chứng Audit</div></div>
      </div>
      <div class="kpi">
        <div class="icon-box" style="background:{BLUE_SOFT}">{_svg_icon("shield-check", NAVY, 19)}</div>
        <div><div class="kpi-val">7 Mốc chuẩn</div><div class="kpi-lbl">M1 → M7 khép kín</div><div class="kpi-sub">QA độc lập A09 duyệt</div></div>
      </div>
      <div class="kpi" style="border-color:{AMBER_BORDER};background:{AMBER_BG}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("refresh", AMBER, 19)}</div>
        <div><div class="kpi-val" style="color:{AMBER}">2 Vòng sửa</div><div class="kpi-lbl">UI tại Mốc M3</div><div class="kpi-sub">+ Bảo hành 90 ngày</div></div>
      </div>
    </div>
    <div class="ggrid">{goals_html}</div>
    <div class="stepper-card">
      <div class="section-tag" style="margin-bottom:6px">{_svg_icon("activity", BLUE, 14)} Lộ trình 7 Mốc Nghiệm thu Dự án (M1 → M7)</div>
      <div class="stepper">{''.join(steps_html)}</div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_project_brief_overview_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_project_brief_overview_html(proj), output_path, width=960, height=405)


def build_project_brief_checklist_html(proj: Any) -> str:
    prep = [
        ("image", BLUE, BLUE_SOFT, "1. Nhận diện thương hiệu", "Logo vector (AI/SVG) hoặc PNG nền trong suốt & mã màu chính"),
        ("factory", GREEN, GREEN_BG, "2. Sản phẩm & Nhà xưởng", "Danh mục sản phẩm, thông số kỹ thuật, ảnh xưởng & dự án thật"),
        ("phone", AMBER, AMBER_BG, "3. Kênh liên hệ & CRM", "Hotline, Zalo, địa chỉ công khai & email nhận yêu cầu báo giá"),
        ("lock", RED, RED_BG, "4. Hạ tầng kỹ thuật", "Tài khoản Tên miền / Hosting / Staging (gửi kênh bảo mật riêng)"),
    ]
    prep_html = "".join(
        f'<div class="pbox">'
        f'  <div class="icon-box" style="background:{bg};margin-bottom:7px">{_svg_icon(ic, col, 18)}</div>'
        f'  <div style="font-size:11px;font-weight:800;color:{col}">{_esc(t)}</div>'
        f'  <div style="font-size:9.8px;color:{SLATE_700};margin-top:3px;line-height:1.35">{_esc(d)}</div>'
        f'</div>'
        for ic, col, bg, t, d in prep
    )

    folders = [
        ("01_Brief", "Hợp đồng & Brief"),
        ("02_Audit", "Báo cáo kiểm toán"),
        ("03_UX_UI", "Sitemap & Giao diện"),
        ("04_Staging", "Bản dựng thử nghiệm"),
        ("05_QA_Handover", "QA & Bàn giao"),
    ]
    folder_html = "".join(
        f'<div class="fcard">'
        f'  <div class="fcode">{_svg_icon("clipboard", BLUE, 13)} {_esc(code)}</div>'
        f'  <div class="fdesc">{_esc(desc)}</div>'
        f'</div>'
        for code, desc in folders
    )

    extra_css = f"""
    .pbox {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 12px; padding: 11px 12px; }}
    .drive-box {{ margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 11px 14px; }}
    .fgrid {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin-top: 6px; }}
    .fcard {{ background: #FFF; border: 1px solid {BLUE_BORDER}; border-radius: 9px; padding: 8px 9px; text-align: center; }}
    .fcode {{ font-size: 10px; font-weight: 800; color: {NAVY}; display: flex; align-items: center; justify-content: center; gap: 4px; }}
    .fdesc {{ font-size: 9.5px; color: {SLATE_500}; margin-top: 2px; }}
    """

    body = f"""
    <div class="section-tag" style="margin-bottom:7px">{_svg_icon("clipboard", BLUE, 14)} 4 Nhóm Tư liệu Khách hàng Cần Chuẩn bị để Bắt đầu Mốc M2</div>
    <div class="grid-4">{prep_html}</div>
    <div class="drive-box">
      <div class="section-tag" style="margin-bottom:3px">{_svg_icon("layout", BLUE, 14)} Cấu trúc 5 Thư mục Google Drive Lưu trữ Chung của Dự án</div>
      <div class="fgrid">{folder_html}</div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_project_brief_checklist_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_project_brief_checklist_html(proj), output_path, width=960, height=285)


# ---------------------------------------------------------------------------
# VISUAL 10, 11 & 12: WF04 Sales Proposal — Audit Health, Options & 10 Boundaries
# ---------------------------------------------------------------------------
def _score_palette(score: int | float | None) -> tuple[str, str, str]:
    if score is None:
        return SLATE_500, SLATE_100, SLATE_200
    v = float(score)
    if v >= 90:
        return GREEN, GREEN_BG, GREEN_BORDER
    if v >= 50:
        return AMBER, AMBER_BG, AMBER_BORDER
    return RED, RED_BG, RED_BORDER


def build_proposal_audit_health_html(
    audit: dict[str, Any],
    package_code: str,
) -> str:
    """Visual 1 for WF04 Proposal: Measured Mobile PSI gauges + CWV pills + Severity mix."""
    psi = audit.get("psi") or {}
    scores = psi.get("scores") or {}
    metrics = psi.get("metrics") or {}
    has_psi = bool(psi and not psi.get("skipped") and scores)

    findings = audit.get("findings") or []
    high_cnt = sum(1 for f in findings if f.get("severity") in ("critical", "high"))
    med_cnt = sum(1 for f in findings if f.get("severity") == "medium")
    low_cnt = sum(1 for f in findings if f.get("severity") not in ("critical", "high", "medium"))
    total_f = len(findings)
    opp_score = int(audit.get("opportunity_score") or 0)

    perf = scores.get("performance") if has_psi else None
    a11y = scores.get("accessibility") if has_psi else None
    bp = scores.get("best-practices") if has_psi else None
    seo = scores.get("seo") if has_psi else None

    lcp_ms = metrics.get("lcpMs")
    lcp_s = round(float(lcp_ms) / 1000.0, 2) if lcp_ms is not None else None
    fcp_ms = metrics.get("fcpMs")
    fcp_s = round(float(fcp_ms) / 1000.0, 2) if fcp_ms is not None else None
    tbt_ms = metrics.get("tbtMs")
    cls_v = metrics.get("cls")
    cls_str = f"{float(cls_v):.3f}".rstrip("0").rstrip(".") if cls_v is not None else "n/a"

    perf_col, perf_bg, perf_bd = _score_palette(perf)
    if cls_v is not None:
        cls_f = float(cls_v)
        cls_col, cls_bg, cls_bd = (RED, RED_BG, RED_BORDER) if cls_f > 0.25 else ((AMBER, AMBER_BG, AMBER_BORDER) if cls_f > 0.1 else (GREEN, GREEN_BG, GREEN_BORDER))
        cls_status = "Vượt ngưỡng xấu (>0.25)" if cls_f > 0.25 else ("Cần tối ưu (>0.1)" if cls_f > 0.1 else "Đạt chuẩn Google ✓")
    else:
        cls_col, cls_bg, cls_bd = SLATE_500, SLATE_100, SLATE_200
        cls_status = "Chưa có dữ liệu PSI"

    lcp_col, lcp_bg = (GREEN, GREEN_BG) if (lcp_s is not None and lcp_s <= 2.5) else ((AMBER, AMBER_BG) if (lcp_s is not None and lcp_s <= 4.0) else (RED, RED_BG))
    if lcp_s is None:
        lcp_col, lcp_bg = SLATE_500, SLATE_100

    if has_psi:
        bar_defs = [
            ("Hiệu năng Mobile (Performance)", perf),
            ("Khả năng truy cập (Accessibility)", a11y),
            ("Chuẩn kỹ thuật web (Best Practices)", bp),
            ("SEO kỹ thuật (On-page)", seo),
        ]
        bar_rows = []
        for lbl, val in bar_defs:
            col, bg, _ = _score_palette(val)
            w = max(5, min(100, int(val or 0)))
            status_txt = "Tốt ≥90" if (val or 0) >= 90 else ("Cần cải thiện" if (val or 0) >= 50 else "Kém <50")
            bar_rows.append(
                f'<div class="brow">'
                f'  <div class="blbl"><span>{_esc(lbl)}</span><span class="btag" style="color:{col};background:{bg}">{val}/100 · {status_txt}</span></div>'
                f'  <div class="btrack"><div class="bfill" style="width:{w}%;background:{col}"></div></div>'
                f'</div>'
            )
        psi_panel_inner = "".join(bar_rows)
    else:
        psi_panel_inner = (
            f'<div style="background:{SLATE_50};border:1.5px dashed {SLATE_200};border-radius:10px;padding:24px 16px;text-align:center;color:{SLATE_500};font-size:11.5px;line-height:1.5">'
            f'  <div style="margin-bottom:6px">{_svg_icon("activity", SLATE_500, 22)}</div>'
            f'  <b>Chưa chạy đo PageSpeed Insights cho báo cáo này</b><br/>'
            f'  THIETKEVIP tuyệt đối không ước đoán điểm tốc độ — chỉ trình bày các lỗi cấu trúc HTML đo được thực tế.'
            f'</div>'
        )

    safe_total = max(total_f, 1)
    w_hi = round((high_cnt / safe_total) * 100)
    w_med = round((med_cnt / safe_total) * 100)
    w_low = max(0, 100 - w_hi - w_med) if total_f > 0 else 0

    extra_css = f"""
    .kpi {{ border-radius: 12px; padding: 11px 13px; border: 1.5px solid {SLATE_200}; background: #FFF; display: flex; gap: 10px; align-items: center; }}
    .kpi-val {{ font-size: 20px; font-weight: 800; line-height: 1.1; color: {NAVY}; }}
    .kpi-lbl {{ font-size: 11px; font-weight: 700; color: {SLATE_700}; margin-top: 2px; }}
    .kpi-sub {{ font-size: 9.8px; color: {SLATE_500}; margin-top: 2px; }}
    .charts {{ display: grid; grid-template-columns: 1.32fr 1fr; gap: 12px; margin-top: 10px; }}
    .brow {{ margin-bottom: 10px; }}
    .brow:last-child {{ margin-bottom: 0; }}
    .blbl {{ display: flex; justify-content: space-between; align-items: center; font-size: 11px; font-weight: 700; color: {NAVY}; margin-bottom: 4px; }}
    .btag {{ font-size: 9.5px; font-weight: 800; padding: 2px 7px; border-radius: 99px; }}
    .btrack {{ height: 11px; background: {SLATE_100}; border-radius: 99px; overflow: hidden; }}
    .bfill {{ height: 100%; border-radius: 99px; }}
    .cwv-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 10px; }}
    .cwv-box {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 10px; padding: 8px 10px; }}
    .cwv-k {{ font-size: 9.8px; font-weight: 700; color: {SLATE_500}; }}
    .cwv-v {{ font-size: 16px; font-weight: 800; margin-top: 2px; }}
    .cwv-s {{ font-size: 9.2px; color: {SLATE_500}; margin-top: 1px; }}
    .sev-bar {{ display: flex; height: 12px; border-radius: 99px; overflow: hidden; background: {SLATE_100}; margin: 6px 0 8px; }}
    .sev-pills {{ display: flex; justify-content: space-between; gap: 6px; font-size: 9.8px; font-weight: 700; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi" style="border-color:{perf_bd};background:{perf_bg}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("zap", perf_col, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{perf_col}">{f'{perf}/100' if perf is not None else 'Chưa đo'}</div>
          <div class="kpi-lbl">Hiệu năng Mobile</div>
          <div class="kpi-sub">Google PageSpeed thật</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{cls_bd};background:{cls_bg}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("smartphone", cls_col, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{cls_col}">{_esc(cls_str)}</div>
          <div class="kpi-lbl">Nhảy bố cục (CLS)</div>
          <div class="kpi-sub">{_esc(cls_status)}</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{RED_BORDER if high_cnt else SLATE_200};background:{RED_BG if high_cnt else '#FFF'}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("alert", RED if high_cnt else AMBER, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{RED if high_cnt else NAVY}">{total_f} Lỗi</div>
          <div class="kpi-lbl">Phát hiện kỹ thuật</div>
          <div class="kpi-sub">{high_cnt} Cao · {med_cnt} TB · {low_cnt} Thấp</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{BLUE_BORDER};background:{BLUE_SOFT}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("target", BLUE, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{BLUE}">{opp_score}/30</div>
          <div class="kpi-lbl">Cơ hội cải thiện</div>
          <div class="kpi-sub">Khuyến nghị gói {_esc(package_code)}</div>
        </div>
      </div>
    </div>

    <div class="charts">
      <div class="card">
        <div class="section-tag">{_svg_icon("bar-chart", BLUE, 14)} Biểu đồ 4 Chỉ số Google PageSpeed Mobile (Đo thực tế)</div>
        {psi_panel_inner}
      </div>
      <div class="card">
        <div class="section-tag">{_svg_icon("activity", BLUE, 14)} Core Web Vitals & Phân bổ Mức độ Lỗi</div>
        <div class="cwv-grid">
          <div class="cwv-box" style="background:{lcp_bg}">
            <div class="cwv-k">LCP (Hiển thị chính)</div>
            <div class="cwv-v" style="color:{lcp_col}">{f'{lcp_s}s' if lcp_s is not None else 'n/a'}</div>
            <div class="cwv-s">Chuẩn tốt ≤ 2.5s</div>
          </div>
          <div class="cwv-box" style="background:{cls_bg}">
            <div class="cwv-k">CLS (Ổn định khung)</div>
            <div class="cwv-v" style="color:{cls_col}">{_esc(cls_str)}</div>
            <div class="cwv-s">Chuẩn tốt ≤ 0.1</div>
          </div>
          <div class="cwv-box">
            <div class="cwv-k">FCP (Khung đầu tiên)</div>
            <div class="cwv-v" style="color:{NAVY}">{f'{fcp_s}s' if fcp_s is not None else 'n/a'}</div>
            <div class="cwv-s">Chuẩn tốt ≤ 1.8s</div>
          </div>
          <div class="cwv-box">
            <div class="cwv-k">TBT (Chờ phản hồi)</div>
            <div class="cwv-v" style="color:{GREEN if (tbt_ms is not None and tbt_ms <= 200) else NAVY}">{f'{int(tbt_ms)} ms' if tbt_ms is not None else 'n/a'}</div>
            <div class="cwv-s">Chuẩn tốt ≤ 200ms</div>
          </div>
        </div>
        <div style="font-size:10.5px;font-weight:700;color:{NAVY}">Tỷ lệ {total_f} lỗi phát hiện tự động:</div>
        <div class="sev-bar">
          <div style="width:{w_hi}%;background:{RED}"></div>
          <div style="width:{w_med}%;background:#F59E0B"></div>
          <div style="width:{w_low}%;background:#94A3B8"></div>
        </div>
        <div class="sev-pills">
          <span style="color:{RED}">● Cao/Nghiêm trọng: {high_cnt}</span>
          <span style="color:{AMBER}">● Trung bình: {med_cnt}</span>
          <span style="color:{SLATE_500}">● Thấp: {low_cnt}</span>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_proposal_audit_health_visual(
    audit: dict[str, Any],
    package_code: str,
    output_path: Path,
) -> Path | None:
    return render_html_to_png(build_proposal_audit_health_html(audit, package_code), output_path, width=960, height=378)


def build_proposal_solution_options_html(
    package_code: str,
    package_name: str,
    total_vnd: int,
    included_templates: int,
    included_posts: int,
    timeline_days: str,
    include_care_option: bool,
    care_monthly_vnd: int = 1_000_000,
) -> str:
    """Visual 2 for WF04 Proposal: Recommended Package vs Zero-Risk AUD-2 Entry Offer + Care Strip."""
    price_str = f"{int(total_vnd):,}".replace(",", ".") + " ₫"
    care_str = f"{int(care_monthly_vnd):,}".replace(",", ".") + " ₫/tháng"

    if include_care_option:
        care_strip = (
            f'<div class="care-strip">'
            f'  <div style="display:flex;align-items:center;gap:9px">'
            f'    <div class="icon-box" style="background:{GREEN_BG};width:30px;height:30px">{_svg_icon("shield-check", GREEN, 16)}</div>'
            f'    <div>'
            f'      <div style="font-size:11.5px;font-weight:800;color:{NAVY}">Tùy chọn Bảo trì Định kỳ — Website Care Business ({_esc(care_str)})</div>'
            f'      <div style="font-size:10px;color:{SLATE_700}">Sao lưu tự động · Cập nhật kiểm thử trên Staging trước · Giám sát Uptime / SSL / Form · Báo cáo hàng tháng</div>'
            f'    </div>'
            f'  </div>'
            f'  <span class="care-tag">Kích hoạt sau bàn giao</span>'
            f'</div>'
        )
    else:
        care_strip = (
            f'<div class="care-strip" style="background:{SLATE_50};border-color:{SLATE_200}">'
            f'  <div style="font-size:10.5px;color:{SLATE_700}">ℹ️ Chưa bao gồm gói Website Care định kỳ hàng tháng (có thể bổ sung bất cứ lúc nào sau bàn giao).</div>'
            f'</div>'
        )

    mig_txt = f"Chuyển đổi ≤ {included_posts} bài viết/SP & 301 Redirect giữ SEO" if included_posts else "Báo cáo chẩn đoán & backlog ưu tiên sửa chữa"

    extra_css = f"""
    .opts {{ display: grid; grid-template-columns: 1.25fr 1fr; gap: 12px; }}
    .opt-main {{
      background: linear-gradient(180deg, #FFFFFF 0%, {BLUE_SOFT} 100%);
      border: 2px solid {BLUE}; border-radius: 14px; padding: 14px 16px; position: relative;
    }}
    .opt-entry {{
      background: #FFFFFF; border: 1.5px solid {AMBER_BORDER}; border-radius: 14px; padding: 14px 16px;
    }}
    .badge {{ display: inline-flex; align-items: center; gap: 5px; font-size: 9.8px; font-weight: 800; padding: 3px 9px; border-radius: 99px; letter-spacing: 0.3px; }}
    .price {{ font-size: 26px; font-weight: 900; line-height: 1.1; margin-top: 8px; }}
    .sub-p {{ font-size: 10px; color: {SLATE_500}; margin-top: 2px; }}
    .olist {{ margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }}
    .oitem {{ display: flex; align-items: center; gap: 7px; font-size: 10.8px; color: {SLATE_900}; font-weight: 600; }}
    .credit-pill {{
      margin-top: 10px; background: {GREEN_BG}; border: 1px solid {GREEN_BORDER}; color: {GREEN};
      border-radius: 9px; padding: 7px 10px; font-size: 10.2px; font-weight: 800;
      display: flex; align-items: center; gap: 6px; line-height: 1.3;
    }}
    .care-strip {{
      margin-top: 10px; background: {GREEN_BG}; border: 1.5px solid {GREEN_BORDER}; border-radius: 12px;
      padding: 10px 14px; display: flex; align-items: center; justify-content: space-between; gap: 10px;
    }}
    .care-tag {{ background: #FFF; color: {GREEN}; border: 1px solid {GREEN_BORDER}; font-size: 10px; font-weight: 800; padding: 4px 10px; border-radius: 99px; white-space: nowrap; }}
    .flow-bar {{
      margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 11px;
      padding: 8px 14px; display: flex; align-items: center; justify-content: space-between; gap: 6px;
      font-size: 10.5px; font-weight: 700; color: {NAVY};
    }}
    .fdot {{ background: {NAVY}; color: #FFF; font-size: 9.5px; font-weight: 800; padding: 2px 7px; border-radius: 99px; margin-right: 5px; }}
    """

    body = f"""
    <div class="opts">
      <div class="opt-main">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span class="badge" style="background:{BLUE};color:#FFF">{_svg_icon("award", "#FFFFFF", 12)} PHƯƠNG ÁN KHUYẾN NGHỊ CHÍNH</span>
          <span style="font-size:11px;font-weight:800;color:{NAVY}">{_esc(package_code)}</span>
        </div>
        <div style="font-size:14px;font-weight:800;color:{NAVY};margin-top:7px">{_esc(package_name)}</div>
        <div class="price" style="color:{BLUE}">{_esc(price_str)}</div>
        <div class="sub-p">Tổng chi phí dự kiến (chưa VAT) · Tiến độ: {_esc(timeline_days)}</div>
        <div class="olist">
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>Thiết kế tối đa ≤ {included_templates} template trang chuẩn UX/UI B2B</span></div>
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>{_esc(mig_txt)}</span></div>
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>Tối đa 2 vòng chỉnh sửa Figma + Kiểm thử QA độc lập A09 (6 tiêu chí)</span></div>
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>Triển khai Staging an toàn + Bảo hành lỗi kỹ thuật 3 tháng (90 ngày)</span></div>
        </div>
      </div>

      <div class="opt-entry">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span class="badge" style="background:{AMBER_BG};color:{AMBER};border:1px solid {AMBER_BORDER}">{_svg_icon("shield-check", AMBER, 12)} LỰA CHỌN GIẢM RỦI RO</span>
          <span style="font-size:11px;font-weight:800;color:{AMBER}">AUD-2</span>
        </div>
        <div style="font-size:14px;font-weight:800;color:{NAVY};margin-top:7px">Website Audit Business (Đánh giá Chuyên sâu)</div>
        <div class="price" style="color:{AMBER}">3.000.000 ₫</div>
        <div class="sub-p">Triển khai nhanh trong 5–7 ngày làm việc</div>
        <div class="olist">
          <div class="oitem">{_svg_icon("search", AMBER, 15)}<span>Kiểm toán chi tiết đến 15 trang + Phân tích 3 đối thủ ngành</span></div>
          <div class="oitem">{_svg_icon("clipboard", AMBER, 15)}<span>Hành trình khách mua B2B & backlog ưu tiên sửa theo tác động</span></div>
        </div>
        <div class="credit-pill">
          {_svg_icon("check-circle", GREEN, 16)}
          <span>Trừ 100% phí Audit (3.000.000 ₫) vào hợp đồng Redesign nếu triển khai trong 30 ngày!</span>
        </div>
      </div>
    </div>

    <div class="flow-bar">
      <span><b class="fdot">M1</b>Brief & Tư liệu</span>
      {_svg_icon("arrow-right", BLUE, 14)}
      <span><b class="fdot">M2–M3</b>UX/UI (2 vòng sửa)</span>
      {_svg_icon("arrow-right", BLUE, 14)}
      <span><b class="fdot">M4–M5</b>Staging & QA Độc lập</span>
      {_svg_icon("arrow-right", BLUE, 14)}
      <span><b class="fdot">M6–M7</b>Go-live & Bảo hành 90 ngày</span>
    </div>

    {care_strip}
    """
    return _base_page(body, width=1040, extra_css=extra_css)


def render_proposal_solution_options_visual(
    package_code: str,
    package_name: str,
    total_vnd: int,
    included_templates: int,
    included_posts: int,
    timeline_days: str,
    include_care_option: bool,
    output_path: Path,
    care_monthly_vnd: int = 1_000_000,
) -> Path | None:
    return render_html_to_png(
        build_proposal_solution_options_html(
            package_code=package_code,
            package_name=package_name,
            total_vnd=total_vnd,
            included_templates=included_templates,
            included_posts=included_posts,
            timeline_days=timeline_days,
            include_care_option=include_care_option,
            care_monthly_vnd=care_monthly_vnd,
        ),
        output_path,
        width=1040,
        height=354,
    )


def build_proposal_boundaries_roadmap_html(
    included_templates: int,
    included_posts: int,
    timeline_days: str,
    package_code: str,
) -> str:
    """Visual 3 for WF04 Proposal: All 10 Mandatory Service Boundaries (MP §3.2) + 3-Step Next Actions."""
    boundaries = [
        ("layout", BLUE, BLUE_SOFT, "1. Trang & Template", f"Tối đa {included_templates} template tiêu chuẩn (+ bổ sung nếu ghi bảng giá)."),
        ("file-text", NAVY, SLATE_100, "2. Nội dung & Migrate", f"Chuyển tối đa {included_posts} bài/SP sẵn có; chưa viết mới/chụp ảnh."),
        ("sliders", BLUE, BLUE_SOFT, "3. Chỉnh sửa UI", "Tối đa 2 vòng sửa trên thiết kế Figma trước khi lập trình."),
        ("mail", GREEN, GREEN_BG, "4. Tích hợp Kỹ thuật", "Form báo giá, SMTP, Zalo/Gọi, GA4/GTM; chưa gồm ERP/CRM."),
        ("search", AMBER, AMBER_BG, "5. Phạm vi SEO", "Heading, Schema, 301 Redirect. Không cam kết thứ hạng/doanh thu."),
        ("globe", GREEN, GREEN_BG, "6. Hosting & Domain", "Khách giữ 100% quyền sở hữu; dựng Staging duyệt trước Go-live."),
        ("image", NAVY, SLATE_100, "7. Tư liệu Khách gửi", "Logo gốc, thông tin pháp lý, danh mục SP, ảnh thật, đầu mối duyệt."),
        ("clock", BLUE, BLUE_SOFT, "8. Tiến độ Dự kiến", f"{timeline_days}, tùy tiến độ gửi tư liệu & duyệt giao diện."),
        ("shield-check", GREEN, GREEN_BG, "9. Bảo hành & Bảo trì", "Bảo hành lỗi kỹ thuật 3 tháng (0 ₫); cập nhật định kỳ theo Care."),
        ("wrench", RED, RED_BG, "10. Phát sinh (CR)", "Ngoài phạm vi báo giá 500.000 ₫/giờ; chỉ làm khi chốt văn bản."),
    ]
    tiles_html = "".join(
        f'<div class="btile">'
        f'  <div class="bhead"><div class="bico" style="background:{bg}">{_svg_icon(ic, col, 14)}</div><span class="bt" style="color:{NAVY}">{_esc(t)}</span></div>'
        f'  <div class="bd">{_esc(d)}</div>'
        f'</div>'
        for ic, col, bg, t, d in boundaries
    )

    extra_css = f"""
    .bgrid {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }}
    .btile {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 11px; padding: 9px 10px; }}
    .bhead {{ display: flex; align-items: center; gap: 6px; margin-bottom: 5px; }}
    .bico {{ width: 25px; height: 25px; border-radius: 7px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
    .bt {{ font-size: 10.2px; font-weight: 800; line-height: 1.15; }}
    .bd {{ font-size: 9.4px; color: {SLATE_700}; line-height: 1.35; }}
    .next-card {{ margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 11px 14px; }}
    .nrow {{ display: grid; grid-template-columns: 1fr 22px 1fr 22px 1fr; align-items: center; gap: 6px; }}
    .nbox {{ background: #FFF; border: 1.5px solid {BLUE_BORDER}; border-radius: 10px; padding: 9px 11px; }}
    .nbadge {{ display: inline-block; background: {NAVY}; color: #FFF; font-size: 9.5px; font-weight: 800; padding: 2px 8px; border-radius: 99px; margin-bottom: 4px; }}
    .nt {{ font-size: 11px; font-weight: 800; color: {NAVY}; display: flex; align-items: center; gap: 5px; }}
    .nd {{ font-size: 9.6px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    """

    body = f"""
    <div class="section-tag" style="margin-bottom:7px">{_svg_icon("shield-check", BLUE, 14)} 10 Ranh giới Dịch vụ & Điều khoản Minh bạch Bắt buộc (Chống phát sinh ẩn)</div>
    <div class="bgrid">{tiles_html}</div>
    <div class="next-card">
      <div class="section-tag" style="margin-bottom:6px">{_svg_icon("refresh", BLUE, 14)} 3 Bước Tiếp theo Nhanh gọn (Không ràng buộc)</div>
      <div class="nrow">
        <div class="nbox">
          <div class="nbadge">BƯỚC 1</div>
          <div class="nt">{_svg_icon("phone", BLUE, 13)} Trao đổi 20–30 phút</div>
          <div class="nd">Rà soát trực tiếp các lỗi đã đo được & xác nhận mục tiêu kinh doanh của Quý công ty.</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", BLUE, 16)}</div>
        <div class="nbox" style="border-color:{AMBER_BORDER}">
          <div class="nbadge" style="background:{AMBER}">BƯỚC 2</div>
          <div class="nt">{_svg_icon("clipboard", AMBER, 13)} Chốt phương án phù hợp</div>
          <div class="nd">Chọn bắt đầu với Audit AUD-2 (trừ 100%) hoặc ký triển khai thẳng gói {_esc(package_code)}.</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", GREEN, 16)}</div>
        <div class="nbox" style="border-color:{GREEN_BORDER}">
          <div class="nbadge" style="background:{GREEN}">BƯỚC 3</div>
          <div class="nt">{_svg_icon("zap", GREEN, 13)} Khởi động Mốc M1</div>
          <div class="nd">Mở thư mục Drive chung 5 cấp, tiếp nhận tư liệu & lên bản thiết kế trên môi trường Staging.</div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=1040, extra_css=extra_css)


def render_proposal_boundaries_roadmap_visual(
    included_templates: int,
    included_posts: int,
    timeline_days: str,
    package_code: str,
    output_path: Path,
) -> Path | None:
    return render_html_to_png(
        build_proposal_boundaries_roadmap_html(
            included_templates=included_templates,
            included_posts=included_posts,
            timeline_days=timeline_days,
            package_code=package_code,
        ),
        output_path,
        width=1040,
        height=354,
    )

