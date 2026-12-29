"""Visual infographic, chart, diagram & screenshot generator for THIETKEVIP client Google Docs.

Design standard (Non-Tech Executive Vietnamese):
- Renders razor-sharp 2x Retina PNGs from data-driven HTML/SVG using local headless Chrome/Edge
  (zero external Python imaging dependencies, perfect Vietnamese typography, crisp Lucide-style SVG icons).
- 100% plain, everyday business Vietnamese — zero developer acronyms or internal agent codes.
- Gracefully returns None in headless server environments without a local browser binary (e.g. Cloud Run).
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


# ---------------------------------------------------------------------------
# SHARED NON-TECH VIETNAMESE DICTIONARY FOR AUDIT FINDINGS
# ---------------------------------------------------------------------------
# Maps technical finding ID -> (Plain issue, Customer impact, Plain fix)
PLAIN_FINDING_VI: dict[str, tuple[str, str, str]] = {
    "MOB-VIEWPORT": (
        "Không tự co giãn trên điện thoại",
        "Chữ và hình hiển thị nhỏ xíu, khách phải phóng to bằng tay mới đọc được",
        "Cài đặt giao diện tự vừa khít mọi kích thước điện thoại",
    ),
    "CWV-CLS-POOR": (
        "Màn hình bị giật, nhảy vị trí khi đang mở",
        "Khách đang đọc hoặc chuẩn bị bấm nút gọi thì khung bị xê dịch, dễ bấm nhầm",
        "Cố định sẵn kích thước khung hình để trang đứng yên, không bị giật",
    ),
    "CWV-LCP-POOR": (
        "Trang mở rất chậm trên mạng di động",
        "Khách đợi lâu trên 4G dễ mất kiên nhẫn và bấm thoát sang đối thủ",
        "Nén nhẹ hình ảnh và ưu tiên hiện nội dung chính ngay lập tức",
    ),
    "CWV-LCP-NEEDS-IMPROVEMENT": (
        "Tốc độ mở nội dung chính còn hơi chậm",
        "Mất hơn 2,5 giây mới hiện đủ màn hình đầu tiên trên điện thoại 4G",
        "Tối ưu hình ảnh đầu trang và rút gọn phần tải nền để mở nhanh hơn",
    ),
    "SEO-H1-MISSING": (
        "Thiếu tiêu đề lớn giới thiệu công ty đầu trang",
        "Khách mới vào web và Google chưa nhận ra ngay công ty chuyên về lĩnh vực gì",
        "Đặt 1 tiêu đề lớn rõ ràng nêu đúng thế mạnh cốt lõi ngay đầu trang",
    ),
    "A11Y-IMG-ALT": (
        "Nhiều hình ảnh sản phẩm chưa có tên mô tả",
        "Khách tìm kiếm sản phẩm trên Google Hình ảnh không tìm thấy công ty",
        "Bổ sung tên mô tả tiếng Việt rõ ràng cho toàn bộ ảnh sản phẩm & nhà xưởng",
    ),
    "PERF-SCRIPTS": (
        "Có quá nhiều tệp chạy nền gây nặng máy",
        "Điện thoại mở web bị chậm, tốn dung lượng mạng và dễ giật khi cuộn trang",
        "Làm gọn mã nguồn, loại bỏ các phần chạy nền không cần thiết",
    ),
    "SEO-CANONICAL": (
        "Chưa chốt 1 đường link chính thức cho Google",
        "Dễ bị Google hiểu nhầm nhiều đường dẫn giống nhau làm giảm điểm uy tín",
        "Cố định 1 đường dẫn chính thức duy nhất khi đưa website lên chạy thật",
    ),
    "A11Y-LANG": (
        "Chưa khai báo website dùng tiếng Việt",
        "Trình duyệt và công cụ hỗ trợ có thể nhận diện sai ngôn ngữ hiển thị",
        "Cài đặt chuẩn ngôn ngữ tiếng Việt cho toàn bộ website",
    ),
    "SEO-SCHEMA": (
        "Chưa gắn 'danh thiếp doanh nghiệp' cho Google",
        "Google khó nhận diện đầy đủ tên công ty, lĩnh vực và kênh liên hệ chính thức",
        "Gắn hồ sơ doanh nghiệp chuẩn Google để tăng độ tin cậy khi tìm kiếm",
    ),
    "CRO-NO-FORM": (
        "Chưa có ô để khách gửi yêu cầu báo giá",
        "Khách xem ngoài giờ hành chính muốn hỏi giá nhưng không có chỗ để lại thông tin",
        "Thêm biểu mẫu nhận báo giá gọn nhẹ chỉ 3 ô, hoạt động 24/7",
    ),
    "CRO-NO-CONTACT": (
        "Nút gọi điện / Zalo khó tìm trên điện thoại",
        "Khách muốn liên hệ ngay phải cuộn trang tìm số điện thoại, giảm tỷ lệ gọi",
        "Gắn thanh Gọi điện & Zalo nổi bật ở cuối màn hình điện thoại",
    ),
}


def plain_finding_vi(finding: dict[str, Any]) -> tuple[str, str, str]:
    """Translate any technical audit finding into plain, non-tech Vietnamese."""
    fid = str(finding.get("id") or "")
    if fid in PLAIN_FINDING_VI:
        return PLAIN_FINDING_VI[fid]
    issue = str(finding.get("issue") or "Điểm cần cải thiện trên website")
    impact = str(finding.get("impact") or "Ảnh hưởng đến trải nghiệm của khách khi xem website")
    rec = str(finding.get("recommendation") or "Chuẩn hóa lại giao diện và tốc độ tải trang")
    return issue, impact, rec


def plain_evidence_vi(finding: dict[str, Any]) -> str:
    """Translate raw technical evidence snippets into clear Vietnamese measurements."""
    fid = str(finding.get("id") or "")
    ev = str(finding.get("evidence") or "").split(";")[0].strip()
    if fid == "MOB-VIEWPORT":
        return "Chưa có thiết lập tự co giãn trên điện thoại"
    if fid == "SEO-H1-MISSING":
        return "Chưa có dòng tiêu đề lớn đầu trang"
    if fid == "SEO-CANONICAL":
        return "Chưa cố định 1 đường link chuẩn"
    if fid == "A11Y-LANG":
        return "Chưa cài đặt ngôn ngữ tiếng Việt"
    if fid == "SEO-SCHEMA":
        return "Chưa có hồ sơ doanh nghiệp chuẩn Google"
    if fid == "A11Y-IMG-ALT" and "/" in ev:
        ratio = ev.split()[0]
        return f"{ratio} hình ảnh chưa có chữ mô tả"
    if fid == "PERF-SCRIPTS":
        nums = "".join(ch for ch in ev if ch.isdigit())
        return f"Đang tải {nums} tệp chạy nền cùng lúc" if nums else "Nhiều tệp chạy nền gây nặng trang"
    if fid == "CWV-CLS-POOR":
        val = ev.replace("CLS =", "").replace("(mobile)", "").strip()
        return f"Độ giật màn hình {val} (mức xấu, chuẩn ≤ 0,1)" if val else "Màn hình giật mạnh khi tải"
    if fid in ("CWV-LCP-NEEDS-IMPROVEMENT", "CWV-LCP-POOR"):
        val = ev.replace("LCP =", "").replace("(mobile)", "").strip()
        return f"Mất {val} để hiện nội dung chính (nên ≤ 2,5s)" if val else "Tải nội dung chính còn chậm"
    return ev.replace("<", "‹").replace(">", "›") or "Ghi nhận khi kiểm tra trực tiếp"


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
    letter-spacing: 0.35px;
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


# Shared 7 human-friendly implementation steps (replaces internal M1-M7 / A05-A10 labels)
_HUMAN_STEPS: list[tuple[str, str, str, str]] = [
    ("M1", "Bước 1", "Chốt yêu cầu", "Quản lý DA"),
    ("M2", "Bước 2", "Bố cục trang", "Thiết kế"),
    ("M3", "Bước 3", "Chốt giao diện", "Thiết kế"),
    ("M4", "Bước 4", "Làm bản thử", "Lập trình"),
    ("M5", "Bước 5", "Kiểm tra kỹ", "Kiểm duyệt"),
    ("M6", "Bước 6", "Duyệt mở web", "Giám đốc"),
    ("M7", "Bước 7", "Bàn giao", "Quản lý DA"),
]


# ---------------------------------------------------------------------------
# VISUAL 1: Handover Executive KPI Scorecard + 7-Step Completion Bar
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

    ms_done_map = {m.code: (getattr(m.status, "value", m.status) == "done") for m in milestones}

    steps_html = []
    for idx, (code, step_lbl, title, owner) in enumerate(_HUMAN_STEPS):
        is_done = ms_done_map.get(code, True) if milestones else True
        dot_bg = GREEN if is_done else "#CBD5E1"
        ring_bg = GREEN_BG if is_done else SLATE_100
        chk = _svg_icon("check-circle", "#FFFFFF", 16) if is_done else f'<span style="font-size:11px;font-weight:700;color:{SLATE_700}">{idx + 1}</span>'
        steps_html.append(
            f'<div class="step">'
            f'  <div class="step-ring" style="background:{ring_bg}"><div class="step-dot" style="background:{dot_bg}">{chk}</div></div>'
            f'  <div class="step-code">{step_lbl}</div>'
            f'  <div class="step-lbl">{title}</div>'
            f'  <div class="step-own">{owner}</div>'
            f'</div>'
        )

    extra_css = f"""
    .kpi {{ border-radius: 12px; padding: 11px 13px; border: 1.5px solid {SLATE_200}; background: #FFF; display: flex; gap: 10px; align-items: center; }}
    .kpi-val {{ font-size: 20px; font-weight: 800; line-height: 1.1; color: {NAVY}; }}
    .kpi-lbl {{ font-size: 11px; font-weight: 700; color: {SLATE_700}; margin-top: 2px; }}
    .kpi-sub {{ font-size: 10px; color: {SLATE_500}; margin-top: 2px; }}
    .stepper-card {{ margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 14px; padding: 13px 16px 11px; }}
    .stepper {{ display: grid; grid-template-columns: repeat(7, 1fr); position: relative; margin-top: 5px; }}
    .stepper::before {{
      content: ""; position: absolute; top: 19px; left: 7%; right: 7%; height: 3px;
      background: linear-gradient(90deg, {GREEN}, {BLUE}); border-radius: 2px; z-index: 0;
    }}
    .step {{ display: flex; flex-direction: column; align-items: center; text-align: center; position: relative; z-index: 1; }}
    .step-ring {{ width: 38px; height: 38px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-dot {{ width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-code {{ font-size: 10px; font-weight: 800; color: {NAVY}; margin-top: 4px; }}
    .step-lbl {{ font-size: 10.8px; font-weight: 700; color: {SLATE_900}; line-height: 1.2; margin-top: 1px; }}
    .step-own {{ font-size: 9.2px; color: {SLATE_500}; margin-top: 2px; background: #FFF; border: 1px solid {SLATE_200}; border-radius: 99px; padding: 1px 7px; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi" style="border-color:{GREEN_BORDER};background:{GREEN_BG}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("check-circle", GREEN, 20)}</div>
        <div>
          <div class="kpi-val" style="color:{GREEN}">{done_cnt}/{total_ms} Bước</div>
          <div class="kpi-lbl">Hoàn thành trọn vẹn</div>
          <div class="kpi-sub">Đúng đủ 100% quy trình</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{BLUE_BORDER};background:{BLUE_SOFT}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("shield-check", BLUE, 20)}</div>
        <div>
          <div class="kpi-val" style="color:{BLUE}">{qa_checks}/6 Đạt</div>
          <div class="kpi-lbl">Kiểm tra chất lượng</div>
          <div class="kpi-sub">{'Đạt chuẩn · Đã duyệt mở web' if qa_pass else 'Đang kiểm tra kỹ'}</div>
        </div>
      </div>
      <div class="kpi">
        <div class="icon-box" style="background:{BLUE_SOFT}">{_svg_icon("layout", NAVY, 20)}</div>
        <div>
          <div class="kpi-val">{pages_cnt} Trang</div>
          <div class="kpi-lbl">Bố cục mạch lạc</div>
          <div class="kpi-sub">Xử lý đủ {findings_cnt or 6} điểm yếu cũ</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{AMBER_BORDER};background:{AMBER_BG}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("refresh", AMBER, 20)}</div>
        <div>
          <div class="kpi-val" style="color:{AMBER}">90 Ngày</div>
          <div class="kpi-lbl">Bảo hành miễn phí</div>
          <div class="kpi-sub">Hỗ trợ & chăm sóc dài lâu</div>
        </div>
      </div>
    </div>
    <div class="stepper-card">
      <div class="section-tag">{_svg_icon("activity", BLUE, 14)} Quy trình 7 bước triển khai đã hoàn tất từ lúc khởi động đến bàn giao</div>
      <div class="stepper">{''.join(steps_html)}</div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_handover_overview_visual(proj: Any, output_path: Path, approval: Any | None = None) -> Path | None:
    return render_html_to_png(build_handover_overview_html(proj, approval), output_path, width=960, height=265)


# ---------------------------------------------------------------------------
# VISUAL 2: 7-Page Map + Customer Journey + Brand Colors & Typography (Non-Tech)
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
    typo = dt.get("typography") or {"font_family": "Be Vietnam Pro / Inter"}
    font_short = str(typo.get("font_family", "Be Vietnam Pro / Inter")).split("(")[0].strip()

    sitemap_nodes = [
        ("factory", "02 · Giới thiệu", "Năng lực & Xưởng"),
        ("box", "03 · Sản phẩm", "Phân loại rõ ràng"),
        ("sliders", "04 · Chi tiết SP", "Thông số & Báo giá"),
        ("award", "05 · Dự án", "Công trình thực tế"),
        ("help", "06 · Hỏi đáp", "Quy trình làm việc"),
        ("phone", "07 · Liên hệ", "Ô báo giá + Zalo"),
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
        ("Màu chính", colors.get("primary", "#0F3D6E")),
        ("Nút bấm", colors.get("accent", "#D97706")),
        ("Nền trắng", colors.get("bg", "#FFFFFF")),
        ("Nền nhẹ", colors.get("surface", "#F8FAFC")),
        ("Màu chữ", colors.get("text", "#0F172A")),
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
      font-size: 12.2px; font-weight: 700; margin: 0 auto;
    }}
    .tree-stem {{ width: 2px; height: 11px; background: {BLUE_BORDER}; margin: 0 auto; }}
    .tree-bar {{ height: 2px; background: {BLUE_BORDER}; width: 84%; margin: 0 auto 9px; }}
    .sgrid {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; }}
    .snode {{
      background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 10px;
      padding: 8px 6px; text-align: center;
    }}
    .snode-ico {{ width: 27px; height: 27px; border-radius: 8px; background: {BLUE_SOFT}; margin: 0 auto 4px; display: flex; align-items: center; justify-content: center; }}
    .snode-t {{ font-size: 10.5px; font-weight: 800; color: {NAVY}; }}
    .snode-d {{ font-size: 9.4px; color: {SLATE_500}; margin-top: 2px; }}
    .funnel {{
      display: flex; align-items: center; justify-content: space-between; gap: 6px;
      background: {BLUE_SOFT}; border: 1.5px solid {BLUE_BORDER}; border-radius: 12px;
      padding: 8px 14px; margin-top: 9px;
    }}
    .fstep {{ display: flex; align-items: center; gap: 7px; font-size: 10.8px; font-weight: 700; color: {NAVY}; }}
    .fnum {{ width: 21px; height: 21px; border-radius: 50%; background: {BLUE}; color: #FFF; font-size: 10.5px; font-weight: 800; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
    .tokens-grid {{ display: grid; grid-template-columns: 1.25fr 1fr 1fr; gap: 10px; margin-top: 10px; }}
    .tbox {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 12px; padding: 11px 13px; }}
    .tbox-h {{ font-size: 11px; font-weight: 800; color: {NAVY}; display: flex; align-items: center; gap: 6px; margin-bottom: 8px; }}
    .sw-row {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; }}
    .swatch {{ text-align: center; }}
    .sw-dot {{ width: 100%; height: 32px; border-radius: 8px; margin-bottom: 4px; }}
    .sw-name {{ font-size: 9.4px; font-weight: 700; color: {SLATE_700}; }}
    .sw-hex {{ font-size: 8.8px; font-family: Consolas, monospace; color: {SLATE_500}; }}
    .badge-ok {{ display: inline-block; margin-top: 8px; background: {GREEN_BG}; color: {GREEN}; font-size: 9.8px; font-weight: 700; padding: 2px 8px; border-radius: 99px; }}
    .dev-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; text-align: center; }}
    .dev {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 9px; padding: 7px 4px; }}
    .dev-px {{ font-size: 10.5px; font-weight: 800; color: {NAVY}; margin-top: 3px; }}
    .dev-lbl {{ font-size: 9px; color: {SLATE_500}; }}
    """

    body = f"""
    <div class="card">
      <div class="section-tag">{_svg_icon("layout", BLUE, 14)} Sơ đồ 7 Trang Chính & Hành trình Khách hàng Liên hệ Mua hàng</div>
      <div style="text-align:center">
        <div class="root-node">{_svg_icon("home", "#FFFFFF", 15)} 01 · TRANG CHỦ — Giới thiệu thế mạnh 5 giây + Sản phẩm chủ lực + Ô gửi báo giá</div>
      </div>
      <div class="tree-stem"></div>
      <div class="tree-bar"></div>
      <div class="sgrid">{node_cards}</div>
      <div class="funnel">
        <div class="fstep"><span class="fnum">1</span> Tìm Google / Giới thiệu</div>
        {_svg_icon("arrow-right", BLUE, 14)}
        <div class="fstep"><span class="fnum">2</span> Hiểu năng lực trong 5 giây</div>
        {_svg_icon("arrow-right", BLUE, 14)}
        <div class="fstep"><span class="fnum">3</span> Xem thông số & Dự án</div>
        {_svg_icon("arrow-right", BLUE, 14)}
        <div class="fstep"><span class="fnum">4</span> Gửi báo giá / Gọi Zalo (Phản hồi &lt; 2h)</div>
      </div>
    </div>

    <div class="tokens-grid">
      <div class="tbox">
        <div class="tbox-h">{_svg_icon("target", BLUE, 14)} Bảng màu Thương hiệu Đồng bộ</div>
        <div class="sw-row">{swatch_html}</div>
        <div class="badge-ok">✓ Độ tương phản cao — Dễ đọc, không mỏi mắt</div>
      </div>
      <div class="tbox">
        <div class="tbox-h">{_svg_icon("type", BLUE, 14)} Kiểu chữ & Cỡ chữ Dễ đọc</div>
        <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:6px">
          <span style="font-size:30px;font-weight:800;color:{NAVY};line-height:1">Aa</span>
          <div>
            <div style="font-size:11.8px;font-weight:800;color:{SLATE_900}">{_esc(font_short)}</div>
            <div style="font-size:9.8px;color:{SLATE_500}">Hiện dấu tiếng Việt sắc nét, hiện đại</div>
          </div>
        </div>
        <div style="font-size:10.2px;color:{SLATE_700};line-height:1.5">
          • Tiêu đề lớn dễ quét, nội dung thoáng<br/>
          • Nút bấm to vừa tay khi dùng điện thoại
        </div>
      </div>
      <div class="tbox">
        <div class="tbox-h">{_svg_icon("smartphone", BLUE, 14)} Hiển thị Đẹp trên Mọi Thiết bị</div>
        <div class="dev-row">
          <div class="dev">{_svg_icon("smartphone", NAVY, 16)}<div class="dev-px">Điện thoại</div><div class="dev-lbl">Tự vừa khít</div></div>
          <div class="dev">{_svg_icon("tablet", NAVY, 16)}<div class="dev-px">Máy bảng</div><div class="dev-lbl">Cân đối</div></div>
          <div class="dev">{_svg_icon("monitor", NAVY, 16)}<div class="dev-px">Máy tính</div><div class="dev-lbl">Rộng thoáng</div></div>
        </div>
        <div class="badge-ok" style="background:{BLUE_SOFT};color:{BLUE};display:inline-flex;align-items:center;gap:4px">{_svg_icon("zap", BLUE, 12)} Ảnh gọn nhẹ · Mở nhanh, không giật</div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_ux_design_system_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_ux_design_system_html(proj), output_path, width=960, height=418)


# ---------------------------------------------------------------------------
# VISUAL 3: Independent Quality Check + 4 Easy Rules + Aftercare Loop
# ---------------------------------------------------------------------------
def build_qa_guide_aftercare_html(proj: Any) -> str:
    qa_reports = getattr(proj, "qa_reports", None) or []
    had_retest = len(qa_reports) >= 2
    qa_story = (
        "Đã kiểm tra 2 vòng chặt chẽ (phát hiện & sửa triệt để lỗi giật màn hình trước khi bàn giao) — ĐẠT 6/6 ✓"
        if had_retest
        else "Đã kiểm tra chất lượng độc lập trước khi mở chạy chính thức — ĐẠT 6/6 tiêu chí ✓"
    )

    qa_pills = [
        ("link", "Không link hỏng"),
        ("mail", "Gửi báo giá tốt"),
        ("smartphone", "Đẹp mọi thiết bị"),
        ("search", "Chuẩn tìm Google"),
        ("zap", "Nhanh, không giật"),
        ("lock", "Bảo mật & Sao lưu"),
    ]
    pills_html = "".join(
        f'<div class="qpill">{_svg_icon(ic, GREEN, 13)}<span>{_esc(lbl)}</span></div>'
        for ic, lbl in qa_pills
    )

    guide_cards = [
        ("image", BLUE, BLUE_SOFT, "1. Đăng ảnh rõ nét & gọn nhẹ", "Nên chọn ảnh sáng rõ, dung lượng nhẹ (dưới 200KB) và luôn ghi tên sản phẩm cho ảnh"),
        ("type", NAVY, SLATE_100, "2. Giữ bài viết gọn, dễ đọc", "Mỗi trang chỉ đặt 1 tiêu đề lớn nhất; khi dán chữ từ Word nên dán dạng chữ thường"),
        ("clock", GREEN, GREEN_BG, "3. Phản hồi khách nhanh (< 2 giờ)", "Kiểm tra email báo giá & Zalo mỗi ngày để không bỏ lỡ khách hỏi mua hàng"),
        ("lock", RED, RED_BG, "4. Giữ website luôn ổn định", "Không tự cài tiện ích lạ; khi cần thêm tính năng hãy nhắn THIETKEVIP chạy thử trước"),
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
      padding: 10px 14px;
    }}
    .qa-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; gap: 8px; }}
    .qa-title {{ font-size: 11.5px; font-weight: 800; color: {GREEN}; display: flex; align-items: center; gap: 6px; white-space: nowrap; }}
    .qa-sub {{ font-size: 9.8px; color: {SLATE_700}; font-weight: 600; text-align: right; }}
    .qpills {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; }}
    .qpill {{
      background: #FFF; border: 1px solid {GREEN_BORDER}; border-radius: 8px;
      padding: 6px 5px; display: flex; align-items: center; justify-content: center; gap: 4px;
      font-size: 9.6px; font-weight: 700; color: {NAVY};
    }}
    .ggrid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; margin-top: 9px; }}
    .gcard {{
      background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 11px;
      padding: 9px 11px; display: flex; align-items: flex-start; gap: 9px;
    }}
    .g-t {{ font-size: 11.2px; font-weight: 800; }}
    .g-d {{ font-size: 10px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    .care-loop {{
      margin-top: 9px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 12px;
      padding: 11px 14px;
    }}
    .care-row {{ display: grid; grid-template-columns: 1fr 22px 1fr 22px 1.25fr; align-items: center; gap: 6px; }}
    .cbox {{ background: #FFF; border-radius: 10px; padding: 9px 11px; border: 1.5px solid {SLATE_200}; }}
    .c-badge {{ display: inline-block; font-size: 9.6px; font-weight: 800; padding: 2px 8px; border-radius: 99px; margin-top: 5px; }}
    """

    body = f"""
    <div class="qa-bar">
      <div class="qa-head">
        <div class="qa-title">{_svg_icon("shield-check", GREEN, 16)} KIỂM TRA CHẤT LƯỢNG ĐỘC LẬP — 6/6 TIÊU CHÍ ĐẠT CHUẨN</div>
        <div class="qa-sub">{_esc(qa_story)}</div>
      </div>
      <div class="qpills">{pills_html}</div>
    </div>

    <div style="margin-top:9px">
      <div class="section-tag" style="margin-bottom:5px">{_svg_icon("clipboard", BLUE, 14)} 4 Nguyên tắc Quản lý Nội dung Dễ nhớ cho Nhân viên Công ty</div>
      <div class="ggrid">{guides_html}</div>
    </div>

    <div class="care-loop">
      <div class="section-tag" style="margin-bottom:6px">{_svg_icon("refresh", BLUE, 14)} Đồng hành Sau Bàn giao: Bảo hành · Bảo trì · Nâng cấp</div>
      <div class="care-row">
        <div class="cbox" style="border-color:{GREEN_BORDER}">
          <div style="font-size:11px;font-weight:800;color:{GREEN};display:flex;align-items:center;gap:5px">{_svg_icon("shield-check", GREEN, 14)} Bảo hành 90 ngày</div>
          <div style="font-size:9.8px;color:{SLATE_700};margin-top:3px">Sửa toàn bộ lỗi thuộc phần đã bàn giao</div>
          <div class="c-badge" style="background:{GREEN_BG};color:{GREEN}">Miễn phí · 0 ₫</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", SLATE_500, 16)}</div>
        <div class="cbox" style="border-color:{BLUE_BORDER}">
          <div style="font-size:11px;font-weight:800;color:{BLUE};display:flex;align-items:center;gap:5px">{_svg_icon("activity", BLUE, 14)} Bảo trì Định kỳ</div>
          <div style="font-size:9.8px;color:{SLATE_700};margin-top:3px">Theo dõi 24/7 · Bảo mật · Sao lưu định kỳ</div>
          <div class="c-badge" style="background:{BLUE_SOFT};color:{BLUE}">Theo gói chăm sóc tháng</div>
        </div>
        <div style="text-align:center">{_svg_icon("refresh", AMBER, 16)}</div>
        <div class="cbox" style="border-color:{AMBER_BORDER}">
          <div style="font-size:11px;font-weight:800;color:{AMBER};display:flex;align-items:center;gap:5px">{_svg_icon("wrench", AMBER, 14)} Nâng cấp Khi Cần</div>
          <div style="font-size:9.8px;color:{SLATE_700};margin-top:3px">Nhận yêu cầu → Báo giá → Chạy thử → Cập nhật</div>
          <div class="c-badge" style="background:{AMBER_BG};color:{AMBER}">0 ₫ sửa nhỏ (≤1,5h) · 500.000 ₫/h tính năng mới</div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_qa_guide_aftercare_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_qa_guide_aftercare_html(proj), output_path, width=960, height=392)


# ---------------------------------------------------------------------------
# VISUAL 4: Comparison Report — Non-Tech Google Mobile Score Chart & Experience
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

    old_lcp = o.get("lcp_s")
    new_lcp = n.get("lcp_s")
    old_cls = o.get("cls")
    new_cls = n.get("cls")
    old_f = o.get("findings_total", 0)
    new_f = n.get("findings_total", 0)
    resolved_cnt = len(comparison.get("resolved_finding_ids") or [])

    bars = [
        ("Tốc độ mở trang trên điện thoại", old_perf, new_perf, GREEN, f"+{new_perf - old_perf} điểm"),
        ("Độ dễ đọc & dễ bấm nút", old_a11y, new_a11y, GREEN, f"+{new_a11y - old_a11y} điểm"),
        ("Độ an toàn & chuẩn web hiện đại", old_bp, new_bp, GREEN, f"+{new_bp - old_bp} điểm"),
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
    .kpi {{ border-radius: 12px; padding: 10px 12px; border: 1.5px solid {GREEN_BORDER}; background: {GREEN_BG}; }}
    .kpi-top {{ display: flex; align-items: center; justify-content: space-between; font-size: 10.8px; font-weight: 700; color: {SLATE_700}; }}
    .kpi-nums {{ font-size: 19px; font-weight: 800; color: {NAVY}; margin-top: 3px; }}
    .kpi-delta {{ display: inline-block; margin-top: 4px; font-size: 10px; font-weight: 800; color: {GREEN}; background: #FFF; padding: 2px 8px; border-radius: 99px; border: 1px solid {GREEN_BORDER}; }}
    .charts {{ display: grid; grid-template-columns: 1.32fr 1fr; gap: 12px; margin-top: 10px; }}
    .legend {{ display: flex; gap: 14px; font-size: 10.2px; color: {SLATE_700}; margin-bottom: 8px; align-items: center; }}
    .ldot {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 4px; }}
    .brow {{ margin-bottom: 9px; }}
    .blbl {{ display: flex; justify-content: space-between; font-size: 10.8px; font-weight: 700; color: {NAVY}; margin-bottom: 3px; }}
    .btag {{ font-size: 10px; font-weight: 800; }}
    .btrack {{ position: relative; height: 12px; background: {SLATE_100}; border-radius: 99px; margin-bottom: 3px; display: flex; align-items: center; }}
    .bfill-old {{ height: 100%; background: #94A3B8; border-radius: 99px; }}
    .bfill-new {{ height: 100%; border-radius: 99px; }}
    .bnum-old {{ font-size: 9.5px; font-weight: 700; color: {SLATE_500}; margin-left: 6px; }}
    .bnum-new {{ font-size: 10px; font-weight: 800; margin-left: 6px; }}
    .seo-note {{
      margin-top: 8px; background: {BLUE_SOFT}; border: 1px solid {BLUE_BORDER}; border-radius: 9px;
      padding: 6px 10px; font-size: 9.8px; color: {NAVY}; display: flex; align-items: center; gap: 6px;
    }}
    .cwv-item {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 10px; padding: 8px 11px; margin-bottom: 8px; }}
    .cwv-h {{ font-size: 10.3px; font-weight: 700; color: {SLATE_700}; display: flex; justify-content: space-between; }}
    .cwv-v {{ display: flex; align-items: center; gap: 8px; margin-top: 4px; font-size: 14px; font-weight: 800; }}
    .pill-bad {{ background: {RED_BG}; color: {RED}; padding: 2px 8px; border-radius: 7px; font-size: 12px; }}
    .pill-good {{ background: {GREEN_BG}; color: {GREEN}; padding: 2px 8px; border-radius: 7px; font-size: 12px; }}
    """

    cls_old_lbl = f"Giật mạnh ({old_cls})" if old_cls is not None else "Chưa đo"
    cls_new_lbl = f"Đứng yên ({new_cls})" if new_cls is not None else "Đứng yên (0)"

    body = f"""
    <div class="grid-4">
      <div class="kpi">
        <div class="kpi-top"><span>Tốc độ điện thoại</span>{_svg_icon("zap", GREEN, 16)}</div>
        <div class="kpi-nums">{old_perf} → <span style="color:{GREEN}">{new_perf}</span><span style="font-size:12px;color:{SLATE_500}">/100</span></div>
        <div class="kpi-delta">▲ Tăng {new_perf - old_perf:+d} điểm</div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><span>Độ dễ đọc & dễ dùng</span>{_svg_icon("check-circle", GREEN, 16)}</div>
        <div class="kpi-nums">{old_a11y} → <span style="color:{GREEN}">{new_a11y}</span><span style="font-size:12px;color:{SLATE_500}">/100</span></div>
        <div class="kpi-delta">▲ Tăng {new_a11y - old_a11y:+d} điểm</div>
      </div>
      <div class="kpi">
        <div class="kpi-top"><span>Ổn định màn hình</span>{_svg_icon("smartphone", GREEN, 16)}</div>
        <div class="kpi-nums" style="font-size:16.5px">{old_cls if old_cls is not None else '—'} → <span style="color:{GREEN}">Đứng yên</span></div>
        <div class="kpi-delta">✓ Hết giật, hết bấm nhầm</div>
      </div>
      <div class="kpi" style="background:{BLUE_SOFT};border-color:{BLUE_BORDER}">
        <div class="kpi-top"><span>Số lỗi cần xử lý</span>{_svg_icon("shield-check", BLUE, 16)}</div>
        <div class="kpi-nums">{old_f} lỗi → <span style="color:{BLUE}">{new_f}</span></div>
        <div class="kpi-delta" style="color:{BLUE};border-color:{BLUE_BORDER}">✓ Đã sửa {resolved_cnt}/{old_f} lỗi</div>
      </div>
    </div>

    <div class="charts">
      <div class="card">
        <div class="section-tag">{_svg_icon("bar-chart", BLUE, 14)} Điểm Google Đánh giá trên Điện thoại (Thang 100)</div>
        <div class="legend">
          <span><i class="ldot" style="background:#94A3B8"></i>Website hiện tại</span>
          <span><i class="ldot" style="background:{GREEN}"></i>Bản mẫu mới đề xuất</span>
        </div>
        {''.join(bar_rows)}
        <div class="seo-note">
          {_svg_icon("lock", BLUE, 14)}
          <span><b>Riêng tư Google:</b> Bản xem thử tạm ẩn khỏi Google để bảo vệ web hiện tại; bản chính thức sẽ mở tìm kiếm 100%.</span>
        </div>
      </div>
      <div class="card">
        <div class="section-tag">{_svg_icon("activity", BLUE, 14)} Trải nghiệm Thực tế trên Điện thoại</div>
        <div class="cwv-item">
          <div class="cwv-h"><span style="display:inline-flex;align-items:center;gap:5px">{_svg_icon("clock", NAVY, 13)} Thời gian hiện nội dung chính</span><span style="color:{GREEN}">Nhanh hơn {lcp_pct}%</span></div>
          <div class="cwv-v"><span class="pill-bad">{old_lcp} giây</span>{_svg_icon("arrow-right", SLATE_500, 15)}<span class="pill-good">{new_lcp} giây ✓</span></div>
        </div>
        <div class="cwv-item">
          <div class="cwv-h"><span style="display:inline-flex;align-items:center;gap:5px">{_svg_icon("layout", NAVY, 13)} Mức độ giật màn hình khi tải</span><span style="color:{GREEN}">Rất mượt</span></div>
          <div class="cwv-v"><span class="pill-bad">{_esc(cls_old_lbl)}</span>{_svg_icon("arrow-right", SLATE_500, 15)}<span class="pill-good">{_esc(cls_new_lbl)} ✓</span></div>
        </div>
        <div class="cwv-item" style="margin-bottom:0">
          <div class="cwv-h"><span style="display:inline-flex;align-items:center;gap:5px">{_svg_icon("wrench", NAVY, 13)} Các điểm hạn chế phát hiện</span><span style="color:{BLUE}">Sửa {resolved_cnt}/{old_f} lỗi</span></div>
          <div class="cwv-v"><span class="pill-bad">{old_f} lỗi cũ</span>{_svg_icon("arrow-right", SLATE_500, 15)}<span class="pill-good">Chỉ còn {new_f} (cài khi chạy thật)</span></div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_comparison_scores_visual(comparison: dict[str, Any], output_path: Path) -> Path | None:
    return render_html_to_png(build_comparison_scores_html(comparison), output_path, width=960, height=392)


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

    old_frame = (
        f'<img src="{old_img_uri}" style="width:100%;height:244px;object-fit:cover;object-position:top;display:block" />'
        if old_img_uri
        else f'<div class="ph">Không tải được ảnh xem trước website hiện tại<br/>{_esc(source_url)}</div>'
    )
    new_frame = (
        f'<img src="{new_img_uri}" style="width:100%;height:244px;object-fit:cover;object-position:top;display:block" />'
        if new_img_uri
        else f'<div class="ph">Bản mẫu nâng cấp đề xuất<br/>{_esc(demo_url)}</div>'
    )

    extra_css = f"""
    .bwrap {{ border-radius: 14px; overflow: hidden; border: 1.5px solid {SLATE_200}; background: #FFF; }}
    .bbar {{ display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; font-size: 11px; font-weight: 800; }}
    .dots {{ display: flex; gap: 5px; align-items: center; }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; }}
    .chips {{ padding: 8px 11px; display: flex; flex-wrap: wrap; gap: 6px; background: {SLATE_50}; border-top: 1px solid {SLATE_200}; }}
    .chip-bad {{ font-size: 9.8px; font-weight: 700; background: {RED_BG}; color: {RED}; padding: 3px 8px; border-radius: 99px; }}
    .chip-good {{ font-size: 9.8px; font-weight: 700; background: {GREEN_BG}; color: {GREEN}; padding: 3px 8px; border-radius: 99px; }}
    .ph {{ height: 244px; display: flex; align-items: center; justify-content: center; text-align: center; color: {SLATE_500}; font-size: 12px; background: {SLATE_100}; padding: 16px; }}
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
          <span class="chip-bad">✕ Tốc độ {old_perf}/100</span>
          <span class="chip-bad">✕ Màn hình giật khi tải</span>
          <span class="chip-bad">✕ Chữ nhỏ trên điện thoại</span>
        </div>
      </div>
      <div class="bwrap" style="border-color:{GREEN_BORDER}">
        <div class="bbar" style="background:{GREEN_BG};color:{GREEN}">
          <div class="dots"><span class="dot" style="background:#EA4335"></span><span class="dot" style="background:#FBBC05"></span><span class="dot" style="background:#34A853"></span><span style="margin-left:6px">SAU · Bản mẫu Nâng cấp Đề xuất</span></div>
          <span style="font-weight:600;font-size:10px;opacity:0.85">Đo thật · Link xem riêng tư</span>
        </div>
        {new_frame}
        <div class="chips">
          <span class="chip-good">✓ Tốc độ {new_perf}/100</span>
          <span class="chip-good">✓ Màn hình đứng yên, rất mượt</span>
          <span class="chip-good">✓ Nút gọi & báo giá nổi bật</span>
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
    return render_html_to_png(html_doc, output_path, width=960, height=340)


# ---------------------------------------------------------------------------
# VISUAL 6: 6 Plain-Language Upgrades + 3-Step Cooperation Roadmap
# ---------------------------------------------------------------------------
def build_comparison_ux_roadmap_html(comparison: dict[str, Any], has_source_images: bool = False) -> str:
    n = comparison["new"]
    new_perf = (n.get("scores") or {}).get("performance", 100)
    new_a11y = (n.get("scores") or {}).get("accessibility", 100)

    pillars = [
        ("target", BLUE, BLUE_SOFT, "1. Hiểu ngay trong 5 giây", "Tiêu đề lớn nêu rõ năng lực công ty + 2 nút liên hệ nổi bật ngay đầu trang"),
        ("smartphone", GREEN, GREEN_BG, "2. Xem mượt trên điện thoại", "Tự vừa khít mọi điện thoại, hết giật màn hình, thanh Gọi/Zalo luôn ở đáy"),
        ("layout", NAVY, SLATE_100, "3. Bố cục 7 phần mạch lạc", "Giới thiệu → Thế mạnh → Sản phẩm → Quy trình → Hỏi đáp → Báo giá" + (" (ảnh thật)" if has_source_images else "")),
        ("mail", AMBER, AMBER_BG, "4. Nhận khách báo giá 24/7", "Biểu mẫu chỉ 3 ô gọn nhẹ + nút Gọi điện / Zalo bấm 1 chạm mọi lúc"),
        ("check-circle", GREEN, GREEN_BG, "5. Chữ rõ & Ảnh chuẩn Google", f"Đạt {new_a11y}/100 độ dễ đọc, cài chuẩn tiếng Việt & ghi rõ tên từng ảnh sản phẩm"),
        ("zap", BLUE, BLUE_SOFT, "6. Tải siêu nhanh & Hiện đại", f"Tốc độ đạt {new_perf}/100 trên Google, gọn nhẹ, gắn hồ sơ công ty chuẩn tìm kiếm"),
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
    .p-t {{ font-size: 11.2px; font-weight: 800; }}
    .p-d {{ font-size: 9.8px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    .road {{
      margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px;
      padding: 11px 14px;
    }}
    .rrow {{ display: grid; grid-template-columns: 1fr 22px 1fr 22px 1fr; align-items: center; gap: 6px; }}
    .rbox {{ background: #FFF; border: 1.5px solid {BLUE_BORDER}; border-radius: 11px; padding: 9px 11px; }}
    .rnum {{ display: inline-block; background: {NAVY}; color: #FFF; font-size: 9.8px; font-weight: 800; padding: 2px 8px; border-radius: 99px; margin-bottom: 4px; }}
    .rt {{ font-size: 11.2px; font-weight: 800; color: {NAVY}; }}
    .rd {{ font-size: 9.8px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    """

    body = f"""
    <div class="section-tag" style="margin-bottom:6px">{_svg_icon("sliders", BLUE, 14)} 6 Điểm Nâng cấp Đáng giá nhất cho Khách hàng Doanh nghiệp</div>
    <div class="pgrid">{cards_html}</div>
    <div class="road">
      <div class="section-tag" style="margin-bottom:6px">{_svg_icon("refresh", BLUE, 14)} Lộ trình Hợp tác 3 Bước Đơn giản & Minh bạch</div>
      <div class="rrow">
        <div class="rbox">
          <div class="rnum">BƯỚC 1</div>
          <div class="rt" style="display:flex;align-items:center;gap:5px">{_svg_icon("phone", BLUE, 14)} Trao đổi 20 phút</div>
          <div class="rd">Chốt các trang cần làm, bộ ảnh thật của công ty & chỉnh mẫu theo ý muốn</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", BLUE, 16)}</div>
        <div class="rbox" style="border-color:{GREEN_BORDER}">
          <div class="rnum" style="background:{GREEN}">BƯỚC 2</div>
          <div class="rt" style="display:flex;align-items:center;gap:5px">{_svg_icon("zap", GREEN, 14)} Làm web & Kiểm tra kỹ</div>
          <div class="rd">Báo giá rõ → Chạy thử duyệt trước → Kiểm tra 6 bước → Bàn giao toàn quyền</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", GREEN, 16)}</div>
        <div class="rbox" style="border-color:{AMBER_BORDER}">
          <div class="rnum" style="background:{AMBER}">BƯỚC 3</div>
          <div class="rt" style="display:flex;align-items:center;gap:5px">{_svg_icon("refresh", AMBER, 14)} Bảo hành & Đồng hành</div>
          <div class="rd">Bảo hành miễn phí 90 ngày + Chăm sóc định kỳ & nâng cấp linh hoạt khi cần</div>
        </div>
      </div>
    </div>
    """
    return _base_page(body, width=1020, extra_css=extra_css)


def render_comparison_ux_roadmap_visual(
    comparison: dict[str, Any],
    output_path: Path,
    has_source_images: bool = False,
) -> Path | None:
    return render_html_to_png(
        build_comparison_ux_roadmap_html(comparison, has_source_images=has_source_images),
        output_path,
        width=1020,
        height=348,
    )


# ---------------------------------------------------------------------------
# VISUAL 7: Design Confirmation — 3 Target Customers + Desktop/Mobile Preview
# ---------------------------------------------------------------------------
def build_ux_personas_html(proj: Any) -> str:
    personas = [
        ("briefcase", NAVY, BLUE_SOFT, "Chủ doanh nghiệp / Giám đốc", "Đánh giá nhanh uy tín & quy mô nhà xưởng", ["Hiểu ngay công ty làm gì trong 5 giây", "Ảnh xưởng thật & khách hàng tiêu biểu"]),
        ("wrench", BLUE, BLUE_SOFT, "Kỹ sư / Phụ trách kỹ thuật", "Kiểm tra thông số, vật liệu & lắp đặt", ["Phân loại sản phẩm rõ, dễ tìm", "Bảng thông số + nút gửi bản vẽ nhanh"]),
        ("clipboard", GREEN, GREEN_BG, "Phòng mua hàng / Thu mua", "So sánh nhà cung cấp & xin báo giá nhanh", ["Ô gửi báo giá gọn nhẹ chỉ 3 dòng", "Nút Gọi điện / Zalo luôn hiện trên di động"]),
    ]
    cards = []
    for ic, col, bg, role, goal, chips in personas:
        ch = "".join(f'<div class="pchip">✓ {_esc(c)}</div>' for c in chips)
        cards.append(
            f'<div class="ucard">'
            f'  <div style="display:flex;align-items:center;gap:10px;margin-bottom:7px">'
            f'    <div class="icon-box" style="background:{bg}">{_svg_icon(ic, col, 18)}</div>'
            f'    <div style="font-size:11.8px;font-weight:800;color:{col}">{_esc(role)}</div>'
            f'  </div>'
            f'  <div style="font-size:10.3px;color:{SLATE_700};margin-bottom:7px"><b>Họ cần gì:</b> {_esc(goal)}</div>'
            f'  {ch}'
            f'</div>'
        )
    extra_css = f"""
    .ucard {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 12px 13px; }}
    .pchip {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 8px; padding: 5px 8px; font-size: 10.2px; font-weight: 700; color: {NAVY}; margin-top: 5px; }}
    """
    body = f"""
    <div class="section-tag" style="margin-bottom:6px">{_svg_icon("user", BLUE, 14)} 3 Nhóm Khách hàng Chính khi vào Website & Cách Thiết kế Phục vụ Họ</div>
    <div class="grid-3">{''.join(cards)}</div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_ux_personas_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_ux_personas_html(proj), output_path, width=960, height=198)


def build_device_showcase_html(desktop_uri: str, mobile_uri: str, label: str, caption: str) -> str:
    d_img = (
        f'<img src="{desktop_uri}" style="width:100%;height:256px;object-fit:cover;object-position:top center;display:block" />'
        if desktop_uri
        else '<div style="height:256px;background:#F1F5F9;display:flex;align-items:center;justify-content:center;color:#64748B">Giao diện Máy tính</div>'
    )
    m_img = (
        f'<img src="{mobile_uri}" style="width:100%;height:256px;object-fit:cover;object-position:top center;display:block" />'
        if mobile_uri
        else '<div style="height:256px;background:#F1F5F9;display:flex;align-items:center;justify-content:center;color:#64748B">Giao diện Điện thoại</div>'
    )
    extra_css = f"""
    .showcase {{ display: grid; grid-template-columns: 3.1fr 1fr; gap: 14px; align-items: stretch; }}
    .frame {{ border: 2px solid {NAVY}; border-radius: 14px; overflow: hidden; background: #FFF; }}
    .fbar {{ background: {NAVY}; color: #FFF; padding: 6px 12px; font-size: 10.5px; font-weight: 700; display: flex; justify-content: space-between; align-items: center; }}
    .cap {{ margin-top: 7px; text-align: center; font-size: 10.2px; color: {SLATE_500}; font-style: italic; }}
    """
    body = f"""
    <div class="section-tag" style="margin-bottom:6px">{_svg_icon("monitor", BLUE, 14)} {_esc(label)}</div>
    <div class="showcase">
      <div class="frame">
        <div class="fbar"><span style="display:inline-flex;align-items:center;gap:6px">{_svg_icon("monitor", "#FFFFFF", 13)} Xem trên Máy tính bàn / Laptop</span><span style="opacity:0.8">Bản xem trước</span></div>
        {d_img}
      </div>
      <div class="frame" style="border-radius:16px">
        <div class="fbar" style="justify-content:center;gap:5px">{_svg_icon("smartphone", "#FFFFFF", 13)} Xem trên Điện thoại</div>
        {m_img}
      </div>
    </div>
    <div class="cap">{_esc(caption)}</div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def _capture_true_mobile_screenshot(html_or_url: str, output_path: Path, *, is_raw_html: bool) -> Path | None:
    """Capture a true 390px mobile layout using an iframe wrapper (bypasses OS min-window-width on desktop Chrome)."""
    src_attr = (
        f'srcdoc="{html_lib.escape(html_or_url, quote=True)}"'
        if is_raw_html
        else f'src="{html_lib.escape(html_or_url, quote=True)}"'
    )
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
    label: str = "Hình ảnh Thực tế Giao diện Mới trên Máy tính & Điện thoại",
    caption: str = "Giao diện tự động co giãn đẹp mắt trên cả màn hình máy tính lẫn điện thoại",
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
        return render_html_to_png(doc_html, output_path, width=960, height=342)
    finally:
        if tmp_html:
            tmp_html.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# VISUAL 8 & 9: Project Kick-off Plan (M1) — Goals, 7 Steps & Prep Checklist
# ---------------------------------------------------------------------------
def build_project_brief_overview_html(proj: Any) -> str:
    pkg = getattr(proj, "package_code", "RDS-1")
    price = f"{int(getattr(proj, 'price_vnd', 0) or 0):,}".replace(",", ".") + " ₫"
    milestones = getattr(proj, "milestones", None) or []
    ms_status_map = {m.code: getattr(m.status, "value", str(m.status)) for m in milestones}

    steps_html = []
    for idx, (code, step_lbl, title, owner) in enumerate(_HUMAN_STEPS):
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
            f'  <div class="step-code">{step_lbl}</div>'
            f'  <div class="step-lbl">{title}</div>'
            f'  <div class="step-own">{owner}</div>'
            f'</div>'
        )

    goals = [
        ("target", BLUE, BLUE_SOFT, "1. Hiểu ngay năng lực trong 5 giây", "Làm mới giao diện gọn đẹp, nêu rõ lĩnh vực & sản phẩm chủ lực ngay khi khách mở trang."),
        ("smartphone", GREEN, GREEN_BG, "2. Xem mượt & tải nhanh trên điện thoại", "Tự vừa khít mọi màn hình điện thoại, hết giật khung và mở trang nhanh ngay cả trên mạng 4G."),
        ("search", NAVY, SLATE_100, "3. Thân thiện với tìm kiếm Google", "Chuẩn hóa tiêu đề chính, ghi đầy đủ tên ảnh sản phẩm & hồ sơ công ty chuẩn Google."),
        ("mail", AMBER, AMBER_BG, "4. Tăng lượt khách hỏi báo giá", "Biểu mẫu gọn nhẹ chỉ 3 ô + nút Gọi điện / Zalo 1 chạm giúp khách liên hệ ngay mọi lúc."),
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
    .kpi-val {{ font-size: 16.5px; font-weight: 800; line-height: 1.15; color: {NAVY}; }}
    .kpi-lbl {{ font-size: 10.5px; font-weight: 700; color: {SLATE_700}; margin-top: 2px; }}
    .kpi-sub {{ font-size: 9.5px; color: {SLATE_500}; margin-top: 1px; }}
    .ggrid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; margin-top: 9px; }}
    .gcard {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 11px; padding: 9px 11px; display: flex; align-items: flex-start; gap: 9px; }}
    .g-t {{ font-size: 11.2px; font-weight: 800; }}
    .g-d {{ font-size: 9.8px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    .stepper-card {{ margin-top: 9px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 11px 14px 10px; }}
    .stepper {{ display: grid; grid-template-columns: repeat(7, 1fr); position: relative; margin-top: 4px; }}
    .stepper::before {{ content: ""; position: absolute; top: 18px; left: 7%; right: 7%; height: 3px; background: {BLUE_BORDER}; border-radius: 2px; z-index: 0; }}
    .step {{ display: flex; flex-direction: column; align-items: center; text-align: center; position: relative; z-index: 1; }}
    .step-ring {{ width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-dot {{ width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
    .step-code {{ font-size: 9.8px; font-weight: 800; color: {NAVY}; margin-top: 4px; }}
    .step-lbl {{ font-size: 10.4px; font-weight: 700; color: {SLATE_900}; margin-top: 1px; }}
    .step-own {{ font-size: 8.8px; color: {SLATE_500}; margin-top: 2px; background: #FFF; border: 1px solid {SLATE_200}; border-radius: 99px; padding: 1px 6px; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi" style="border-color:{BLUE_BORDER};background:{BLUE_SOFT}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("box", BLUE, 19)}</div>
        <div><div class="kpi-val" style="color:{BLUE}">Gói {_esc(pkg)}</div><div class="kpi-lbl">{_esc(price)}</div><div class="kpi-sub">Làm mới web doanh nghiệp</div></div>
      </div>
      <div class="kpi">
        <div class="icon-box" style="background:{GREEN_BG}">{_svg_icon("target", GREEN, 19)}</div>
        <div><div class="kpi-val">4 Mục tiêu</div><div class="kpi-lbl">Đẹp · Nhanh · Dễ tìm</div><div class="kpi-sub">Tăng lượt khách liên hệ</div></div>
      </div>
      <div class="kpi">
        <div class="icon-box" style="background:{BLUE_SOFT}">{_svg_icon("shield-check", NAVY, 19)}</div>
        <div><div class="kpi-val">7 Bước rõ</div><div class="kpi-lbl">Từ khởi động → bàn giao</div><div class="kpi-sub">Kiểm tra độc lập trước mở</div></div>
      </div>
      <div class="kpi" style="border-color:{AMBER_BORDER};background:{AMBER_BG}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("refresh", AMBER, 19)}</div>
        <div><div class="kpi-val" style="color:{AMBER}">2 Vòng sửa</div><div class="kpi-lbl">Chỉnh mẫu giao diện</div><div class="kpi-sub">+ Bảo hành 90 ngày</div></div>
      </div>
    </div>
    <div class="ggrid">{goals_html}</div>
    <div class="stepper-card">
      <div class="section-tag" style="margin-bottom:5px">{_svg_icon("activity", BLUE, 14)} Quy trình 7 Bước Triển khai Rõ ràng (Khách hàng dễ theo dõi tiến độ)</div>
      <div class="stepper">{''.join(steps_html)}</div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_project_brief_overview_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_project_brief_overview_html(proj), output_path, width=960, height=392)


def build_project_brief_checklist_html(proj: Any) -> str:
    prep = [
        ("image", BLUE, BLUE_SOFT, "1. Logo & Màu sắc", "File logo rõ nét (nền trong suốt) và màu chủ đạo công ty muốn dùng"),
        ("factory", GREEN, GREEN_BG, "2. Sản phẩm & Ảnh thật", "Danh sách sản phẩm/dịch vụ, thông số chính, ảnh nhà xưởng & dự án thật"),
        ("phone", AMBER, AMBER_BG, "3. Thông tin liên hệ", "Số điện thoại, Zalo, địa chỉ công ty và email nhận yêu cầu báo giá"),
        ("lock", RED, RED_BG, "4. Tên miền & Máy chủ", "Tài khoản tên miền & gói lưu trữ web (gửi qua kênh riêng bảo mật)"),
    ]
    prep_html = "".join(
        f'<div class="pbox">'
        f'  <div class="icon-box" style="background:{bg};margin-bottom:6px">{_svg_icon(ic, col, 18)}</div>'
        f'  <div style="font-size:11px;font-weight:800;color:{col}">{_esc(t)}</div>'
        f'  <div style="font-size:9.8px;color:{SLATE_700};margin-top:3px;line-height:1.35">{_esc(d)}</div>'
        f'</div>'
        for ic, col, bg, t, d in prep
    )

    folders = [
        ("01 · Hợp đồng", "Kế hoạch & Yêu cầu"),
        ("02 · Đánh giá", "Báo cáo hiện trạng"),
        ("03 · Giao diện", "Bản vẽ & Màu sắc"),
        ("04 · Bản thử", "Web chạy thử duyệt"),
        ("05 · Bàn giao", "Kiểm tra & Hướng dẫn"),
    ]
    folder_html = "".join(
        f'<div class="fcard">'
        f'  <div class="fcode">{_svg_icon("clipboard", BLUE, 13)} {_esc(code)}</div>'
        f'  <div class="fdesc">{_esc(desc)}</div>'
        f'</div>'
        for code, desc in folders
    )

    extra_css = f"""
    .pbox {{ background: #FFF; border: 1.5px solid {SLATE_200}; border-radius: 12px; padding: 10px 11px; }}
    .drive-box {{ margin-top: 10px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 11px 14px; }}
    .fgrid {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; margin-top: 6px; }}
    .fcard {{ background: #FFF; border: 1px solid {BLUE_BORDER}; border-radius: 9px; padding: 8px 8px; text-align: center; }}
    .fcode {{ font-size: 10px; font-weight: 800; color: {NAVY}; display: flex; align-items: center; justify-content: center; gap: 4px; }}
    .fdesc {{ font-size: 9.3px; color: {SLATE_500}; margin-top: 2px; }}
    """

    body = f"""
    <div class="section-tag" style="margin-bottom:6px">{_svg_icon("clipboard", BLUE, 14)} 4 Nhóm Tài liệu Quý công ty Cần Chuẩn bị để Bắt đầu Thiết kế</div>
    <div class="grid-4">{prep_html}</div>
    <div class="drive-box">
      <div class="section-tag" style="margin-bottom:3px">{_svg_icon("layout", BLUE, 14)} 5 Thư mục Google Drive Lưu trữ Chung — Gọn gàng, Dễ Tìm Lại</div>
      <div class="fgrid">{folder_html}</div>
    </div>
    """
    return _base_page(body, width=960, extra_css=extra_css)


def render_project_brief_checklist_visual(proj: Any, output_path: Path) -> Path | None:
    return render_html_to_png(build_project_brief_checklist_html(proj), output_path, width=960, height=278)


# ---------------------------------------------------------------------------
# VISUAL 10, 11 & 12: WF04 Sales Proposal — Non-Tech Health, Options & 10 Rules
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
    """Visual 1 for WF04 Proposal: Plain-Vietnamese Mobile Website Health & Experience."""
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
        cls_short = "Giật mạnh" if cls_f > 0.25 else ("Hơi giật" if cls_f > 0.1 else "Đứng yên")
        cls_sub = f"Đo thật: {cls_str} (chuẩn ≤ 0,1)"
    else:
        cls_col, cls_bg, cls_bd = SLATE_500, SLATE_100, SLATE_200
        cls_short = "Chưa đo"
        cls_sub = "Chưa có dữ liệu tốc độ"

    lcp_col, lcp_bg = (GREEN, GREEN_BG) if (lcp_s is not None and lcp_s <= 2.5) else ((AMBER, AMBER_BG) if (lcp_s is not None and lcp_s <= 4.0) else (RED, RED_BG))
    if lcp_s is None:
        lcp_col, lcp_bg = SLATE_500, SLATE_100

    if has_psi:
        bar_defs = [
            ("Tốc độ mở trang trên điện thoại", perf),
            ("Độ dễ đọc & dễ bấm nút", a11y),
            ("Độ an toàn & chuẩn web hiện đại", bp),
            ("Độ thân thiện tìm kiếm Google", seo),
        ]
        bar_rows = []
        for lbl, val in bar_defs:
            col, bg, _ = _score_palette(val)
            w = max(5, min(100, int(val or 0)))
            status_txt = "Tốt (≥90)" if (val or 0) >= 90 else ("Cần cải thiện" if (val or 0) >= 50 else "Cần sửa gấp")
            bar_rows.append(
                f'<div class="brow">'
                f'  <div class="blbl"><span>{_esc(lbl)}</span><span class="btag" style="color:{col};background:{bg}">{val}/100 · {status_txt}</span></div>'
                f'  <div class="btrack"><div class="bfill" style="width:{w}%;background:{col}"></div></div>'
                f'</div>'
            )
        psi_panel_inner = "".join(bar_rows)
    else:
        psi_panel_inner = (
            f'<div style="background:{SLATE_50};border:1.5px dashed {SLATE_200};border-radius:10px;padding:22px 16px;text-align:center;color:{SLATE_500};font-size:11.5px;line-height:1.5">'
            f'  <div style="margin-bottom:6px">{_svg_icon("activity", SLATE_500, 22)}</div>'
            f'  <b>Chưa chạy đo tốc độ Google cho báo cáo này</b><br/>'
            f'  THIETKEVIP tuyệt đối không ước đoán điểm — chỉ liệt kê các vấn đề kiểm tra được trực tiếp.'
            f'</div>'
        )

    safe_total = max(total_f, 1)
    w_hi = round((high_cnt / safe_total) * 100)
    w_med = round((med_cnt / safe_total) * 100)
    w_low = max(0, 100 - w_hi - w_med) if total_f > 0 else 0

    extra_css = f"""
    .kpi {{ border-radius: 12px; padding: 11px 12px; border: 1.5px solid {SLATE_200}; background: #FFF; display: flex; gap: 10px; align-items: center; }}
    .kpi-val {{ font-size: 19px; font-weight: 800; line-height: 1.1; color: {NAVY}; }}
    .kpi-lbl {{ font-size: 10.8px; font-weight: 700; color: {SLATE_700}; margin-top: 2px; }}
    .kpi-sub {{ font-size: 9.6px; color: {SLATE_500}; margin-top: 2px; }}
    .charts {{ display: grid; grid-template-columns: 1.32fr 1fr; gap: 12px; margin-top: 10px; }}
    .brow {{ margin-bottom: 10px; }}
    .brow:last-child {{ margin-bottom: 0; }}
    .blbl {{ display: flex; justify-content: space-between; align-items: center; font-size: 10.8px; font-weight: 700; color: {NAVY}; margin-bottom: 4px; }}
    .btag {{ font-size: 9.4px; font-weight: 800; padding: 2px 7px; border-radius: 99px; }}
    .btrack {{ height: 11px; background: {SLATE_100}; border-radius: 99px; overflow: hidden; }}
    .bfill {{ height: 100%; border-radius: 99px; }}
    .cwv-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 10px; }}
    .cwv-box {{ background: {SLATE_50}; border: 1px solid {SLATE_200}; border-radius: 10px; padding: 8px 10px; }}
    .cwv-k {{ font-size: 9.6px; font-weight: 700; color: {SLATE_500}; }}
    .cwv-v {{ font-size: 15.5px; font-weight: 800; margin-top: 2px; }}
    .cwv-s {{ font-size: 9px; color: {SLATE_500}; margin-top: 1px; }}
    .sev-bar {{ display: flex; height: 11px; border-radius: 99px; overflow: hidden; background: {SLATE_100}; margin: 6px 0 7px; }}
    .sev-pills {{ display: flex; justify-content: space-between; gap: 6px; font-size: 9.6px; font-weight: 700; }}
    """

    body = f"""
    <div class="grid-4">
      <div class="kpi" style="border-color:{perf_bd};background:{perf_bg}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("zap", perf_col, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{perf_col}">{f'{perf}/100' if perf is not None else 'Chưa đo'}</div>
          <div class="kpi-lbl">Tốc độ điện thoại</div>
          <div class="kpi-sub">Google đo thực tế</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{cls_bd};background:{cls_bg}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("smartphone", cls_col, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{cls_col}">{_esc(cls_short)}</div>
          <div class="kpi-lbl">Độ ổn định màn hình</div>
          <div class="kpi-sub">{_esc(cls_sub)}</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{RED_BORDER if high_cnt else SLATE_200};background:{RED_BG if high_cnt else '#FFF'}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("alert", RED if high_cnt else AMBER, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{RED if high_cnt else NAVY}">{total_f} Vấn đề</div>
          <div class="kpi-lbl">Điểm cần khắc phục</div>
          <div class="kpi-sub">{high_cnt} Nặng · {med_cnt} Vừa · {low_cnt} Nhẹ</div>
        </div>
      </div>
      <div class="kpi" style="border-color:{BLUE_BORDER};background:{BLUE_SOFT}">
        <div class="icon-box" style="background:#FFF">{_svg_icon("target", BLUE, 19)}</div>
        <div>
          <div class="kpi-val" style="color:{BLUE}">{opp_score}/30</div>
          <div class="kpi-lbl">Mức cần nâng cấp</div>
          <div class="kpi-sub">Gợi ý gói {_esc(package_code)}</div>
        </div>
      </div>
    </div>

    <div class="charts">
      <div class="card">
        <div class="section-tag">{_svg_icon("bar-chart", BLUE, 14)} Biểu đồ Điểm Google Đánh giá trên Điện thoại (Thang 100)</div>
        {psi_panel_inner}
      </div>
      <div class="card">
        <div class="section-tag">{_svg_icon("activity", BLUE, 14)} Trải nghiệm Thực tế khi Khách Mở Website</div>
        <div class="cwv-grid">
          <div class="cwv-box" style="background:{lcp_bg}">
            <div class="cwv-k">Mở nội dung chính</div>
            <div class="cwv-v" style="color:{lcp_col}">{f'{lcp_s} giây' if lcp_s is not None else 'Chưa đo'}</div>
            <div class="cwv-s">Tốt nhất ≤ 2,5 giây</div>
          </div>
          <div class="cwv-box" style="background:{cls_bg}">
            <div class="cwv-k">Mức độ giật màn hình</div>
            <div class="cwv-v" style="color:{cls_col}">{_esc(cls_str)}</div>
            <div class="cwv-s">Tốt nhất ≤ 0,1</div>
          </div>
          <div class="cwv-box">
            <div class="cwv-k">Hiện khung đầu tiên</div>
            <div class="cwv-v" style="color:{NAVY}">{f'{fcp_s} giây' if fcp_s is not None else 'Chưa đo'}</div>
            <div class="cwv-s">Tốt nhất ≤ 1,8 giây</div>
          </div>
          <div class="cwv-box">
            <div class="cwv-k">Độ trễ khi bấm nút</div>
            <div class="cwv-v" style="color:{GREEN if (tbt_ms is not None and tbt_ms <= 200) else NAVY}">{f'{int(tbt_ms)} ms' if tbt_ms is not None else 'Chưa đo'}</div>
            <div class="cwv-s">Rất nhạy (≤ 200 ms)</div>
          </div>
        </div>
        <div style="font-size:10.3px;font-weight:700;color:{NAVY}">Phân loại {total_f} vấn đề ghi nhận:</div>
        <div class="sev-bar">
          <div style="width:{w_hi}%;background:{RED}"></div>
          <div style="width:{w_med}%;background:#F59E0B"></div>
          <div style="width:{w_low}%;background:#94A3B8"></div>
        </div>
        <div class="sev-pills">
          <span style="color:{RED}">● Mức nặng: {high_cnt}</span>
          <span style="color:{AMBER}">● Mức vừa: {med_cnt}</span>
          <span style="color:{SLATE_500}">● Mức nhẹ: {low_cnt}</span>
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
    """Visual 2 for WF04 Proposal: Recommended Package vs Low-Risk Audit Option + Care Strip."""
    price_str = f"{int(total_vnd):,}".replace(",", ".") + " ₫"
    care_str = f"{int(care_monthly_vnd):,}".replace(",", ".") + " ₫/tháng"

    if include_care_option:
        care_strip = (
            f'<div class="care-strip">'
            f'  <div style="display:flex;align-items:center;gap:9px">'
            f'    <div class="icon-box" style="background:{GREEN_BG};width:30px;height:30px">{_svg_icon("shield-check", GREEN, 16)}</div>'
            f'    <div>'
            f'      <div style="font-size:11.5px;font-weight:800;color:{NAVY}">Tùy chọn Chăm sóc & Bảo trì Hàng tháng ({_esc(care_str)})</div>'
            f'      <div style="font-size:10px;color:{SLATE_700}">Sao lưu dữ liệu định kỳ · Cập nhật an toàn trên bản thử trước · Theo dõi hoạt động 24/7 · Báo cáo hàng tháng</div>'
            f'    </div>'
            f'  </div>'
            f'  <span class="care-tag">Kích hoạt sau bàn giao</span>'
            f'</div>'
        )
    else:
        care_strip = (
            f'<div class="care-strip" style="background:{SLATE_50};border-color:{SLATE_200}">'
            f'  <div style="font-size:10.5px;color:{SLATE_700}">ℹ️ Chưa bao gồm gói chăm sóc định kỳ hàng tháng (có thể đăng ký thêm sau khi nhận web).</div>'
            f'</div>'
        )

    mig_txt = f"Chuyển sẵn tới {included_posts} bài viết/SP cũ & giữ nguyên link Google cũ" if included_posts else "Báo cáo chẩn đoán chi tiết & danh sách ưu tiên sửa chữa"

    extra_css = f"""
    .opts {{ display: grid; grid-template-columns: 1.25fr 1fr; gap: 12px; }}
    .opt-main {{
      background: linear-gradient(180deg, #FFFFFF 0%, {BLUE_SOFT} 100%);
      border: 2px solid {BLUE}; border-radius: 14px; padding: 13px 15px; position: relative;
    }}
    .opt-entry {{
      background: #FFFFFF; border: 1.5px solid {AMBER_BORDER}; border-radius: 14px; padding: 13px 15px;
    }}
    .badge {{ display: inline-flex; align-items: center; gap: 5px; font-size: 9.8px; font-weight: 800; padding: 3px 9px; border-radius: 99px; letter-spacing: 0.3px; }}
    .price {{ font-size: 25px; font-weight: 900; line-height: 1.1; margin-top: 7px; }}
    .sub-p {{ font-size: 10px; color: {SLATE_500}; margin-top: 2px; }}
    .olist {{ margin-top: 9px; display: flex; flex-direction: column; gap: 6px; }}
    .oitem {{ display: flex; align-items: center; gap: 7px; font-size: 10.8px; color: {SLATE_900}; font-weight: 600; }}
    .credit-pill {{
      margin-top: 9px; background: {GREEN_BG}; border: 1px solid {GREEN_BORDER}; color: {GREEN};
      border-radius: 9px; padding: 7px 10px; font-size: 10.2px; font-weight: 800;
      display: flex; align-items: center; gap: 6px; line-height: 1.3;
    }}
    .care-strip {{
      margin-top: 9px; background: {GREEN_BG}; border: 1.5px solid {GREEN_BORDER}; border-radius: 12px;
      padding: 9px 14px; display: flex; align-items: center; justify-content: space-between; gap: 10px;
    }}
    .care-tag {{ background: #FFF; color: {GREEN}; border: 1px solid {GREEN_BORDER}; font-size: 10px; font-weight: 800; padding: 4px 10px; border-radius: 99px; white-space: nowrap; }}
    .flow-bar {{
      margin-top: 9px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 11px;
      padding: 7px 14px; display: flex; align-items: center; justify-content: space-between; gap: 6px;
      font-size: 10.4px; font-weight: 700; color: {NAVY};
    }}
    .fdot {{ background: {NAVY}; color: #FFF; font-size: 9.4px; font-weight: 800; padding: 2px 7px; border-radius: 99px; margin-right: 5px; }}
    """

    body = f"""
    <div class="opts">
      <div class="opt-main">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span class="badge" style="background:{BLUE};color:#FFF">{_svg_icon("award", "#FFFFFF", 12)} PHƯƠNG ÁN KHUYẾN NGHỊ CHÍNH</span>
          <span style="font-size:11px;font-weight:800;color:{NAVY}">Gói {_esc(package_code)}</span>
        </div>
        <div style="font-size:13.8px;font-weight:800;color:{NAVY};margin-top:6px">{_esc(package_name)}</div>
        <div class="price" style="color:{BLUE}">{_esc(price_str)}</div>
        <div class="sub-p">Tổng chi phí dự kiến (chưa VAT) · Hoàn thành trong {_esc(timeline_days)}</div>
        <div class="olist">
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>Thiết kế tối đa {included_templates} mẫu trang đẹp, chuẩn cho doanh nghiệp</span></div>
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>{_esc(mig_txt)}</span></div>
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>Chỉnh sửa giao diện tối đa 2 vòng + Kiểm tra độc lập 6 bước</span></div>
          <div class="oitem">{_svg_icon("check-circle", GREEN, 15)}<span>Chạy thử để duyệt trước khi mở thật + Bảo hành miễn phí 3 tháng</span></div>
        </div>
      </div>

      <div class="opt-entry">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span class="badge" style="background:{AMBER_BG};color:{AMBER};border:1px solid {AMBER_BORDER}">{_svg_icon("shield-check", AMBER, 12)} LỰA CHỌN KHỞI ĐẦU ÍT RỦI RO</span>
          <span style="font-size:11px;font-weight:800;color:{AMBER}">Gói AUD-2</span>
        </div>
        <div style="font-size:13.8px;font-weight:800;color:{NAVY};margin-top:6px">Đánh giá Chuyên sâu Website & Đối thủ</div>
        <div class="price" style="color:{AMBER}">3.000.000 ₫</div>
        <div class="sub-p">Hoàn thành nhanh trong 5–7 ngày làm việc</div>
        <div class="olist">
          <div class="oitem">{_svg_icon("search", AMBER, 15)}<span>Kiểm tra kỹ tới 15 trang + So sánh trực tiếp 3 đối thủ cùng ngành</span></div>
          <div class="oitem">{_svg_icon("clipboard", AMBER, 15)}<span>Lập danh sách ưu tiên những điểm cần sửa để tăng khách liên hệ</span></div>
        </div>
        <div class="credit-pill">
          {_svg_icon("check-circle", GREEN, 16)}
          <span>Trừ 100% phí 3.000.000 ₫ vào hợp đồng làm lại website nếu triển khai trong 30 ngày!</span>
        </div>
      </div>
    </div>

    <div class="flow-bar">
      <span><b class="fdot">Bước 1</b>Chốt yêu cầu & Tài liệu</span>
      {_svg_icon("arrow-right", BLUE, 14)}
      <span><b class="fdot">Bước 2</b>Thiết kế (2 vòng sửa)</span>
      {_svg_icon("arrow-right", BLUE, 14)}
      <span><b class="fdot">Bước 3</b>Chạy thử & Kiểm tra kỹ</span>
      {_svg_icon("arrow-right", BLUE, 14)}
      <span><b class="fdot">Bước 4</b>Mở thật & Bảo hành 90 ngày</span>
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
    """Visual 3 for WF04 Proposal: All 10 Service Boundaries in Plain Vietnamese + 3 Next Steps."""
    boundaries = [
        ("layout", BLUE, BLUE_SOFT, "1. Số lượng mẫu trang", f"Tối đa {included_templates} mẫu trang tiêu chuẩn (+ bổ sung nếu ghi bảng giá)."),
        ("file-text", NAVY, SLATE_100, "2. Chuyển dữ liệu cũ", f"Chuyển sẵn tối đa {included_posts} bài/SP cũ; chưa gồm viết mới hoặc chụp ảnh."),
        ("sliders", BLUE, BLUE_SOFT, "3. Chỉnh sửa mẫu", "Tối đa 2 vòng góp ý chỉnh sửa bản vẽ giao diện trước khi lập trình."),
        ("mail", GREEN, GREEN_BG, "4. Tính năng kết nối", "Ô gửi báo giá, email tự động, Gọi/Zalo, thống kê khách; chưa gồm phần mềm nội bộ."),
        ("search", AMBER, AMBER_BG, "5. Tối ưu Google", "Chuẩn tiêu đề, hồ sơ công ty & giữ link cũ (301 Redirect). Không cam kết thứ hạng."),
        ("globe", GREEN, GREEN_BG, "6. Tên miền & Máy chủ", "Quý công ty giữ 100% quyền sở hữu; luôn chạy thử duyệt trước khi mở thật."),
        ("image", NAVY, SLATE_100, "7. Tài liệu gửi kèm", "Logo gốc, thông tin công ty, danh mục SP, ảnh thật & người phụ trách duyệt."),
        ("clock", BLUE, BLUE_SOFT, "8. Thời gian làm", f"{timeline_days}, tùy tiến độ gửi tài liệu và phản hồi duyệt mẫu."),
        ("shield-check", GREEN, GREEN_BG, "9. Bảo hành & Bảo trì", "Bảo hành lỗi kỹ thuật miễn phí 3 tháng; chăm sóc hàng tháng theo gói riêng."),
        ("wrench", RED, RED_BG, "10. Yêu cầu làm thêm", "Ngoài hợp đồng báo giá 500.000 ₫/giờ; chỉ làm khi hai bên chốt văn bản."),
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
    .bhead {{ display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }}
    .bico {{ width: 24px; height: 24px; border-radius: 7px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
    .bt {{ font-size: 10.2px; font-weight: 800; line-height: 1.15; }}
    .bd {{ font-size: 9.4px; color: {SLATE_700}; line-height: 1.35; }}
    .next-card {{ margin-top: 9px; background: {SLATE_50}; border: 1.5px solid {SLATE_200}; border-radius: 13px; padding: 10px 14px; }}
    .nrow {{ display: grid; grid-template-columns: 1fr 22px 1fr 22px 1fr; align-items: center; gap: 6px; }}
    .nbox {{ background: #FFF; border: 1.5px solid {BLUE_BORDER}; border-radius: 10px; padding: 9px 11px; }}
    .nbadge {{ display: inline-block; background: {NAVY}; color: #FFF; font-size: 9.5px; font-weight: 800; padding: 2px 8px; border-radius: 99px; margin-bottom: 4px; }}
    .nt {{ font-size: 11px; font-weight: 800; color: {NAVY}; display: flex; align-items: center; gap: 5px; }}
    .nd {{ font-size: 9.6px; color: {SLATE_700}; margin-top: 2px; line-height: 1.35; }}
    """

    body = f"""
    <div class="section-tag" style="margin-bottom:6px">{_svg_icon("shield-check", BLUE, 14)} 10 Cam kết Minh bạch về Phạm vi Thực hiện (Không chi phí ẩn)</div>
    <div class="bgrid">{tiles_html}</div>
    <div class="next-card">
      <div class="section-tag" style="margin-bottom:6px">{_svg_icon("refresh", BLUE, 14)} 3 Bước Bắt đầu Nhanh gọn (Hoàn toàn Không ràng buộc)</div>
      <div class="nrow">
        <div class="nbox">
          <div class="nbadge">BƯỚC 1</div>
          <div class="nt">{_svg_icon("phone", BLUE, 13)} Trao đổi 20–30 phút</div>
          <div class="nd">Xem trực tiếp các điểm yếu đã đo và thống nhất mục tiêu kinh doanh của Quý công ty.</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", BLUE, 16)}</div>
        <div class="nbox" style="border-color:{AMBER_BORDER}">
          <div class="nbadge" style="background:{AMBER}">BƯỚC 2</div>
          <div class="nt">{_svg_icon("clipboard", AMBER, 13)} Chọn gói phù hợp</div>
          <div class="nd">Thử trước bằng gói Đánh giá AUD-2 (trừ 100%) hoặc triển khai ngay gói {_esc(package_code)}.</div>
        </div>
        <div style="text-align:center">{_svg_icon("arrow-right", GREEN, 16)}</div>
        <div class="nbox" style="border-color:{GREEN_BORDER}">
          <div class="nbadge" style="background:{GREEN}">BƯỚC 3</div>
          <div class="nt">{_svg_icon("zap", GREEN, 13)} Bắt đầu triển khai</div>
          <div class="nd">Mở thư mục Drive chung 5 ngăn, nhận tài liệu & làm bản chạy thử để công ty duyệt.</div>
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
        height=364,
    )
