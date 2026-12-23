"""Stage 1 (4-stage model): Redesign Demo Generator + Old-vs-New Comparison Report.

Flow:  extract_site_profile -> build_redesign_content (Gemini, grounded) -> render_demo_html
       -> (publish to Firebase Hosting preview channel, noindex, auto-expire)
       -> audit demo URL with the SAME audit engine -> compare_audits -> comparison report
       -> Founder Gate 1 (`send_redesign_demo`) before anything reaches the prospect.

Honesty rules (MP §31.8): never invent numbers, awards, testimonials, client logos or years in business.
Any fact not found on the source site is rendered as a visible placeholder `[Cần khách cung cấp]`.
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Literal
from urllib.parse import urljoin, urlparse

import httpx
from pydantic import BaseModel, Field, field_validator

from .audit_bridge import AuditExecutionError, _AUDIT_UA, _robots_allows, validate_public_url
from .models import (
    AgentId,
    ApprovalDecisionRequest,
    ApprovalStatus,
    Priority,
    TaskCreateRequest,
    utc_now_iso,
)

PLACEHOLDER = "[Cần khách cung cấp]"
DEFAULT_DEMO_MODEL = "gemini-3.5-flash-lite"
DEMO_TTL_DAYS = 30

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6})\b")


def _clean(s: str) -> str:
    s = _TAG_RE.sub(" ", s or "")
    s = html_lib.unescape(s).replace("\xa0", " ")
    return _WS_RE.sub(" ", s).strip()


def _uniq(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        k = it.lower()
        if it and k not in seen:
            seen.add(k)
            out.append(it)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# 1. Extract a grounded site profile (public content only)
# ---------------------------------------------------------------------------
def parse_site_profile(page_html: str, final_url: str) -> dict[str, Any]:
    body = re.sub(r"<(script|style|noscript|svg)[\s\S]*?</\1>", " ", page_html, flags=re.I)
    host = urlparse(final_url).hostname or ""

    def meta(name: str) -> str:
        m = re.search(rf"<meta[^>]+(?:name|property)=[\"']{re.escape(name)}[\"'][^>]*>", page_html, re.I)
        if not m:
            return ""
        c = re.search(r"content=[\"']([^\"']*)[\"']", m.group(0), re.I)
        return _clean(c.group(1)) if c else ""

    title = _clean((re.search(r"<title[^>]*>([\s\S]*?)</title>", page_html, re.I) or [None, ""])[1] or "")
    h1 = [_clean(x) for x in re.findall(r"<h1\b[^>]*>([\s\S]*?)</h1>", body, re.I)]
    h2h3 = [_clean(x) for x in re.findall(r"<h[23]\b[^>]*>([\s\S]*?)</h[23]>", body, re.I)]
    paras = [_clean(x) for x in re.findall(r"<p\b[^>]*>([\s\S]*?)</p>", body, re.I)]
    paras = [p for p in paras if 40 <= len(p) <= 600]

    nav_block = " ".join(re.findall(r"<(?:nav|header)\b[\s\S]*?</(?:nav|header)>", body, re.I))
    nav = [_clean(x) for x in re.findall(r"<a\b[^>]*>([\s\S]*?)</a>", nav_block, re.I)]
    nav = [n for n in nav if 2 <= len(n) <= 40]

    phones = re.findall(r"href=[\"']tel:([^\"']+)[\"']", page_html, re.I)
    phones += re.findall(r"(?<!\d)(0\d{2,3}[\s.-]?\d{3}[\s.-]?\d{3,4})(?!\d)", _clean(body))
    phones = _uniq([re.sub(r"[^\d+]", "", p) for p in phones if len(re.sub(r"\D", "", p)) >= 9], 3)
    emails = _uniq(re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", _clean(body)), 3)
    emails = [e for e in emails if not e.lower().endswith((".png", ".jpg", ".webp"))]
    zalo = _uniq(re.findall(r"(https?://zalo\.me/[\w/]+)", page_html, re.I), 1)

    addr = ""
    m = re.search(r"(?:Địa chỉ|Dia chi|Address|Trụ sở|VPGD|Văn phòng)\s*[:：]\s*([^<\n]{10,160})", _clean(body), re.I)
    if m:
        addr = m.group(1).strip(" .-|")
        addr = re.split(r"(?:Điện thoại|Hotline|Email|Tel|ĐT|Phone)\s*[:：]", addr, flags=re.I)[0].strip(" .-|,")

    logo = ""
    lm = re.search(r"<img\b[^>]*(?:class|id|alt|src)=[\"'][^\"']*logo[^\"']*[\"'][^>]*>", page_html, re.I)
    if lm:
        sm = re.search(r"src=[\"']([^\"']+)[\"']", lm.group(0), re.I)
        if sm:
            logo = urljoin(final_url, sm.group(1))

    theme = meta("theme-color")
    colors = [c.lower() for c in _HEX_RE.findall(page_html)]
    counts: dict[str, int] = {}
    for c in colors:
        r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
        if max(r, g, b) - min(r, g, b) < 40:  # skip greys / black / white
            continue
        counts[c] = counts.get(c, 0) + 1
    brand_colors = ([theme.lower()] if _HEX_RE.fullmatch(theme or "") else []) + [
        c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])
    ]

    site_name = meta("og:site_name")
    if not site_name and title:
        parts = [p.strip() for p in re.split(r"\s[|\-–—:]\s", title) if p.strip()]
        site_name = parts[0] if parts else title
    return {
        "final_url": final_url,
        "domain": host.removeprefix("www."),
        "site_name": site_name[:80] or host,
        "title": title,
        "description": meta("description"),
        "lang": (re.search(r"<html[^>]*\blang=[\"']([^\"']+)", page_html, re.I) or [None, ""])[1],
        "h1": _uniq(h1, 3),
        "headings": _uniq([h for h in h2h3 if 3 <= len(h) <= 120], 24),
        "paragraphs": _uniq(paras, 14),
        "nav": _uniq(nav, 12),
        "phones": phones,
        "emails": emails,
        "zalo": zalo[0] if zalo else "",
        "address": addr,
        "logo_url": logo,
        "brand_colors": _uniq(brand_colors, 4),
        "word_count": len(_clean(body).split()),
    }


def extract_site_profile(url: str, fetcher: Callable[[str], tuple[str, str]] | None = None) -> dict[str, Any]:
    clean_url = validate_public_url(url)
    if fetcher is None:
        allowed, note = _robots_allows(clean_url)
        if not allowed:
            raise AuditExecutionError(f"Blocked by robots.txt: {note}")
        try:
            resp = httpx.get(clean_url, headers={"user-agent": _AUDIT_UA}, timeout=25.0, follow_redirects=True)
        except Exception as exc:
            raise AuditExecutionError(f"Fetch failed: {exc}") from exc
        final_url = validate_public_url(str(resp.url))
        page_html = resp.text
    else:
        page_html, final_url = fetcher(clean_url)
    return parse_site_profile(page_html, final_url)


# ---------------------------------------------------------------------------
# 2. Redesign content (Gemini, grounded) with deterministic fallback
# ---------------------------------------------------------------------------
NICHE_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "manufacturing": {
        "label": "Sản xuất / Cơ khí / Công nghiệp",
        "buyer": "Phòng mua hàng, kỹ sư, chủ doanh nghiệp B2B",
        "sections": ["Năng lực sản xuất", "Sản phẩm / Dịch vụ", "Quy trình đặt hàng", "Ngành phục vụ", "Báo giá nhanh"],
        "cta": "Gửi bản vẽ / Yêu cầu báo giá",
    },
    "construction": {
        "label": "Xây dựng / Vật liệu / Nội thất",
        "buyer": "Chủ đầu tư, nhà thầu, kiến trúc sư",
        "sections": ["Dự án tiêu biểu", "Giải pháp", "Quy trình thi công", "Vật liệu", "Tư vấn"],
        "cta": "Nhận tư vấn & báo giá",
    },
    "services": {
        "label": "Dịch vụ B2B",
        "buyer": "Chủ doanh nghiệp, quản lý vận hành",
        "sections": ["Dịch vụ", "Lợi ích", "Quy trình", "Câu hỏi thường gặp", "Liên hệ"],
        "cta": "Đặt lịch tư vấn",
    },
}


def _niche_blueprint(niche: str | None) -> dict[str, Any]:
    n = (niche or "").lower()
    if any(k in n for k in ("manufact", "co_khi", "cokhi", "industrial", "san_xuat")):
        return NICHE_BLUEPRINTS["manufacturing"]
    if any(k in n for k in ("constr", "xay", "material", "interior", "noi_that")):
        return NICHE_BLUEPRINTS["construction"]
    return NICHE_BLUEPRINTS["services"]


def fallback_redesign_content(profile: dict[str, Any], niche: str | None = None) -> dict[str, Any]:
    bp = _niche_blueprint(niche)
    name = profile.get("site_name") or profile.get("domain") or "Doanh nghiệp"
    heads = profile.get("headings") or []
    paras = profile.get("paragraphs") or []
    services = [{"title": h, "desc": (paras[i] if i < len(paras) else PLACEHOLDER)[:220]} for i, h in enumerate(heads[:6])]
    if not services:
        services = [{"title": PLACEHOLDER, "desc": PLACEHOLDER}]
    hero = (profile.get("h1") or [profile.get("title") or name])[0]
    return {
        "source": "deterministic_fallback",
        "brand_name": name,
        "hero_title": hero[:110],
        "hero_subtitle": (profile.get("description") or (paras[0] if paras else PLACEHOLDER))[:240],
        "primary_cta": bp["cta"],
        "secondary_cta": "Gọi ngay",
        "value_props": [
            {"title": "Thông tin rõ ràng", "desc": "Khách hàng hiểu ngay doanh nghiệp làm gì và phù hợp với ai trong 5 giây đầu."},
            {"title": "Liên hệ một chạm", "desc": "Nút gọi, Zalo và form báo giá luôn sẵn sàng trên điện thoại."},
            {"title": "Tải nhanh trên di động", "desc": "Cấu trúc nhẹ, ưu tiên nội dung chính, đạt chuẩn Core Web Vitals."},
        ],
        "services": services,
        "process": [
            {"title": "Tiếp nhận yêu cầu", "desc": "Khách gửi nhu cầu qua form, Zalo hoặc điện thoại."},
            {"title": "Tư vấn & báo giá", "desc": "Phản hồi phương án và chi phí phù hợp."},
            {"title": "Thực hiện", "desc": "Triển khai theo tiến độ đã thống nhất."},
            {"title": "Bàn giao & hỗ trợ", "desc": "Nghiệm thu và hỗ trợ sau bàn giao."},
        ],
        "about": (paras[1] if len(paras) > 1 else PLACEHOLDER)[:500],
        "trust_points": [],
        "faq": [
            {"q": "Thời gian phản hồi báo giá bao lâu?", "a": PLACEHOLDER},
            {"q": "Doanh nghiệp phục vụ khu vực nào?", "a": PLACEHOLDER},
        ],
        "meta_title": f"{name} – {bp['label']}"[:65],
        "meta_description": (profile.get("description") or f"{name}: {bp['cta']}.")[:160],
        "industry_fit_notes": [f"Cấu trúc theo hành trình của {bp['buyer']}: {' → '.join(bp['sections'])}."],
    }


_CONTENT_SCHEMA_HINT = {
    "brand_name": "str",
    "hero_title": "str <= 90 ký tự, nêu rõ giá trị/dịch vụ chính",
    "hero_subtitle": "str <= 200 ký tự",
    "primary_cta": "str <= 30 ký tự",
    "secondary_cta": "str <= 20 ký tự",
    "value_props": [{"title": "str", "desc": "str"}],
    "services": [{"title": "str", "desc": "str"}],
    "process": [{"title": "str", "desc": "str"}],
    "about": "str <= 500 ký tự",
    "trust_points": ["str – CHỈ những điều có thật trong nguồn"],
    "faq": [{"q": "str", "a": "str"}],
    "meta_title": "str <= 60 ký tự",
    "meta_description": "str 120-160 ký tự",
    "industry_fit_notes": ["str – vì sao cấu trúc này phù hợp ngành"],
}


def build_redesign_content(
    profile: dict[str, Any],
    niche: str | None = None,
    llm: Callable[[str], str] | None = None,
    feedback: str = "",
    cta_override: str = "",
    previous_content: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate grounded Vietnamese redesign copy. Uses Gemini when a key exists, else fallback."""
    fallback = fallback_redesign_content(profile, niche)
    if cta_override.strip():
        fallback["primary_cta"] = cta_override.strip()[:40]
    if llm is None:
        key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        if not key:
            return fallback
        llm = _gemini_json_call
    bp = _niche_blueprint(niche)
    source = {k: profile.get(k) for k in ("site_name", "title", "description", "h1", "headings", "paragraphs", "nav", "address")}
    revision_block = ""
    if feedback.strip():
        prev_brief = ""
        if previous_content:
            prev_brief = f"\nBản demo trước đó (hero): {previous_content.get('hero_title', '')}\n"
        revision_block = (
            "\nYÊU CẦU THIẾT KẾ LẠI SAU KHI FOUNDER REVIEW (BẮT BUỘC ÁP DỤNG, NHƯNG VẪN KHÔNG ĐƯỢC BỊA SỐ LIỆU):\n"
            f"{feedback.strip()[:12000]}\n"
            + (f"- CTA chính ưu tiên: {cta_override.strip()}\n" if cta_override.strip() else "")
            + prev_brief
        )
    prompt = (
        "Bạn là chuyên gia UX writing cho website doanh nghiệp B2B Việt Nam.\n"
        f"Ngành: {bp['label']}. Khách mua chính: {bp['buyer']}. Cấu trúc gợi ý: {', '.join(bp['sections'])}.\n"
        "Viết lại nội dung trang chủ redesign bằng tiếng Việt, rõ ràng, thuyết phục, hướng chuyển đổi.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. CHỈ dùng sự kiện có trong NGUỒN. KHÔNG bịa số năm kinh nghiệm, số khách hàng, chứng nhận, giải thưởng, "
        "đánh giá, tên khách hàng, số liệu.\n"
        f"2. Thiếu thông tin thì ghi đúng chuỗi '{PLACEHOLDER}'.\n"
        "3. services: 3-6 mục lấy từ sản phẩm/dịch vụ trong nguồn. process: 4 bước. faq: 3-4 câu, câu trả lời chưa rõ thì dùng placeholder.\n"
        "4. Trả về DUY NHẤT một JSON object đúng schema sau:\n"
        f"{json.dumps(_CONTENT_SCHEMA_HINT, ensure_ascii=False)}\n"
        f"{revision_block}\n"
        f"NGUỒN (nội dung công khai từ {profile.get('final_url')}):\n{json.dumps(source, ensure_ascii=False)[:9000]}"
    )
    try:
        data = json.loads(_strip_code_fence(llm(prompt)))
        if not isinstance(data, dict) or not data.get("hero_title") or not data.get("services"):
            raise ValueError("LLM output missing required fields")
        merged = {**fallback, **{k: v for k, v in data.items() if k in _CONTENT_SCHEMA_HINT and v}}
        if cta_override.strip():
            merged["primary_cta"] = cta_override.strip()[:40]
        merged["source"] = "gemini"
        return apply_grounding_guard(merged, profile, fallback)
    except Exception as exc:  # never block the pipeline on LLM failure
        fallback["llm_error"] = str(exc)[:300]
        return fallback


def _norm_words(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 2]


def _is_grounded(text: str, corpus_words: set[str], threshold: float = 0.6) -> bool:
    words = _norm_words(text)
    if not words:
        return True
    return sum(1 for w in words if w in corpus_words) / len(words) >= threshold


def apply_grounding_guard(content: dict[str, Any], profile: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
    """Drop company claims (value props / trust points) whose wording is not supported by the source site."""
    corpus = " ".join(
        [profile.get("title") or "", profile.get("description") or "", profile.get("site_name") or ""]
        + list(profile.get("h1") or []) + list(profile.get("headings") or []) + list(profile.get("paragraphs") or [])
    )
    cw = set(_norm_words(corpus))
    removed: list[str] = []
    trust = []
    for t in content.get("trust_points") or []:
        (trust if _is_grounded(str(t), cw) else removed).append(str(t))
    content["trust_points"] = trust
    vps = []
    for vp in content.get("value_props") or []:
        if _is_grounded(str(vp.get("title", "")), cw):
            vps.append(vp)
        else:
            removed.append(str(vp.get("title")))
    # Keep at least 3 value props: top-up with neutral, verifiable UX benefits (not company claims)
    for fb in fallback["value_props"]:
        if len(vps) >= 3:
            break
        vps.append(fb)
    content["value_props"] = vps
    content["ungrounded_removed"] = removed
    return content


def _strip_code_fence(text: str) -> str:
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t


def _gemini_json_call(prompt: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")))
    model = (os.getenv("DEMO_MODEL") or os.getenv("ADK_MODEL") or DEFAULT_DEMO_MODEL).strip()
    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4),
    )
    return resp.text or ""


# ---------------------------------------------------------------------------
# 3. Render a fast, self-contained, noindex demo page
# ---------------------------------------------------------------------------
def _safe_color(colors: list[str]) -> str:
    for c in colors or []:
        if re.fullmatch(r"#[0-9a-fA-F]{6}", c or ""):
            r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            if lum < 150:  # dark enough for white text (contrast)
                return c
    return "#0b5394"


LAYOUT_EXTRA_CSS: dict[str, str] = {
    "b2b_classic": "",
    "modern_minimal": (
        ".hero{background:#f8fafc;color:var(--ink);border-bottom:1px solid #e2e8f0;padding:84px 0 72px}"
        ".hero h1{border-left:5px solid var(--b);padding-left:18px;letter-spacing:-.02em}"
        ".hero p{color:var(--mut);opacity:1}.hero .btn{background:var(--b);color:#fff;border-radius:999px}"
        ".hero .btn.o{background:transparent;color:var(--b);border-color:var(--b);border-radius:999px}"
        ".btn{border-radius:999px}.card,.vp{border-radius:16px;box-shadow:0 2px 10px rgba(15,23,42,.04)}"
    ),
    "industrial_bold": (
        "header{background:#0b1320;border-bottom:3px solid var(--b)}"
        "header .logo,header nav a{color:#f8fafc}"
        ".hero{background:linear-gradient(125deg,#0b1320 0%,#16243b 65%,var(--b) 100%);padding:80px 0 70px}"
        ".hero .btn{background:var(--b);color:#fff}.card{border-left:4px solid var(--b);border-radius:6px}"
        ".vp{background:#0f1d31;color:#f8fafc;border:0;border-top:4px solid var(--b)}.vp p{color:#cbd5e1}"
    ),
}


def render_demo_html(
    content: dict[str, Any],
    profile: dict[str, Any],
    expires_at: str,
    color_override: str = "",
    layout_style: str = "b2b_classic",
) -> str:
    e = lambda s: html_lib.escape(str(s or ""), quote=True)  # noqa: E731
    palette = ([color_override] if color_override else []) + list(profile.get("brand_colors") or [])
    brand = _safe_color(palette)
    extra_css = LAYOUT_EXTRA_CSS.get(layout_style, "")
    name = content.get("brand_name") or profile.get("site_name")
    phone = (profile.get("phones") or [""])[0]
    zalo = profile.get("zalo") or (f"https://zalo.me/{phone.lstrip('+')}" if phone else "")
    email = (profile.get("emails") or [""])[0]

    def cards(items: list[dict[str, str]], cls: str) -> str:
        return "".join(f'<article class="{cls}"><h3>{e(i.get("title"))}</h3><p>{e(i.get("desc"))}</p></article>' for i in items)

    steps = "".join(
        f'<li><span class="n">{n}</span><div><h3>{e(s.get("title"))}</h3><p>{e(s.get("desc"))}</p></div></li>'
        for n, s in enumerate(content.get("process") or [], 1)
    )
    faq = "".join(f"<details><summary>{e(f.get('q'))}</summary><p>{e(f.get('a'))}</p></details>" for f in content.get("faq") or [])
    trust = "".join(f"<li>{e(t)}</li>" for t in content.get("trust_points") or [])
    jsonld = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": name,
        "url": profile.get("final_url"),
        **({"telephone": phone} if phone else {}),
        **({"email": email} if email else {}),
        **({"address": profile.get("address")} if profile.get("address") else {}),
    }
    contact_lines = "".join(
        x
        for x in (
            f'<p>📞 <a href="tel:{e(phone)}">{e(phone)}</a></p>' if phone else "",
            f'<p>✉️ <a href="mailto:{e(email)}">{e(email)}</a></p>' if email else "",
            f"<p>📍 {e(profile.get('address'))}</p>" if profile.get("address") else "",
        )
    ) or f"<p>{PLACEHOLDER}</p>"
    return f"""<!doctype html>
<html lang="vi"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive">
<title>{e(content.get("meta_title"))}</title>
<meta name="description" content="{e(content.get("meta_description"))}">
<meta name="theme-color" content="{brand}">
<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")}</script>
<style>
:root{{--b:{brand};--ink:#14202b;--mut:#5b6875;--bg:#f6f8fa}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--ink);background:#fff}}
a{{color:var(--b)}}.w{{max-width:1120px;margin:auto;padding:0 20px}}
.demo{{background:#fff4d6;color:#7a5300;font-size:13px;text-align:center;padding:6px 12px}}
header{{position:sticky;top:0;background:#fff;border-bottom:1px solid #e6eaee;z-index:5}}
header .w{{display:flex;align-items:center;justify-content:space-between;height:60px}}
.logo{{font-weight:800;font-size:18px;color:var(--b);text-decoration:none}}
nav a{{margin-left:18px;color:var(--ink);text-decoration:none;font-size:15px}}
.btn{{display:inline-block;background:var(--b);color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600;border:0;font-size:16px;cursor:pointer}}
.btn.o{{background:transparent;color:var(--b);border:2px solid var(--b)}}
.hero{{background:linear-gradient(135deg,var(--b),#0d1b2a);color:#fff;padding:72px 0 64px}}
.hero h1{{font-size:clamp(28px,5vw,46px);line-height:1.2;margin:0 0 16px;max-width:820px}}
.hero p{{font-size:18px;opacity:.92;max-width:700px;margin:0 0 28px}}.hero .btn{{background:#fff;color:var(--b)}}.hero .btn.o{{background:transparent;color:#fff;border-color:#fff}}
section{{padding:60px 0}}section.alt{{background:var(--bg)}}h2{{font-size:clamp(24px,3.5vw,32px);margin:0 0 28px}}
.g{{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}}
.card,.vp{{background:#fff;border:1px solid #e3e8ed;border-radius:12px;padding:22px}}.card h3,.vp h3{{margin:0 0 8px;font-size:18px}}.card p,.vp p{{margin:0;color:var(--mut)}}
.vp{{border-top:4px solid var(--b)}}
ol.steps{{list-style:none;padding:0;display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}}
ol.steps li{{display:flex;gap:14px}}.n{{flex:0 0 36px;height:36px;border-radius:50%;background:var(--b);color:#fff;display:grid;place-items:center;font-weight:700}}
ol.steps h3{{margin:4px 0;font-size:17px}}ol.steps p{{margin:0;color:var(--mut)}}
details{{background:#fff;border:1px solid #e3e8ed;border-radius:10px;padding:14px 18px;margin-bottom:10px}}summary{{font-weight:600;cursor:pointer}}
.ct{{display:grid;gap:28px;grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}}
form{{display:grid;gap:12px}}label{{font-size:14px;font-weight:600}}input,textarea,select{{width:100%;padding:12px;border:1px solid #cfd6dd;border-radius:8px;font:inherit}}
footer{{background:#0d1b2a;color:#c9d3dc;padding:28px 0 90px;font-size:14px}}
.mbar{{position:fixed;bottom:0;left:0;right:0;display:none;gap:8px;padding:10px;background:#fff;box-shadow:0 -2px 12px rgba(0,0,0,.12);z-index:9}}.mbar a{{flex:1;text-align:center}}
@media(max-width:760px){{nav{{display:none}}.mbar{{display:flex}}section{{padding:44px 0}}}}
{extra_css}
</style></head>
<body>
<div class="demo">BẢN DEMO ĐỀ XUẤT do THIETKEVIP thực hiện từ nội dung công khai – không phải website chính thức của {e(name)}. Link riêng tư, hết hạn {e(expires_at[:10])}.</div>
<header><div class="w"><a class="logo" href="#top">{e(name)}</a>
<nav><a href="#dich-vu">Sản phẩm & Dịch vụ</a><a href="#quy-trinh">Quy trình</a><a href="#gioi-thieu">Giới thiệu</a><a href="#lien-he">Liên hệ</a></nav>
<a class="btn" href="#lien-he">{e(content.get("primary_cta"))}</a></div></header>
<main id="top">
<section class="hero"><div class="w"><h1>{e(content.get("hero_title"))}</h1><p>{e(content.get("hero_subtitle"))}</p>
<a class="btn" href="#lien-he">{e(content.get("primary_cta"))}</a> {f'<a class="btn o" href="tel:{e(phone)}">{e(content.get("secondary_cta"))}</a>' if phone else ""}</div></section>
<section><div class="w"><h2>Vì sao chọn {e(name)}</h2><div class="g">{cards(content.get("value_props") or [], "vp")}</div></div></section>
<section class="alt" id="dich-vu"><div class="w"><h2>Sản phẩm & Dịch vụ</h2><div class="g">{cards(content.get("services") or [], "card")}</div></div></section>
<section id="quy-trinh"><div class="w"><h2>Quy trình làm việc</h2><ol class="steps">{steps}</ol></div></section>
<section class="alt" id="gioi-thieu"><div class="w"><h2>Giới thiệu</h2><p>{e(content.get("about"))}</p>{f"<ul>{trust}</ul>" if trust else ""}</div></section>
<section><div class="w"><h2>Câu hỏi thường gặp</h2>{faq}</div></section>
<section class="alt" id="lien-he"><div class="w ct"><div><h2>{e(content.get("primary_cta"))}</h2>{contact_lines}</div>
<form onsubmit="alert('Đây là bản demo – form sẽ kết nối email/CRM khi triển khai chính thức.');return false">
<label for="f1">Họ tên</label><input id="f1" name="name" autocomplete="name" required>
<label for="f2">Số điện thoại / Zalo</label><input id="f2" name="phone" type="tel" autocomplete="tel" required>
<label for="f3">Nhu cầu</label><textarea id="f3" name="need" rows="3"></textarea>
<button class="btn" type="submit">{e(content.get("primary_cta"))}</button></form></div></section>
</main>
<footer><div class="w">© {datetime.now(timezone.utc).year} {e(name)} · Demo redesign bởi <a href="https://thietkevip.com" style="color:#fff">THIETKEVIP</a> · Nội dung lấy từ {e(profile.get("domain"))}</div></footer>
<div class="mbar">{f'<a class="btn" href="tel:{e(phone)}">📞 Gọi</a>' if phone else ""}{f'<a class="btn o" href="{e(zalo)}" rel="nofollow">Zalo</a>' if zalo else ""}<a class="btn o" href="#lien-he">Báo giá</a></div>
</body></html>
"""


# ---------------------------------------------------------------------------
# 4. Compare old vs new using the SAME audit engine output
# ---------------------------------------------------------------------------
_SEV_W = {"critical": 30, "high": 15, "medium": 7, "low": 2}
DEMO_INTENTIONAL_FINDINGS = {"SEO-NOINDEX"}


def _audit_summary(audit: dict[str, Any] | None) -> dict[str, Any]:
    audit = audit or {}
    psi = audit.get("psi") or {}
    fnd = audit.get("findings") or []
    sev: dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in fnd:
        s = f.get("severity", "low")
        sev[s] = sev.get(s, 0) + 1
    m = psi.get("metrics") or {}
    return {
        "url": audit.get("final_url") or audit.get("url"),
        "psi_available": bool(psi) and not psi.get("skipped"),
        "psi_reason": psi.get("reason"),
        "scores": psi.get("scores") or {},
        "lcp_s": round(m["lcpMs"] / 1000, 2) if isinstance(m.get("lcpMs"), (int, float)) else None,
        "cls": round(m["cls"], 3) if isinstance(m.get("cls"), (int, float)) else None,
        "tbt_ms": round(m["tbtMs"]) if isinstance(m.get("tbtMs"), (int, float)) else None,
        "metrics_text": psi.get("metricsText"),
        "findings_total": len(fnd),
        "findings_by_severity": sev,
        "severity_points": sum(_SEV_W.get(f.get("severity"), 0) for f in fnd),
        "finding_ids": sorted({str(f.get("id")) for f in fnd}),
        "findings": [{"id": f.get("id"), "severity": f.get("severity"), "issue": f.get("issue") or f.get("title")} for f in fnd],
    }


def compare_audits(old: dict[str, Any] | None, new: dict[str, Any] | None) -> dict[str, Any]:
    o, n = _audit_summary(old), _audit_summary(new)
    # The demo is deliberately noindex (private preview). Exclude that finding from scoring, disclose it separately.
    intentional = [f for f in n["findings"] if f["id"] in DEMO_INTENTIONAL_FINDINGS]
    if intentional:
        n["findings"] = [f for f in n["findings"] if f["id"] not in DEMO_INTENTIONAL_FINDINGS]
        n["finding_ids"] = sorted({str(f["id"]) for f in n["findings"]})
        n["findings_total"] = len(n["findings"])
        n["severity_points"] = sum(_SEV_W.get(f.get("severity"), 0) for f in n["findings"])
        for f in intentional:
            n["findings_by_severity"][f["severity"]] -= 1
    score_rows = []
    for k in ("performance", "accessibility", "best-practices", "seo"):
        ov, nv = o["scores"].get(k), n["scores"].get(k)
        score_rows.append({"metric": k, "old": ov, "new": nv, "delta": (nv - ov) if isinstance(ov, int) and isinstance(nv, int) else None})
    for k, label in (("lcp_s", "LCP (s)"), ("cls", "CLS"), ("tbt_ms", "TBT (ms)")):
        ov, nv = o[k], n[k]
        score_rows.append({"metric": label, "old": ov, "new": nv, "delta": round(nv - ov, 3) if ov is not None and nv is not None else None})
    resolved = sorted(set(o["finding_ids"]) - set(n["finding_ids"]))
    remaining = sorted(set(o["finding_ids"]) & set(n["finding_ids"]))
    introduced = sorted(set(n["finding_ids"]) - set(o["finding_ids"]))
    return {
        "old": o,
        "new": n,
        "score_rows": score_rows,
        "resolved_finding_ids": resolved,
        "remaining_finding_ids": remaining,
        "new_finding_ids": introduced,
        "severity_points_old": o["severity_points"],
        "severity_points_new": n["severity_points"],
        "evidence_type": "measured" if (o["psi_available"] or n["psi_available"]) else "static_html_only",
        "intentional_demo_findings": [f["id"] for f in intentional],
    }


def _fmt(v: Any) -> str:
    return "n/a" if v is None else str(v)


BENEFIT_BY_FINDING = {
    "MOB-VIEWPORT": "Hiển thị đúng trên điện thoại – nơi phần lớn khách B2B tra cứu nhà cung cấp lần đầu.",
    "CRO-NO-FORM": "Khách không muốn gọi điện vẫn có thể để lại yêu cầu báo giá → thêm kênh tạo lead.",
    "CRO-NO-CONTACT": "Có kênh liên hệ trực tiếp (gọi/Zalo/form) → giảm mất khách tiềm năng.",
    "SEO-SCHEMA": "Google hiểu rõ thông tin doanh nghiệp (tên, điện thoại, địa chỉ).",
    "SEO-DESC-MISSING": "Đoạn mô tả trên Google được kiểm soát, rõ lời mời liên hệ.",
    "SEO-H1-MISSING": "Thông điệp chính rõ ràng ngay đầu trang.",
    "SEO-H1-MULTI": "Cấu trúc tiêu đề rõ, dễ đọc cho người và Google.",
    "CWV-LCP-POOR": "Nội dung chính hiện nhanh → giảm tỷ lệ thoát trên di động.",
    "CWV-CLS-POOR": "Bố cục không nhảy khi tải → dễ bấm, chuyên nghiệp hơn.",
    "A11Y-LANG": "Khai báo ngôn ngữ tiếng Việt chuẩn.",
    "A11Y-IMG-ALT": "Hình ảnh có mô tả, tốt cho SEO hình ảnh và khả năng truy cập.",
    "SEO-CANONICAL": "Tránh trùng lặp URL trên Google.",
}


def render_comparison_markdown(
    profile: dict[str, Any],
    content: dict[str, Any],
    comparison: dict[str, Any],
    demo_url: str,
    niche: str | None = None,
) -> str:
    bp = _niche_blueprint(niche)
    o, n = comparison["old"], comparison["new"]
    rows = "\n".join(
        f"| {r['metric']} | {_fmt(r['old'])} | {_fmt(r['new'])} | {_fmt(r['delta'])} |" for r in comparison["score_rows"]
    )
    old_issues = "\n".join(f"- **[{f['severity']}] {f['issue']}** (`{f['id']}`)" for f in o["findings"]) or "- Không ghi nhận lỗi tự động."
    resolved = comparison["resolved_finding_ids"]
    benefits = "\n".join(f"- {BENEFIT_BY_FINDING[i]}" for i in resolved if i in BENEFIT_BY_FINDING) or "- (Chưa có lợi ích đo được tự động.)"
    remaining = ", ".join(f"`{i}`" for i in comparison["remaining_finding_ids"]) or "không"
    introduced = ", ".join(f"`{i}`" for i in comparison["new_finding_ids"]) or "không"
    services = "\n".join(f"- {s.get('title')}" for s in content.get("services") or [])
    fit = "\n".join(f"- {x}" for x in content.get("industry_fit_notes") or [])
    placeholders = json.dumps(content, ensure_ascii=False).count(PLACEHOLDER)
    display_name = content.get("brand_name") or profile.get("site_name") or profile.get("domain")
    return f"""# Báo cáo so sánh: Website hiện tại vs Bản Redesign Demo – {display_name}

- **Website hiện tại:** {profile.get('final_url')}
- **Bản demo đề xuất:** {demo_url}
- **Ngày đo:** {utc_now_iso()[:10]} · Công cụ: THIETKEVIP Audit Engine + Google PageSpeed Insights (Mobile) · Loại bằng chứng: `{comparison['evidence_type']}`
- **Ngành:** {bp['label']} · Khách mua chính: {bp['buyer']}

> Mọi chỉ số dưới đây được đo thật bằng cùng một công cụ trên cả hai phiên bản. Bản demo là trang chủ tĩnh dựng từ nội dung công khai; phiên bản chính thức sẽ bổ sung hình ảnh thật, trang con và kết nối form.

## 1. Bảng điểm (Mobile)

| Chỉ số | Hiện tại | Demo mới | Chênh lệch |
|---|---|---|---|
{rows}
| Số lỗi phát hiện | {o['findings_total']} | {n['findings_total']} | {n['findings_total'] - o['findings_total']} |
| Điểm rủi ro (càng thấp càng tốt) | {comparison['severity_points_old']} | {comparison['severity_points_new']} | {comparison['severity_points_new'] - comparison['severity_points_old']} |

## 2. Hạn chế của website hiện tại

{old_issues}

## 3. Cải tiến trong bản redesign

- Đã khắc phục **{len(resolved)}** nhóm lỗi: {", ".join(f"`{i}`" for i in resolved) or "không"}.
- Còn lại cần xử lý ở bản chính thức: {remaining}. Lỗi mới phát sinh ở demo: {introduced}.
- Cấu trúc trang mới: Hero rõ giá trị → Lý do chọn → Sản phẩm/Dịch vụ → Quy trình → Giới thiệu → FAQ → Form báo giá; thanh gọi/Zalo cố định trên di động.
- Dữ liệu có cấu trúc (JSON-LD Organization), 1 thẻ H1, meta description, `lang="vi"`, viewport chuẩn.

**Danh mục sản phẩm/dịch vụ trình bày lại:**
{services}

## 4. Lợi ích kinh doanh

{benefits}

## 5. Mức độ phù hợp với hoạt động kinh doanh

{fit}

## 6. Giới hạn & minh bạch

- Bản demo chưa dùng hình ảnh/logo gốc (tránh vấn đề bản quyền); bản chính thức sẽ dùng tư liệu do doanh nghiệp cung cấp.
- Có **{placeholders}** vị trí `{PLACEHOLDER}` – thông tin chưa có trên website hiện tại, cần doanh nghiệp bổ sung (không tự bịa).
- Link demo `noindex`, riêng tư và tự hết hạn; sẽ gỡ ngay nếu doanh nghiệp yêu cầu. Vì demo chủ đích chặn Google index nên điểm **SEO của bản demo bị thấp hơn thực tế** (không tính lỗi `SEO-NOINDEX` vào điểm rủi ro); bản chính thức sẽ mở index.

## 7. Bước tiếp theo đề xuất

1. Trao đổi 20 phút để thống nhất phạm vi (số trang, nội dung, tính năng).
2. Báo giá chính thức → triển khai website trên nền demo đã duyệt → kiểm thử → bàn giao.
3. Gói quản lý & bảo trì hàng tháng sau bàn giao.

*THIETKEVIP AI AGENCY · https://thietkevip.com · Hotline/Zalo: 0908 253 547*
"""


# ---------------------------------------------------------------------------
# 5. Service orchestration (Firestore `demo_packs/` + Gate 1)
# ---------------------------------------------------------------------------
def demo_pack_id(domain: str, version: int = 1) -> str:
    return "DEMO-" + hashlib.sha256(f"stage1:{domain}:v{version}".encode()).hexdigest()[:12]


def render_demo_outreach_draft_markdown(
    profile: dict[str, Any],
    comparison: dict[str, Any],
    demo_url: str,
    brand_name: str = "",
) -> str:
    name = brand_name or profile.get("site_name") or profile.get("domain") or "Quý công ty"
    domain = profile.get("domain") or ""
    o, n = comparison["old"], comparison["new"]
    old_perf = o["scores"].get("performance")
    new_perf = n["scores"].get("performance")
    perf_line = (
        f"- Điểm tốc độ Mobile (Google PageSpeed Insights): **{old_perf}/100 → {new_perf}/100**"
        if isinstance(old_perf, int) and isinstance(new_perf, int)
        else f"- Số lỗi kỹ thuật phát hiện tự động: **{o['findings_total']} → {n['findings_total']}**"
    )
    resolved_cnt = len(comparison.get("resolved_finding_ids") or [])
    return f"""Kính gửi Anh/Chị đại diện **{name}**,

Em đại diện **THIETKEVIP** (đơn vị phân tích & thiết kế lại website cho doanh nghiệp B2B tại Việt Nam). Sau khi rà soát công khai website **`https://{domain}`**, đội ngũ em đã dựng sẵn **một bản Redesign Demo riêng tư** dựa trên chính thông tin công khai của Quý công ty để Anh/Chị có thể trải nghiệm trực tiếp trước khi cân nhắc hợp tác:

- **Link bản Redesign Demo (riêng tư, noindex):** {demo_url}
- **Báo cáo so sánh Website hiện tại vs Demo mới (đo bằng cùng công cụ):** {{{{PROPOSAL_DOC_URL}}}}

**Tóm tắt điểm cải thiện đo được:**
{perf_line}
- Đã xử lý **{resolved_cnt}** nhóm hạn chế kỹ thuật/chuyển đổi trên giao diện di động (viewport, cấu trúc nội dung, form nhận báo giá & nút gọi/Zalo một chạm).

Bản demo được tạo hoàn toàn miễn phí và không ràng buộc. Nếu Anh/Chị thấy hướng tiếp cận này phù hợp, em xin phép trao đổi 15–20 phút để thống nhất phạm vi triển khai chính thức. Nếu Quý công ty muốn gỡ link demo sớm hơn thời hạn 30 ngày, chỉ cần phản hồi email này để bên em gỡ ngay lập tức.

Trân trọng,  
**THIETKEVIP AI AGENCY**  
Website: https://thietkevip.com · Hotline/Zalo: 0908 253 547

*Ghi chú minh bạch: Email được gửi tới kênh liên hệ doanh nghiệp công khai. Nếu Anh/Chị không có nhu cầu nhận thông tin tương tự, vui lòng phản hồi "Từ chối" để chúng em gỡ khỏi danh sách ngay lập tức.*
"""


class DemoRedesignRequest(BaseModel):
    feedback: str = Field(min_length=5, max_length=20000)
    color_override: str = Field(default="", max_length=16)
    layout_style: Literal["b2b_classic", "modern_minimal", "industrial_bold"] = "b2b_classic"
    cta_override: str = Field(default="", max_length=120)
    refetch_source: bool = True

    @field_validator("color_override")
    @classmethod
    def valid_hex_or_empty(cls, v: str) -> str:
        s = (v or "").strip()
        if s and not re.fullmatch(r"#[0-9a-fA-F]{6}", s):
            raise ValueError("color_override phải là mã hex dạng #RRGGBB hoặc để trống")
        return s


class DemoService:
    def __init__(self, store: Any, orchestrator: Any, out_root: Path | None = None) -> None:
        self.store = store
        self.orchestrator = orchestrator
        self.out_root = out_root or Path(__file__).resolve().parents[1] / "demo_build" / "packs"

    def build(
        self,
        url: str,
        niche: str | None = None,
        lead_id: str | None = None,
        version: int = 1,
        old_audit: dict[str, Any] | None = None,
        profile: dict[str, Any] | None = None,
        llm: Callable[[str], str] | None = None,
        color_override: str = "",
        layout_style: str = "b2b_classic",
        feedback: str = "",
        cta_override: str = "",
    ) -> dict[str, Any]:
        profile = profile or extract_site_profile(url)
        pid = demo_pack_id(profile["domain"], version)
        existing = self.store.get_demo_pack(pid)
        if existing and existing.get("status") not in ("built", None):
            return {"deduplicated": True, "pack": existing}
        content = build_redesign_content(
            profile, niche=niche, llm=llm, feedback=feedback, cta_override=cta_override
        )
        expires = (datetime.now(timezone.utc) + timedelta(days=DEMO_TTL_DAYS)).isoformat()
        page = render_demo_html(content, profile, expires, color_override=color_override, layout_style=layout_style)
        local_path = ""
        try:
            out_dir = self.out_root / pid
            out_dir.mkdir(parents=True, exist_ok=True)
            html_file = out_dir / "index.html"
            html_file.write_text(page, encoding="utf-8")
            local_path = str(html_file)
        except OSError:
            local_path = ""
        pack = {
            "id": pid,
            "schema": "demo_pack/v1",
            "stage": 1,
            "domain": profile["domain"],
            "source_url": profile["final_url"],
            "lead_id": lead_id,
            "niche": niche,
            "version": version,
            "layout_style": layout_style,
            "color_override": color_override,
            "revision_feedback": feedback,
            "channel_id": f"d-{pid[5:13].lower()}-{secrets.token_hex(3)}",
            "content_source": content.get("source"),
            "content": content,
            "html_content": page,
            "preview_path": f"/stage1/demo-packs/{pid}/preview",
            "profile": {k: profile.get(k) for k in ("site_name", "title", "description", "phones", "emails", "address", "brand_colors", "word_count")},
            "old_audit_id": (old_audit or {}).get("audit_id"),
            "local_path": local_path,
            "demo_url": "",
            "expires_at": expires,
            "status": "built",
            "created_by": "A06",
            "created_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
        }
        self.store.put_demo_pack(pid, pack)
        self.store.append_event({"timestamp": pack["created_at"], "type": "demo.built", "severity": "info", "actor": "A06", "target_ref": pid, "details": f"{profile['domain']} v{version} ({layout_style})"})
        return {"deduplicated": False, "pack": pack}

    def request_redesign(
        self,
        pack_id: str,
        req: DemoRedesignRequest,
        llm: Callable[[str], str] | None = None,
        fetcher: Callable[[str], tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        """After Founder reviews a demo, supersede v(N) and generate a grounded redesigned v(N+1) with a new Gate 1."""
        old_pack = self.store.get_demo_pack(pack_id)
        if old_pack is None:
            raise KeyError(f"Demo pack {pack_id} not found")

        domain = old_pack["domain"]
        same_domain = [p for p in self.store.all_demo_packs() if p.get("domain") == domain]
        max_ver = max([int(p.get("version") or 1) for p in same_domain] + [int(old_pack.get("version") or 1)])
        next_ver = max_ver + 1
        new_pid = demo_pack_id(domain, next_ver)
        now = utc_now_iso()

        # 1) Supersede old pending Gate 1 cleanly (immutable audit trail)
        brief_one_line = " ".join(req.feedback.split())
        old_apr_id = old_pack.get("approval_id")
        if old_apr_id:
            old_apr = self.store.get_approval(old_apr_id)
            if old_apr is not None and old_apr.status == ApprovalStatus.PENDING:
                self.orchestrator.decide_approval(
                    old_apr_id,
                    ApprovalDecisionRequest(
                        actor="founder",
                        decision=ApprovalStatus.REJECTED,
                        note=f"Yêu cầu thiết kế lại sang {new_pid} (v{next_ver}): {brief_one_line[:180]}",
                    ),
                )

        # Reload old_pack after approval propagation so revision_requested takes precedence
        old_pack = self.store.get_demo_pack(pack_id) or old_pack
        old_pack["status"] = "revision_requested"
        old_pack["superseded_by"] = new_pid
        old_pack["revision_note"] = brief_one_line[:300]
        old_pack["updated_at"] = now
        self.store.put_demo_pack(pack_id, old_pack)

        # 2) Build rich grounded profile (re-fetch public site if enabled, fallback to cached profile)
        cached_prof = {
            **(old_pack.get("profile") or {}),
            "domain": domain,
            "final_url": old_pack.get("source_url") or f"https://{domain}",
        }
        profile = cached_prof
        if req.refetch_source:
            try:
                profile = extract_site_profile(cached_prof["final_url"], fetcher=fetcher)
                if not profile.get("site_name") and cached_prof.get("site_name"):
                    profile["site_name"] = cached_prof["site_name"]
            except Exception:
                profile = cached_prof

        # 3) Generate grounded v(N+1) copy & redesigned HTML
        content = build_redesign_content(
            profile,
            niche=old_pack.get("niche"),
            llm=llm,
            feedback=req.feedback,
            cta_override=req.cta_override,
            previous_content=old_pack.get("content"),
        )
        expires = (datetime.now(timezone.utc) + timedelta(days=DEMO_TTL_DAYS)).isoformat()
        page = render_demo_html(
            content,
            profile,
            expires,
            color_override=req.color_override,
            layout_style=req.layout_style,
        )
        preview_path = f"/stage1/demo-packs/{new_pid}/preview"
        local_path = ""
        try:
            out_dir = self.out_root / new_pid
            out_dir.mkdir(parents=True, exist_ok=True)
            html_file = out_dir / "index.html"
            html_file.write_text(page, encoding="utf-8")
            local_path = str(html_file)
        except OSError:
            local_path = ""

        # 4) Open fresh Gate 1 for Founder to review the redesigned version
        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=old_pack.get("lead_id"),
                from_agent=AgentId.A06,
                to_agent=AgentId.A10,
                task_type="send_redesign_demo",
                priority=Priority.HIGH,
                input_reference=preview_path,
                expected_output="founder_approved_redesigned_demo_v" + str(next_ver),
                acceptance_criteria=["founder_feedback_addressed", "metrics_measured_not_fabricated", "demo_noindex_private"],
                idempotency_key=f"stage1:{new_pid}",
                requires_approval_action="send_redesign_demo",
                approval_impact=f"[Bản v{next_ver} · {req.layout_style}] Thiết kế lại demo cho {domain} theo góp ý Founder: {brief_one_line[:140]}",
            )
        )

        new_pack = {
            "id": new_pid,
            "schema": "demo_pack/v1",
            "stage": 1,
            "domain": domain,
            "source_url": profile["final_url"],
            "lead_id": old_pack.get("lead_id"),
            "niche": old_pack.get("niche"),
            "version": next_ver,
            "parent_pack_id": pack_id,
            "layout_style": req.layout_style,
            "color_override": req.color_override,
            "cta_override": req.cta_override,
            "revision_feedback": req.feedback.strip(),
            "channel_id": f"d-{new_pid[5:13].lower()}-{secrets.token_hex(3)}",
            "content_source": content.get("source"),
            "content": content,
            "html_content": page,
            "preview_path": preview_path,
            "profile": {k: profile.get(k) for k in ("site_name", "title", "description", "phones", "emails", "address", "brand_colors", "word_count")},
            "old_audit_id": old_pack.get("old_audit_id"),
            "local_path": local_path,
            "demo_url": "",
            "report_doc_url": "",
            "expires_at": expires,
            "approval_id": task.approval_id,
            "task_id": task.task_id,
            "status": "awaiting_founder_approval",
            "created_by": "A06",
            "created_at": now,
            "updated_at": now,
        }
        self.store.put_demo_pack(new_pid, new_pack)
        self.store.append_event({
            "timestamp": now,
            "type": "demo.redesign_created",
            "severity": "high",
            "actor": "founder",
            "target_ref": new_pid,
            "details": f"Superseded {pack_id} -> {new_pid} (v{next_ver}, {req.layout_style}): {req.feedback[:120]}",
        })
        return {
            "previous_pack_id": pack_id,
            "pack": {k: v for k, v in new_pack.items() if k != "html_content"},
            "preview_path": preview_path,
            "approval_id": task.approval_id,
        }

    def finalize(
        self,
        pack_id: str,
        demo_url: str,
        old_audit: dict[str, Any],
        new_audit: dict[str, Any],
        report_doc_url: str = "",
        workspace_publisher: Callable[..., dict[str, Any]] | None = None,
        draft_recipient_email: str = "vanhoai@gmail.com",
    ) -> dict[str, Any]:
        pack = self.store.get_demo_pack(pack_id)
        if pack is None:
            raise KeyError(f"Demo pack {pack_id} not found")
        comparison = compare_audits(old_audit, new_audit)
        profile = {**pack["profile"], "final_url": pack["source_url"], "domain": pack["domain"]}
        report_md = render_comparison_markdown(profile, pack["content"], comparison, demo_url, pack.get("niche"))
        outreach_md = render_demo_outreach_draft_markdown(
            profile, comparison, demo_url, brand_name=str(pack["content"].get("brand_name") or "")
        )

        doc_id = ""
        email_draft_id = ""
        email_draft_to = ""
        if workspace_publisher is not None:
            ws = workspace_publisher(
                title=f"DEMO_COMPARISON_{pack['domain']}_v{pack.get('version', 1)}",
                proposal_markdown=report_md,
                email_to=draft_recipient_email,
                email_subject=f"[THIETKEVIP Demo Draft] Ban Redesign Demo & Bao cao so sanh website {pack['domain']}",
                email_markdown=outreach_md,
            )
            doc_id = ws.get("doc_id", "")
            report_doc_url = ws.get("doc_url", "") or report_doc_url
            email_draft_id = ws.get("draft_id", "")
            email_draft_to = ws.get("draft_to", "")

        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=pack.get("lead_id"),
                from_agent=AgentId.A03,
                to_agent=AgentId.A10,
                task_type="send_redesign_demo",
                priority=Priority.HIGH,
                input_reference=report_doc_url or demo_url,
                expected_output="founder_approved_demo_sent_to_prospect",
                acceptance_criteria=["metrics_measured_not_fabricated", "demo_noindex_private", "placeholders_disclosed"],
                idempotency_key=f"stage1:{pack_id}",
                requires_approval_action="send_redesign_demo",
                approval_impact=f"Gửi demo redesign + báo cáo so sánh cho {pack['domain']} ({demo_url})",
            )
        )
        pack.update(
            {
                "demo_url": demo_url,
                "comparison": comparison,
                "report_markdown": report_md,
                "report_doc_id": doc_id,
                "report_doc_url": report_doc_url,
                "email_draft_id": email_draft_id,
                "email_draft_to": email_draft_to,
                "email_markdown": outreach_md.replace("{{PROPOSAL_DOC_URL}}", report_doc_url or demo_url),
                "new_audit_id": new_audit.get("audit_id"),
                "old_audit_id": old_audit.get("audit_id"),
                "approval_id": task.approval_id,
                "task_id": task.task_id,
                "status": "awaiting_founder_approval",
                "updated_at": utc_now_iso(),
            }
        )
        self.store.put_demo_pack(pack_id, pack)
        return pack
