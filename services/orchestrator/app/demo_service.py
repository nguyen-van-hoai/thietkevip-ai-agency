"""Stage 1 (4-stage model): Redesign Demo Generator + Old-vs-New Comparison Report.

Flow:  extract_site_profile -> build_redesign_content (Gemini, grounded) -> render_demo_html
       -> (publish to Firebase Hosting preview channel, noindex, auto-expire)
       -> audit demo URL with the SAME audit engine -> compare_audits -> comparison report
       -> Founder Gate 1 (`send_redesign_demo`) before anything reaches the prospect.

Honesty rules (MP §31.8): never invent numbers, awards, testimonials, client logos or years in business.
Any fact not found on the source site is rendered as a visible placeholder `[Cần khách cung cấp]`.
"""
from __future__ import annotations

import base64
import hashlib
import html as html_lib
import json
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Literal
from urllib.parse import quote, urljoin, urlparse, urlunparse

import httpx
from pydantic import BaseModel, Field, field_validator

from .audit_bridge import AuditExecutionError, _AUDIT_UA, _robots_allows, validate_public_url
from .comparison_templates import (
    build_comparison_report_gdocs_batch,
    build_comparison_visual_specs,
    render_comparison_report_markdown,
)
from .engine import PermissionDeniedError, StateConflictError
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
REDESIGN_HTML_MODELS = ("gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash")
DEMO_TTL_DAYS = 30
MAX_REF_IMAGE_BYTES = 4_500_000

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
            logo = _encode_url(urljoin(final_url, sm.group(1)))

    # Extract real public product/hero/partner images (skip spacers, icons, gifs)
    images: list[dict[str, str]] = []
    seen_imgs: set[str] = set()
    for im in re.finditer(r"<img\b[^>]*>", page_html, re.I):
        tag = im.group(0)
        sm = re.search(r"src=[\"']([^\"']+)[\"']", tag, re.I)
        if not sm:
            continue
        raw_src = sm.group(1).strip()
        if not raw_src or raw_src.startswith("data:"):
            continue
        full_u = _encode_url(urljoin(final_url, raw_src))
        if not full_u.startswith(("http://", "https://")) or full_u in seen_imgs:
            continue
        if re.search(r"\.(gif|ico|svg)(\?|$)", full_u, re.I):
            continue
        if re.search(r"(blank|spacer|pixel|arrow|bullet|icon|flag|vn\.|en\.)", full_u, re.I):
            continue
        seen_imgs.add(full_u)
        am = re.search(r"alt=[\"']([^\"']*)[\"']", tag, re.I)
        alt = _clean(am.group(1)) if am else ""
        fname = urlparse(full_u).path.rsplit("/", 1)[-1]
        hint = re.sub(r"[_\-%0-9]+", " ", re.sub(r"\.[a-z]+$", "", fname, flags=re.I)).strip()
        images.append({"url": full_u, "alt": alt, "hint": (alt or hint or fname)[:80]})
        if len(images) >= 24:
            break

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
        "images": images,
        "brand_colors": _uniq(brand_colors, 4),
        "word_count": len(_clean(body).split()),
    }


def _encode_url(u: str) -> str:
    try:
        p = urlparse(u)
        return urlunparse((p.scheme, p.netloc, quote(p.path, safe="/:@!$&'()*+,;=-._~%"), p.params, p.query, p.fragment))
    except Exception:
        return u


def extract_site_profile(
    url: str,
    fetcher: Callable[[str], tuple[str, str]] | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    clean_url = validate_public_url(url)
    if fetcher is None:
        allowed, note = _robots_allows(clean_url, timeout=min(timeout, 5.0))
        if not allowed:
            raise AuditExecutionError(f"Blocked by robots.txt: {note}")
        req_headers = {
            "user-agent": _AUDIT_UA,
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "accept-language": "vi-VN,vi;q=0.9,en;q=0.8",
        }
        try:
            resp = httpx.get(clean_url, headers=req_headers, timeout=timeout, follow_redirects=True)
        except Exception as exc:
            if clean_url.startswith("https://") and not isinstance(exc, httpx.TimeoutException):
                try:
                    alt_url = validate_public_url("http://" + clean_url[len("https://"):])
                    resp = httpx.get(alt_url, headers=req_headers, timeout=timeout, follow_redirects=True)
                except Exception:
                    raise AuditExecutionError(f"Fetch failed: {exc}") from exc
            else:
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
        t = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def _gemini_json_call(prompt: str) -> str:
    text, _ = _gemini_generate_with_fallback(
        [prompt],
        models=(os.getenv("DEMO_MODEL") or os.getenv("ADK_MODEL") or DEFAULT_DEMO_MODEL, "gemini-2.5-flash", "gemini-3.5-flash"),
        response_mime_type="application/json",
        temperature=0.4,
    )
    return text


def _gemini_generate_with_fallback(
    parts: list[Any],
    models: tuple[str, ...] = REDESIGN_HTML_MODELS,
    response_mime_type: str | None = None,
    temperature: float = 0.5,
) -> tuple[str, str]:
    """Call Gemini with automatic retry & model fallback on 503/429 high-demand spikes."""
    from google import genai
    from google.genai import types

    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60_000))

    dedup_models: list[str] = []
    for m in models:
        clean_m = (m or "").strip()
        if clean_m and clean_m not in dedup_models:
            dedup_models.append(clean_m)

    cfg_kwargs: dict[str, Any] = {"temperature": temperature}
    if response_mime_type:
        cfg_kwargs["response_mime_type"] = response_mime_type
    config = types.GenerateContentConfig(**cfg_kwargs)

    last_err: Exception | None = None
    for model_name in dedup_models:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(model=model_name, contents=parts, config=config)
                txt = (resp.text or "").strip()
                if txt:
                    return txt, model_name
                raise RuntimeError(f"Empty response from {model_name}")
            except Exception as exc:
                last_err = exc
                msg = str(exc).lower()
                if attempt == 0 and ("503" in msg or "unavailable" in msg or "429" in msg or "high demand" in msg):
                    time.sleep(1.5)
                    continue
                break
    raise RuntimeError(f"All Gemini models failed ({', '.join(dedup_models)}): {last_err}")


_PRIVATE_EDITOR_PATTERNS = (
    r"sites\.google\.com/d/[^/]+/(?:p/[^/]+/)?edit",
    r"docs\.google\.com/(?:document|spreadsheets|presentation)/d/[^/]+/edit",
    r"figma\.com/(?:file|design)/",
    r"canva\.com/design/[^/]+/edit",
)


def detect_private_editor_url(text: str) -> str | None:
    for m in re.finditer(r"https?://[^\s<>\"')]+", text or "", re.I):
        u = m.group(0)
        if any(re.search(pat, u, re.I) for pat in _PRIVATE_EDITOR_PATTERNS):
            return u
    return None


def extract_google_sites_embed(page_html: str) -> str | None:
    """Extract embedded HTML from Google Sites `Full-page embed` / `Embed code` (`data-code="..."`)."""
    codes = re.findall(r'data-code="([^"]+)"', page_html or "")
    if not codes:
        return None
    best = max((html_lib.unescape(c) for c in codes), key=len)
    if "<html" in best.lower() or "<section" in best.lower() or "<style" in best.lower():
        return best
    return None


def _strip_ref_img_urls(snippet: str) -> str:
    return re.sub(
        r'(src=["\'])https?://[^"\']+(["\'])',
        r"\1[THAY_BANG_ANH_THAT_CUA_DOANH_NGHIEP]\2",
        snippet or "",
        flags=re.I,
    )


def extract_design_blueprint(ref_html: str, ref_url: str, is_google_sites_embed: bool = False) -> dict[str, Any]:
    """Extract visual design system (Google Fonts, Tailwind config, custom CSS, Header & Section layout samples)."""
    font_links = [
        m.group(0)
        for m in re.finditer(r'<link\b[^>]+href=["\']https://fonts\.googleapis\.com/css2\?[^"\']+["\'][^>]*>', ref_html, re.I)
    ][:3]
    uses_tailwind = bool(re.search(r"cdn\.tailwindcss\.com", ref_html, re.I))
    tw_cfg_m = re.search(r"(tailwind\.config\s*=\s*\{[\s\S]{10,2500}?\}\s*;?)", ref_html, re.I)
    tailwind_config = tw_cfg_m.group(1).strip() if tw_cfg_m else ""
    styles = re.findall(r"<style\b[^>]*>([\s\S]*?)</style>", ref_html, re.I)
    custom_css = "\n".join(styles).strip()[:4000]

    hdr_m = re.search(r"<header\b[^>]*>[\s\S]*?</header>", ref_html, re.I)
    header_sample = _strip_ref_img_urls(hdr_m.group(0)[:2200]) if hdr_m else ""

    # Capture homepage section markup (including sections rendered inside SPA renderHome() templates)
    sections_raw: list[str] = []
    home_idx = ref_html.find("function renderHome")
    scan_zone = ref_html[home_idx : home_idx + 28000] if home_idx >= 0 else ref_html
    for sm in re.finditer(r"<section\b[^>]*>[\s\S]*?</section>", scan_zone, re.I):
        sections_raw.append(_strip_ref_img_urls(sm.group(0)[:2200]))
        if sum(len(x) for x in sections_raw) >= 11000 or len(sections_raw) >= 7:
            break

    ftr_m = re.search(r"<footer\b[^>]*>[\s\S]*?</footer>", ref_html, re.I)
    footer_sample = _strip_ref_img_urls(ftr_m.group(0)[:1800]) if ftr_m else ""

    prof = parse_site_profile(ref_html, ref_url)
    return {
        "is_google_sites_embed": is_google_sites_embed,
        "title": prof.get("title"),
        "brand_colors": prof.get("brand_colors"),
        "google_fonts_links": font_links,
        "uses_tailwind": uses_tailwind,
        "tailwind_config": tailwind_config,
        "custom_css": custom_css,
        "header_sample": header_sample,
        "sections_sample": sections_raw,
        "footer_sample": footer_sample,
        "headings": (prof.get("headings") or [])[:15],
    }


def inspect_reference_url(ref_url: str, fetcher: Callable[[str], tuple[str, str]] | None = None) -> dict[str, Any]:
    """Safely fetch a PUBLIC inspiration URL (including Google Sites Full-page embed `data-code`) to extract its design system."""
    url = (ref_url or "").strip()
    if not url:
        return {"provided": False}
    if detect_private_editor_url(url):
        return {
            "provided": True,
            "url": url,
            "accessible": False,
            "is_private_editor": True,
            "warning": (
                f"Link '{url}' là trang chỉnh sửa riêng tư nên server không mở trực tiếp được. "
                "Hãy chụp màn hình giao diện mẫu rồi dán (Ctrl+V) vào ô 'Ảnh giao diện mẫu', "
                "hoặc bấm Publish trên Google Sites để lấy link công khai (dạng sites.google.com/view/...)."
            ),
        }
    try:
        clean_url = validate_public_url(url)
        if fetcher is None:
            resp = httpx.get(clean_url, headers={"user-agent": _AUDIT_UA}, timeout=25.0, follow_redirects=True)
            final_url = validate_public_url(str(resp.url))
            raw_html = resp.text
        else:
            raw_html, final_url = fetcher(clean_url)

        embedded = extract_google_sites_embed(raw_html)
        design_html = embedded or raw_html
        bp = extract_design_blueprint(design_html, final_url, is_google_sites_embed=bool(embedded))
        return {
            "provided": True,
            "url": final_url,
            "accessible": True,
            "is_private_editor": False,
            "is_google_sites_embed": bool(embedded),
            "blueprint": bp,
        }
    except Exception as exc:
        return {
            "provided": True,
            "url": url,
            "accessible": False,
            "is_private_editor": False,
            "warning": f"Không đọc được link tham khảo ({exc}); AI chỉ dùng góp ý văn bản / ảnh mẫu.",
        }


def decode_reference_image(data_b64: str) -> tuple[bytes, str] | None:
    raw = (data_b64 or "").strip()
    if not raw:
        return None
    mime = "image/png"
    if raw.startswith("data:"):
        m = re.match(r"^data:(image/(?:png|jpeg|jpg|webp));base64,(.+)$", raw, re.I | re.S)
        if not m:
            raise ValueError("Ảnh tham khảo phải là PNG, JPG hoặc WebP (data URL base64 hợp lệ)")
        mime = "image/jpeg" if m.group(1).lower() == "image/jpg" else m.group(1).lower()
        raw = m.group(2)
    try:
        decoded = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise ValueError(f"Dữ liệu ảnh base64 không hợp lệ: {exc}") from exc
    if len(decoded) > MAX_REF_IMAGE_BYTES:
        raise ValueError("Ảnh tham khảo vượt quá giới hạn 4.5 MB")
    if len(decoded) < 100:
        raise ValueError("Ảnh tham khảo quá nhỏ hoặc rỗng")
    return decoded, mime


_UNSAFE_TW_TOKENS = ("fetch(", "xmlhttprequest", "eval(", "function(", "=>", "document.", "window.", "cookie", "localstorage", "import(", "<script")


def _is_safe_allowed_script(script_tag: str) -> bool:
    s = script_tag.strip()
    if re.search(r'type=["\']application/ld\+json["\']', s, re.I):
        return True
    if re.fullmatch(r'<script\s+src=["\']https://cdn\.tailwindcss\.com(?:\?[^"\']*)?["\']\s*>\s*</script>', s, re.I):
        return True
    if re.fullmatch(r'<script\s+src=["\']https://unpkg\.com/lucide(?:@[\w.-]+)?(?:/dist/umd/lucide\.min\.js)?["\']\s*>\s*</script>', s, re.I):
        return True
    m = re.fullmatch(r"<script\b[^>]*>([\s\S]*?)</script>", s, re.I)
    if m and not re.search(r"\bsrc=", s, re.I):
        body = m.group(1).strip()
        low = body.lower()
        if body.startswith("tailwind.config") and not any(tok in low for tok in _UNSAFE_TW_TOKENS):
            return True
        if re.fullmatch(r"(?:if\s*\(\s*window\.lucide\s*\)\s*)?lucide\.createIcons\(\s*\)\s*;?", body):
            return True
    return False


_HEADER_GUARD_CSS = (
    '<style id="tkv-header-guard">'
    "header{height:auto!important;min-height:64px}"
    "header>div{height:auto!important;min-height:64px;padding-top:8px;padding-bottom:8px;gap:14px;flex-wrap:wrap}"
    "header>div>*{min-width:0}"
    "header>div>a:first-child{flex-shrink:0;max-width:100%;gap:8px}"
    "header img{max-height:36px!important;max-width:140px!important;width:auto!important;object-fit:contain!important;flex-shrink:0}"
    "header nav{flex-wrap:wrap;row-gap:6px;column-gap:16px}"
    "header nav a{white-space:nowrap;flex-shrink:0}"
    "@media(max-width:1180px){header nav{display:none!important}}"
    "</style>"
)


def inject_demo_header_guard(html_doc: str) -> str:
    """Inject a lightweight CSS guardrail so logo, brand text, nav links, and CTA never collide across viewports."""
    if not html_doc or 'id="tkv-header-guard"' in html_doc:
        return html_doc
    if re.search(r"</head>", html_doc, re.I):
        return re.sub(r"(</head>)", _HEADER_GUARD_CSS + "\n" + r"\1", html_doc, count=1, flags=re.I)
    return html_doc


def sanitize_and_guard_demo_html(raw_html: str, brand_name: str, domain: str, expires_at: str) -> str:
    """Ensure AI-generated HTML is safe (allows only JSON-LD, Tailwind CDN/theme, and Lucide icons), noindex, mobile-ready, and carries demo disclosure."""
    doc = _strip_code_fence(raw_html).strip()
    m_start = re.search(r"<!doctype\s+html|<html\b", doc, re.I)
    if m_start and m_start.start() > 0:
        doc = doc[m_start.start() :]
    if "<html" not in doc.lower() or "</html" not in doc.lower():
        raise ValueError("AI HTML output is incomplete")

    doc = re.sub(
        r"<script\b[^>]*>[\s\S]*?</script>",
        lambda m: m.group(0) if _is_safe_allowed_script(m.group(0)) else "",
        doc,
        flags=re.I,
    )
    doc = re.sub(r"javascript\s*:", "#", doc, flags=re.I)

    # Guarantee viewport & noindex inside <head>
    head_inject = ""
    if not re.search(r'<meta[^>]+name=["\']viewport["\']', doc, re.I):
        head_inject += '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    if not re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', doc, re.I):
        head_inject += '<meta name="robots" content="noindex, nofollow, noarchive">\n'
    if head_inject and re.search(r"<head\b[^>]*>", doc, re.I):
        doc = re.sub(r"(<head\b[^>]*>)", r"\1\n" + head_inject, doc, count=1, flags=re.I)

    # Auto-load Lucide icon runtime if markup uses data-lucide="..."
    if re.search(r'\bdata-lucide=["\']', doc, re.I):
        lucide_inject = ""
        if "unpkg.com/lucide" not in doc.lower():
            lucide_inject += '<script src="https://unpkg.com/lucide@latest"></script>\n'
        if "lucide.createicons(" not in doc.lower():
            lucide_inject += "<script>if(window.lucide)lucide.createIcons();</script>\n"
        if lucide_inject and re.search(r"</body>", doc, re.I):
            doc = re.sub(r"(</body>)", lucide_inject + r"\1", doc, count=1, flags=re.I)

    # Guarantee top demo disclosure banner right after <body>
    e_name = html_lib.escape(brand_name or domain, quote=True)
    e_exp = html_lib.escape(str(expires_at)[:10], quote=True)
    if "BẢN DEMO ĐỀ XUẤT" not in doc:
        banner = (
            f'<div style="background:#fff4d6;color:#7a5300;font:600 13px/1.4 system-ui,sans-serif;'
            f'text-align:center;padding:7px 12px;border-bottom:1px solid #f5d08a">'
            f'BẢN DEMO ĐỀ XUẤT do THIETKEVIP thực hiện từ nội dung công khai – không phải website chính thức của {e_name}. '
            f'Link riêng tư, hết hạn {e_exp}.</div>'
        )
        if re.search(r"<body\b[^>]*>", doc, re.I):
            doc = re.sub(r"(<body\b[^>]*>)", r"\1\n" + banner, doc, count=1, flags=re.I)
    return inject_demo_header_guard(doc)


def generate_bespoke_demo_html(
    profile: dict[str, Any],
    niche: str | None,
    feedback: str,
    expires_at: str,
    *,
    layout_style: str = "b2b_classic",
    color_override: str = "",
    cta_override: str = "",
    include_source_images: bool = True,
    ref_info: dict[str, Any] | None = None,
    ref_image: tuple[bytes, str] | None = None,
    html_llm: Callable[[list[Any]], tuple[str, str]] | None = None,
) -> tuple[str, str]:
    """Use multimodal Gemini to generate a bespoke, visual, single-file HTML5+CSS redesign matching Founder's brief & reference."""
    bp = _niche_blueprint(niche)
    brand_name = profile.get("site_name") or profile.get("domain") or "Doanh nghiệp"
    source_data = {
        k: profile.get(k)
        for k in ("site_name", "domain", "final_url", "title", "description", "h1", "headings", "paragraphs", "nav", "phones", "emails", "zalo", "address")
    }
    imgs = (profile.get("images") or [])[:20] if include_source_images else []
    img_block = (
        "HÌNH ẢNH CÔNG KHAI CÓ THẬT TỪ CHÍNH WEBSITE GỐC (MỌI thẻ <img> BẮT BUỘC CHỈ dùng URL trong danh sách dưới đây — "
        "TUYỆT ĐỐI KHÔNG dùng images.unsplash.com, pexels hay bất kỳ URL ảnh ngoài nào khác! "
        "Dùng các ảnh slide/máy móc/sản phẩm cho Hero và lưới Sản phẩm với `aspect-[4/3] object-cover`, "
        "và dùng các ảnh logo thương hiệu/đối tác nếu có cho dải Đối tác với `h-10 object-contain`. "
        "Luôn thêm loading=\"lazy\" và onerror=\"this.style.display='none'\"):\n"
        + json.dumps(imgs, ensure_ascii=False)
        if imgs
        else "KHÔNG có ảnh URL ngoài — TUYỆT ĐỐI KHÔNG dùng images.unsplash.com hay bịa URL ảnh. Hãy tạo điểm nhấn thị giác bằng bố cục đẹp, gradient, card hiện đại, icon `data-lucide` và inline SVG minh họa kỹ thuật sắc nét."
    )
    ref_block = ""
    uses_tw_ref = False
    if ref_image is not None:
        ref_block += (
            "\nẢNH GIAO DIỆN MẪU ĐÍNH KÈM: Hãy quan sát kỹ bố cục, cấu trúc Hero, bảng màu, tỷ lệ chữ, cách chia cột/card, "
            "nhịp điệu các section trong ảnh đính kèm và THIẾT KẾ LẠI trang đích sao cho giống phong cách & bố cục mẫu đó nhất có thể, "
            "nhưng thay toàn bộ nội dung & hình ảnh bằng dữ liệu thật của doanh nghiệp bên dưới.\n"
        )
    if ref_info and ref_info.get("accessible") and ref_info.get("blueprint"):
        rbp = ref_info["blueprint"]
        uses_tw_ref = bool(rbp.get("uses_tailwind"))
        ref_block += (
            f"\nHỆ THỐNG THIẾT KẾ MẪU TRÍCH XUẤT TỪ {'GOOGLE SITES FULL-PAGE EMBED' if rbp.get('is_google_sites_embed') else 'WEBSITE MẪU'} "
            f"({ref_info.get('url')}):\n"
            "BẮT BUỘC SAO CHÉP CHÍNH XÁC HỆ THỐNG THIẾT KẾ NÀY (font Google Fonts, bảng màu Tailwind/CSS, nền lưới `.bg-tech-grid`, "
            "Header sticky trắng, Hero nền tối chia 12 cột có chấm lưới nền + khối thẻ hình ảnh sản phẩm bên phải, thanh chứng thực, "
            "section Quy trình trên nền lưới xanh nhạt, lưới Sản phẩm có ảnh thật, dải Đối tác, Giới thiệu, FAQ `<details>`, Form báo giá và Footer nền tối).\n"
            "TUYỆT ĐỐI KHÔNG GIỮ LẠI BẤT KỲ TÊN CÔNG TY, LOGO, SỐ NĂM, DIỆN TÍCH HAY CHỨNG CHỈ NÀO CỦA WEBSITE MẪU!\n"
            f"- Google Fonts: {json.dumps(rbp.get('google_fonts_links') or [], ensure_ascii=False)}\n"
            f"- Dùng Tailwind CDN: {uses_tw_ref}\n"
            f"- Tailwind config mẫu:\n{rbp.get('tailwind_config') or '(không có)'}\n"
            f"- Custom CSS mẫu:\n{(rbp.get('custom_css') or '')[:3000]}\n"
            f"- Header HTML mẫu:\n{(rbp.get('header_sample') or '')[:1800]}\n"
            f"- Các Section HTML mẫu (tham khảo chính xác bố cục & class CSS, nhưng viết TĨNH trực tiếp trong <body>, KHÔNG dùng JS render):\n"
            + "\n---\n".join((rbp.get("sections_sample") or [])[:6])[:9500]
            + f"\n- Footer HTML mẫu:\n{(rbp.get('footer_sample') or '')[:1200]}\n"
        )

    css_rule = (
        "2. ĐƯỢC PHÉP dùng đúng `<link>` Google Fonts của mẫu + `<script src=\"https://cdn.tailwindcss.com\"></script>` + "
        "`<script>tailwind.config = {...};</script>` (chỉ cấu hình theme, KHÔNG viết JS logic hay `renderHome()` — toàn bộ các `<section>` phải viết HTML tĩnh trực tiếp trong `<body>` để tải tức thì và tương thích 100% với Google Sites Full-page embed!) + icon `<i data-lucide=\"...\">` (kèm `<script src=\"https://unpkg.com/lucide@latest\"></script>` và `<script>lucide.createIcons();</script>` cuối `<body>`) + `<style>` chứa `.bg-tech-grid`, `.font-tech` và hiệu ứng CSS của mẫu."
        if uses_tw_ref
        else "2. Tự chứa 100% CSS trong `<style>` (được phép tải Google Fonts `Be Vietnam Pro` nếu phù hợp), KHÔNG tải framework JS bên ngoài."
    )

    prompt = f"""Bạn là Senior UI/UX Designer & Frontend Architect cho agency thiết kế website B2B cao cấp tại Việt Nam (THIETKEVIP).
Hãy thiết kế MỘT trang landing page HTML5 + CSS hoàn chỉnh, đẹp mắt, sinh động, hiện đại, chuẩn chuyển đổi B2B cho doanh nghiệp: **{brand_name}** ({profile.get('final_url')}).

YÊU CẦU THIẾT KẾ LẠI TỪ FOUNDER (ƯU TIÊN CAO NHẤT — BẮT BUỘC THỂ HIỆN RÕ TRONG BỐ CỤC & GIAO DIỆN):
{feedback.strip()[:12000]}

THÔNG SỐ BỔ SUNG:
- Ngành: {bp['label']} · Khách mua: {bp['buyer']}
- Phong cách chọn: {layout_style}
- Tông màu ưu tiên: {color_override or 'Giữ chính xác bảng màu của trang mẫu / ảnh mẫu nếu có'}
- CTA chính ưu tiên: {cta_override or bp['cta']}
{ref_block}
{img_block}

DỮ LIỆU CÔNG KHAI THẬT CỦA DOANH NGHIỆP ĐÍCH (NGUỒN NỘI DUNG DUY NHẤT):
{json.dumps(source_data, ensure_ascii=False)[:8500]}

QUY TẮC BẮT BUỘC:
1. Trả về DUY NHẤT mã HTML hoàn chỉnh bắt đầu bằng `<!doctype html>` và kết thúc bằng `</html>` (KHÔNG giải thích ngoài mã HTML).
{css_rule}
3. Thiết kế ĐẸP, SINH ĐỘNG, CHUYÊN NGHIỆP như bản mẫu:
   - Header sticky chuẩn chống đè chữ: dùng `min-h-[68px] py-2` và `flex items-center justify-between gap-5`; khối thương hiệu bên trái dùng `shrink-0 flex items-center gap-2` và CHỈ hiển thị 1 trong 2 (ảnh logo `max-h-9 max-w-[150px] object-contain` HOẶC chữ tên thương hiệu ngắn `max-w-[190px] truncate` — KHÔNG lặp cả ảnh logo có chữ kèm thêm chữ thương hiệu bên cạnh); `<nav>` dùng `hidden xl:flex items-center gap-5` với tối đa 4–5 mục ngắn 2–3 từ (`whitespace-nowrap`); cụm nút bên phải dùng `shrink-0 whitespace-nowrap` (TUYỆT ĐỐI không để logo, menu và nút gọi/CTA đè lên nhau ở 1024px–1440px).
   - Hero nổi bật có ảnh sản phẩm/máy móc thật bên phải (dùng URL ảnh thật trong danh sách), lưới Sản phẩm/Dịch vụ có ảnh thật (`aspect-[4/3] object-cover`), dải Đối tác dùng logo thật (nếu có trong danh sách ảnh gốc), Quy trình làm việc trực quan, Giới thiệu, FAQ `<details>`, Form nhận báo giá (`onsubmit="alert('Đây là bản demo – form sẽ kết nối email/CRM khi triển khai chính thức.');return false"`), Footer nền tối và thanh gọi/Zalo/Báo giá cố định trên mobile.
4. TRUNG THỰC TUYỆT ĐỐI: KHÔNG chép bất kỳ dữ liệu nào của công ty mẫu (FOMECO, 17ha, 1974, IATF...) và KHÔNG bịa số năm kinh nghiệm, số dự án, chứng chỉ ISO hay giải thưởng nếu không có trong dữ liệu doanh nghiệp đích. Chỗ thiếu dữ liệu ghi `{PLACEHOLDER}`.
5. Bắt buộc có `<html lang="vi">`, `<meta name="viewport" content="width=device-width, initial-scale=1">`, `<meta name="robots" content="noindex, nofollow, noarchive">`, đúng 1 thẻ `<h1>`, và 1 block `<script type="application/ld+json">` chuẩn Organization. KHÔNG viết `<script>` JS ứng dụng khác.
"""
    parts: list[Any] = [prompt]
    if ref_image is not None:
        from google.genai import types

        parts.append(types.Part.from_bytes(data=ref_image[0], mime_type=ref_image[1]))

    if html_llm is not None:
        raw_html, model_used = html_llm(parts)
    else:
        raw_html, model_used = _gemini_generate_with_fallback(parts, models=REDESIGN_HTML_MODELS, temperature=0.55)

    clean_html = sanitize_and_guard_demo_html(raw_html, brand_name, profile.get("domain") or "", expires_at)
    return clean_html, model_used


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
header .w{{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:64px;padding:10px 20px}}
.logo{{font-weight:800;font-size:17px;color:var(--b);text-decoration:none;max-width:250px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex-shrink:0}}
header nav{{display:flex;align-items:center;gap:18px;flex-wrap:wrap}}
header nav a{{color:var(--ink);text-decoration:none;font-size:14.5px;white-space:nowrap}}
header .btn{{white-space:nowrap;flex-shrink:0;padding:9px 16px;font-size:14px}}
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
@media(max-width:960px){{header nav{{display:none}}}}
@media(max-width:760px){{.mbar{{display:flex}}section{{padding:44px 0}}}}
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
    *,
    has_source_images: bool = False,
) -> str:
    bp = _niche_blueprint(niche)
    return render_comparison_report_markdown(
        profile,
        content,
        comparison,
        demo_url,
        bp["label"],
        bp["buyer"],
        has_source_images=has_source_images,
    )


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
**THIETKEVIP**  
Website: https://thietkevip.com · Hotline/Zalo: 0908 253 547

*Ghi chú minh bạch: Email được gửi tới kênh liên hệ doanh nghiệp công khai. Nếu Anh/Chị không có nhu cầu nhận thông tin tương tự, vui lòng phản hồi "Từ chối" để chúng em gỡ khỏi danh sách ngay lập tức.*
"""


class DemoApproveVersionRequest(BaseModel):
    actor: str = Field(default="founder", min_length=1, max_length=64)
    note: str = Field(default="", max_length=1000)


class BuildDemoFromLeadRequest(BaseModel):
    lead_id: str = Field(min_length=4, max_length=80)
    design_mode: Literal["ai_custom", "template"] = "ai_custom"
    layout_style: Literal["b2b_classic", "modern_minimal", "industrial_bold"] = "b2b_classic"
    color_override: str = Field(default="", max_length=16)
    cta_override: str = Field(default="", max_length=120)
    reference_url: str = Field(default="", max_length=1000)
    feedback: str = Field(default="", max_length=20000)
    include_source_images: bool = True

    @field_validator("color_override")
    @classmethod
    def valid_hex_or_empty(cls, v: str) -> str:
        s = (v or "").strip()
        if s and not re.fullmatch(r"#[0-9a-fA-F]{6}", s):
            raise ValueError("color_override phải là mã hex dạng #RRGGBB hoặc để trống")
        return s


class DemoRedesignRequest(BaseModel):
    feedback: str = Field(min_length=5, max_length=20000)
    design_mode: Literal["ai_custom", "template"] = "ai_custom"
    include_source_images: bool = True
    reference_url: str = Field(default="", max_length=1000)
    reference_image_base64: str = Field(default="", max_length=6_500_000)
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


_STORED_PROFILE_KEYS = (
    "site_name",
    "title",
    "description",
    "phones",
    "emails",
    "zalo",
    "address",
    "brand_colors",
    "word_count",
    "logo_url",
    "images",
    "headings",
    "paragraphs",
    "nav",
)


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
            "profile": {k: profile.get(k) for k in _STORED_PROFILE_KEYS if profile.get(k) is not None},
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

    def _sync_lead_after_demo(
        self,
        lead_id: str | None,
        *,
        domain: str,
        next_action: str,
        profile: dict[str, Any] | None = None,
        activity_note: str = "",
        promote_to: str | None = None,
    ) -> None:
        if not lead_id:
            return
        lead = self.store.get_lead(lead_id)
        if lead is None:
            return
        now = utc_now_iso()
        if promote_to:
            from .crm_models import LeadStatus

            try:
                target_st = LeadStatus(promote_to)
                order = list(LeadStatus)
                if lead.status == LeadStatus.DISQUALIFIED or (
                    lead.status != LeadStatus.LOST
                    and order.index(lead.status) < order.index(target_st)
                ):
                    lead.status = target_st
            except ValueError:
                pass
        if next_action:
            lead.next_action = next_action
        if profile and not lead.primary_contact:
            parts: list[str] = []
            emails = profile.get("emails") or []
            phones = profile.get("phones") or []
            if emails:
                parts.append(str(emails[0]))
            if phones:
                parts.append(str(phones[0]))
            if parts:
                lead.primary_contact = " | ".join(parts)
        if activity_note:
            entry = {"timestamp": now, "actor": "A06", "channel": "demo", "note": activity_note}
            lead.activity_log = ([entry] + list(lead.activity_log or []))[:50]
        lead.updated_at = now
        lead.version += 1
        self.store.put_lead(lead)

    def build_from_lead(
        self,
        req: BuildDemoFromLeadRequest,
        llm: Callable[[str], str] | None = None,
        fetcher: Callable[[str], tuple[str, str]] | None = None,
        html_llm: Callable[[list[Any]], tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Build a brand-new Stage 1 Demo directly from an existing Lead in Firestore & open Gate 1."""
        lead = self.store.get_lead(req.lead_id)
        if lead is None:
            raise KeyError(f"Lead {req.lead_id} not found")
        domain = lead.domain
        source_url = lead.source_url if lead.source_url.startswith(("http://", "https://")) else f"https://{domain}"
        same_domain = [p for p in self.store.all_demo_packs() if p.get("domain") == domain]
        next_ver = max([int(p.get("version") or 1) for p in same_domain], default=0) + 1
        pid = demo_pack_id(domain, next_ver)
        now = utc_now_iso()
        expires = (datetime.now(timezone.utc) + timedelta(days=DEMO_TTL_DAYS)).isoformat()

        warnings: list[str] = []
        ref_info = inspect_reference_url(req.reference_url.strip(), fetcher=fetcher) if req.reference_url.strip() else {"provided": False}
        if ref_info.get("is_private_editor"):
            raise ValueError(ref_info["warning"])
        if ref_info.get("warning"):
            warnings.append(ref_info["warning"])

        try:
            profile = extract_site_profile(source_url, fetcher=fetcher, timeout=15.0)
        except Exception as exc:
            warnings.append(f"Không quét trực tiếp được {source_url} ({type(exc).__name__}); dựng demo từ hồ sơ Lead.")
            profile = {
                "final_url": source_url,
                "domain": domain,
                "site_name": lead.company_name,
                "title": lead.company_name,
                "description": "",
                "h1": [lead.company_name],
                "headings": [],
                "paragraphs": [],
                "nav": [],
                "phones": [],
                "emails": [],
                "zalo": "",
                "address": lead.province,
                "logo_url": "",
                "images": [],
                "brand_colors": [],
                "word_count": 0,
            }
        if not profile.get("site_name"):
            profile["site_name"] = lead.company_name

        niche_val = lead.niche.value if hasattr(lead.niche, "value") else str(lead.niche)
        brief = req.feedback.strip() or f"Thiết kế bản Redesign Demo B2B chuẩn chuyển đổi, tối ưu di động và rõ lợi ích kinh doanh cho {lead.company_name}."
        has_gemini = bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())
        design_mode_used = req.design_mode
        content = fallback_redesign_content(profile, niche_val)
        content["brand_name"] = lead.company_name

        if req.design_mode == "ai_custom" and (html_llm is not None or has_gemini):
            page, model_used = generate_bespoke_demo_html(
                profile,
                niche_val,
                brief,
                expires,
                layout_style=req.layout_style,
                color_override=req.color_override,
                cta_override=req.cta_override,
                include_source_images=req.include_source_images,
                ref_info=ref_info,
                html_llm=html_llm,
            )
            title_m = re.search(r"<h1\b[^>]*>([\s\S]*?)</h1>", page, re.I)
            content["source"] = f"gemini_html:{model_used}"
            if title_m:
                content["hero_title"] = _clean(title_m.group(1))[:140]
        else:
            design_mode_used = "template"
            content = build_redesign_content(profile, niche=niche_val, llm=llm, feedback=brief, cta_override=req.cta_override)
            content["brand_name"] = content.get("brand_name") or lead.company_name
            page = render_demo_html(content, profile, expires, color_override=req.color_override, layout_style=req.layout_style)
            model_used = content.get("source", "template")

        preview_path = f"/stage1/demo-packs/{pid}/preview"
        local_path = ""
        try:
            out_dir = self.out_root / pid
            out_dir.mkdir(parents=True, exist_ok=True)
            html_file = out_dir / "index.html"
            html_file.write_text(page, encoding="utf-8")
            local_path = str(html_file)
        except OSError:
            local_path = ""

        # Supersede any prior pending Gate 1 on same domain cleanly
        for other in same_domain:
            o_apr_id = other.get("approval_id")
            if o_apr_id:
                o_apr = self.store.get_approval(o_apr_id)
                if o_apr is not None and o_apr.status == ApprovalStatus.PENDING:
                    self.orchestrator.decide_approval(
                        o_apr_id,
                        ApprovalDecisionRequest(
                            actor="founder",
                            decision=ApprovalStatus.REJECTED,
                            note=f"Tạo bản demo mới {pid} (v{next_ver})",
                        ),
                    )
                    other["status"] = "superseded"
                    other["superseded_by"] = pid
                    other["updated_at"] = now
                    self.store.put_demo_pack(other["id"], other)

        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=lead.id,
                from_agent=AgentId.A06,
                to_agent=AgentId.A10,
                task_type="send_redesign_demo",
                priority=Priority.HIGH,
                input_reference=preview_path,
                expected_output=f"founder_approved_demo_v{next_ver}",
                acceptance_criteria=["metrics_measured_not_fabricated", "demo_noindex_private"],
                idempotency_key=f"stage1:{pid}",
                requires_approval_action="send_redesign_demo",
                approval_impact=f"[Bản v{next_ver} · {'Thiết kế AI' if design_mode_used == 'ai_custom' else 'Mẫu chuẩn B2B'}] Dựng bản xem thử mới cho {lead.company_name} ({domain})",
            )
        )
        old_audit = self.store.get_audit(lead.latest_audit_id) if lead.latest_audit_id else None
        stub_comp = compare_audits(old_audit, None)
        outreach_md = render_demo_outreach_draft_markdown(profile, stub_comp, preview_path, brand_name=lead.company_name)

        pack = {
            "id": pid,
            "schema": "demo_pack/v1",
            "stage": 1,
            "domain": domain,
            "source_url": profile["final_url"],
            "lead_id": lead.id,
            "niche": niche_val,
            "version": next_ver,
            "design_mode": design_mode_used,
            "model_used": model_used,
            "has_reference_image": False,
            "is_google_sites_template": bool(ref_info.get("is_google_sites_embed")),
            "reference_url": ref_info.get("url", "") if ref_info.get("accessible") else "",
            "include_source_images": req.include_source_images,
            "source_images_count": len(profile.get("images") or []),
            "layout_style": req.layout_style,
            "color_override": req.color_override,
            "cta_override": req.cta_override,
            "revision_feedback": req.feedback.strip(),
            "warnings": warnings,
            "channel_id": f"d-{pid[5:13].lower()}-{secrets.token_hex(3)}",
            "content_source": content.get("source"),
            "content": content,
            "html_content": page,
            "email_markdown": outreach_md.replace("{{PROPOSAL_DOC_URL}}", "(Chưa xuất Google Doc so sánh — chạy --publish-pack khi cần)"),
            "preview_path": preview_path,
            "profile": {k: profile.get(k) for k in _STORED_PROFILE_KEYS if profile.get(k) is not None},
            "old_audit_id": lead.latest_audit_id,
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
        self.store.put_demo_pack(pid, pack)
        self._sync_lead_after_demo(
            lead.id,
            domain=domain,
            next_action=f"Chờ Giám đốc duyệt gửi bản xem thử v{next_ver} ({task.approval_id})",
            profile=profile,
            activity_note=f"Tạo bản Demo v{next_ver} ({pid}, {model_used})",
            promote_to="qualified",
        )
        self.store.append_event({
            "timestamp": now,
            "type": "demo.built",
            "severity": "info",
            "actor": "A06",
            "target_ref": pid,
            "details": f"{domain} v{next_ver} from lead {lead.id} ({design_mode_used}, model={model_used})",
        })
        return {
            "pack": {k: v for k, v in pack.items() if k != "html_content"},
            "preview_path": preview_path,
            "approval_id": task.approval_id,
            "model_used": model_used,
            "warnings": warnings,
        }

    def request_redesign(
        self,
        pack_id: str,
        req: DemoRedesignRequest,
        llm: Callable[[str], str] | None = None,
        fetcher: Callable[[str], tuple[str, str]] | None = None,
        html_llm: Callable[[list[Any]], tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        """After Founder reviews a demo, supersede v(N) and generate a grounded redesigned v(N+1) with a new Gate 1."""
        old_pack = self.store.get_demo_pack(pack_id)
        if old_pack is None:
            raise KeyError(f"Demo pack {pack_id} not found")

        # Validate reference image & reference URL BEFORE superseding old version
        ref_image = decode_reference_image(req.reference_image_base64)
        detected_url = req.reference_url.strip()
        if not detected_url:
            m_url = re.search(r"https?://[^\s<>\"')]+", req.feedback or "", re.I)
            if m_url:
                detected_url = m_url.group(0)
        ref_info = inspect_reference_url(detected_url, fetcher=fetcher) if detected_url else {"provided": False}
        if ref_info.get("is_private_editor") and ref_image is None:
            raise ValueError(ref_info["warning"])

        warnings: list[str] = []
        if ref_info.get("warning") and not ref_info.get("is_private_editor"):
            warnings.append(ref_info["warning"])

        domain = old_pack["domain"]
        same_domain = [p for p in self.store.all_demo_packs() if p.get("domain") == domain]
        max_ver = max([int(p.get("version") or 1) for p in same_domain] + [int(old_pack.get("version") or 1)])
        next_ver = max_ver + 1
        new_pid = demo_pack_id(domain, next_ver)
        now = utc_now_iso()

        # 1) Build rich grounded profile (re-fetch public site to capture images + headings + copy; fallback to best cached data)
        cached_prof: dict[str, Any] = {
            **(old_pack.get("profile") or {}),
            "domain": domain,
            "final_url": old_pack.get("source_url") or f"https://{domain}",
        }
        # Inherit cached images / phones / headings from any prior pack of the same domain if missing on old_pack
        for prior in sorted(same_domain, key=lambda x: int(x.get("version") or 1), reverse=True):
            pp = prior.get("profile") or {}
            for field in ("images", "phones", "emails", "headings", "paragraphs", "nav", "logo_url", "zalo", "address"):
                if not cached_prof.get(field) and pp.get(field):
                    cached_prof[field] = pp[field]

        profile = cached_prof
        if req.refetch_source:
            try:
                fetch_timeout = 6.0 if cached_prof.get("images") else 15.0
                fetched = extract_site_profile(cached_prof["final_url"], fetcher=fetcher, timeout=fetch_timeout)
                if not fetched.get("site_name") and cached_prof.get("site_name"):
                    fetched["site_name"] = cached_prof["site_name"]
                for field in ("images", "phones", "emails", "headings", "paragraphs", "address"):
                    if not fetched.get(field) and cached_prof.get(field):
                        fetched[field] = cached_prof[field]
                profile = fetched
            except Exception as exc:
                warnings.append(
                    f"Không tải lại trực tiếp được {cached_prof['final_url']} từ server ({type(exc).__name__}); "
                    f"đang dùng dữ liệu đã lưu ({len(cached_prof.get('images') or [])} ảnh gốc)."
                )
                profile = cached_prof

        # 2) Generate redesigned HTML (bespoke multimodal AI HTML/CSS OR template mode)
        expires = (datetime.now(timezone.utc) + timedelta(days=DEMO_TTL_DAYS)).isoformat()
        model_used = ""
        design_mode_used = req.design_mode
        content = old_pack.get("content") or fallback_redesign_content(profile, old_pack.get("niche"))

        has_gemini = bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())
        if req.design_mode == "ai_custom" and (html_llm is not None or has_gemini):
            page, model_used = generate_bespoke_demo_html(
                profile,
                old_pack.get("niche"),
                req.feedback,
                expires,
                layout_style=req.layout_style,
                color_override=req.color_override,
                cta_override=req.cta_override,
                include_source_images=req.include_source_images,
                ref_info=ref_info,
                ref_image=ref_image,
                html_llm=html_llm,
            )
            title_m = re.search(r"<h1\b[^>]*>([\s\S]*?)</h1>", page, re.I)
            content = {
                **content,
                "source": f"gemini_html:{model_used}",
                "hero_title": _clean(title_m.group(1))[:140] if title_m else content.get("hero_title", ""),
            }
        else:
            design_mode_used = "template"
            content = build_redesign_content(
                profile,
                niche=old_pack.get("niche"),
                llm=llm,
                feedback=req.feedback,
                cta_override=req.cta_override,
                previous_content=old_pack.get("content"),
            )
            page = render_demo_html(
                content,
                profile,
                expires,
                color_override=req.color_override,
                layout_style=req.layout_style,
            )
            model_used = content.get("source", "template")

        # 3) Only AFTER new HTML succeeds, supersede old pending Gate 1 cleanly (immutable audit trail)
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

        old_pack = self.store.get_demo_pack(pack_id) or old_pack
        old_pack["status"] = "revision_requested"
        old_pack["superseded_by"] = new_pid
        old_pack["revision_note"] = brief_one_line[:300]
        old_pack["updated_at"] = now
        self.store.put_demo_pack(pack_id, old_pack)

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
                approval_impact=f"[Bản v{next_ver} · {'Thiết kế AI' if design_mode_used == 'ai_custom' else 'Mẫu chuẩn B2B'}] Thiết kế lại bản xem thử cho {domain}: {brief_one_line[:130]}",
            )
        )

        outreach_md = old_pack.get("email_markdown") or render_demo_outreach_draft_markdown(
            profile,
            old_pack.get("comparison") or compare_audits(None, None),
            old_pack.get("demo_url") or preview_path,
            brand_name=str(content.get("brand_name") or profile.get("site_name") or domain),
        ).replace("{{PROPOSAL_DOC_URL}}", old_pack.get("report_doc_url") or preview_path)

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
            "design_mode": design_mode_used,
            "model_used": model_used,
            "has_reference_image": ref_image is not None,
            "is_google_sites_template": bool(ref_info.get("is_google_sites_embed")),
            "reference_url": ref_info.get("url", "") if ref_info.get("accessible") else "",
            "include_source_images": req.include_source_images,
            "source_images_count": len(profile.get("images") or []),
            "layout_style": req.layout_style,
            "color_override": req.color_override,
            "cta_override": req.cta_override,
            "revision_feedback": req.feedback.strip(),
            "warnings": warnings,
            "channel_id": f"d-{new_pid[5:13].lower()}-{secrets.token_hex(3)}",
            "content_source": content.get("source"),
            "content": content,
            "html_content": page,
            "email_markdown": outreach_md,
            "preview_path": preview_path,
            "profile": {k: profile.get(k) for k in _STORED_PROFILE_KEYS if profile.get(k) is not None},
            "old_audit_id": old_pack.get("old_audit_id"),
            "local_path": local_path,
            "demo_url": "",
            "report_doc_url": old_pack.get("report_doc_url", ""),
            "expires_at": expires,
            "approval_id": task.approval_id,
            "task_id": task.task_id,
            "status": "awaiting_founder_approval",
            "created_by": "A06",
            "created_at": now,
            "updated_at": now,
        }
        self.store.put_demo_pack(new_pid, new_pack)
        self._sync_lead_after_demo(
            old_pack.get("lead_id"),
            domain=domain,
            next_action=f"Chờ Giám đốc duyệt bản xem thử thiết kế lại v{next_ver} ({task.approval_id})",
            profile=profile,
            activity_note=f"Thiết kế lại Demo sang v{next_ver} ({new_pid}, {model_used})",
            promote_to="qualified",
        )
        self.store.append_event({
            "timestamp": now,
            "type": "demo.redesign_created",
            "severity": "high",
            "actor": "founder",
            "target_ref": new_pid,
            "details": f"Superseded {pack_id} -> {new_pid} (v{next_ver}, {design_mode_used}, model={model_used}, ref_img={ref_image is not None})",
        })
        return {
            "previous_pack_id": pack_id,
            "pack": {k: v for k, v in new_pack.items() if k != "html_content"},
            "preview_path": preview_path,
            "approval_id": task.approval_id,
            "model_used": model_used,
            "warnings": warnings,
        }

    def approve_version(self, pack_id: str, req: DemoApproveVersionRequest) -> dict[str, Any]:
        """Allow the Founder to select and approve ANY specific demo version (v1..vN) with an immutable audit trail."""
        now = utc_now_iso()
        if req.actor.strip().lower() != "founder":
            self.store.append_event({
                "timestamp": now,
                "type": "security.unauthorized_approval_attempt",
                "severity": "critical",
                "actor": req.actor,
                "target_ref": pack_id,
                "details": "Non-founder actor attempted to approve a demo version",
            })
            raise PermissionDeniedError("Chỉ Founder mới có quyền phê duyệt phiên bản Demo")

        target = self.store.get_demo_pack(pack_id)
        if target is None:
            raise KeyError(f"Demo pack {pack_id} not found")
        target_ver = int(target.get("version") or 1)
        domain = target["domain"]
        if target.get("status") == "approved_to_send":
            raise StateConflictError(f"Bản demo {pack_id} (v{target_ver}) đã được phê duyệt trước đó.")

        same_domain = [p for p in self.store.all_demo_packs() if p.get("domain") == domain]
        superseded_ids: list[str] = []

        # 1) Close any OTHER pending Gate 1 approvals on sibling versions & supersede prior approved versions
        for other in same_domain:
            oid = other.get("id")
            if not oid or oid == pack_id:
                continue
            o_apr_id = other.get("approval_id")
            closed_other_apr = False
            if o_apr_id:
                o_apr = self.store.get_approval(o_apr_id)
                if o_apr is not None and o_apr.status == ApprovalStatus.PENDING:
                    self.orchestrator.decide_approval(
                        o_apr_id,
                        ApprovalDecisionRequest(
                            actor="founder",
                            decision=ApprovalStatus.REJECTED,
                            note=f"Founder chọn phê duyệt phiên bản v{target_ver} ({pack_id}) thay cho v{other.get('version', 1)}",
                        ),
                    )
                    closed_other_apr = True
            if closed_other_apr or other.get("status") in ("approved_to_send", "awaiting_founder_approval"):
                fresh_other = self.store.get_demo_pack(oid) or other
                fresh_other["status"] = "superseded"
                fresh_other["superseded_by"] = pack_id
                fresh_other["updated_at"] = now
                self.store.put_demo_pack(oid, fresh_other)
                superseded_ids.append(oid)

        # 2) Approve target version via existing PENDING Gate 1, OR create a fresh immutable Gate 1 and approve it
        user_note = req.note.strip()
        decision_note = user_note or f"Founder chọn phê duyệt phiên bản v{target_ver} ({pack_id}) cho {domain}"
        target_apr_id = target.get("approval_id")
        target_apr = self.store.get_approval(target_apr_id) if target_apr_id else None

        if target_apr is not None and target_apr.status == ApprovalStatus.PENDING:
            self.orchestrator.decide_approval(
                target_apr_id,
                ApprovalDecisionRequest(actor="founder", decision=ApprovalStatus.APPROVED, note=decision_note),
            )
            approved_apr_id = target_apr_id
        else:
            ref_link = target.get("demo_url") or target.get("preview_path") or f"/stage1/demo-packs/{pack_id}/preview"
            task, _ = self.orchestrator.create_task(
                TaskCreateRequest(
                    project_id=target.get("lead_id"),
                    from_agent=AgentId.A06,
                    to_agent=AgentId.A10,
                    task_type="send_redesign_demo",
                    priority=Priority.HIGH,
                    input_reference=ref_link,
                    expected_output=f"founder_selected_approved_demo_v{target_ver}",
                    acceptance_criteria=["founder_selected_version", "demo_noindex_private"],
                    idempotency_key=f"stage1:select:{pack_id}:{secrets.token_hex(4)}",
                    requires_approval_action="send_redesign_demo",
                    approval_impact=f"[Chọn duyệt v{target_ver}] Founder chọn phê duyệt demo {domain} phiên bản v{target_ver} ({pack_id})",
                )
            )
            target = self.store.get_demo_pack(pack_id) or target
            target["approval_id"] = task.approval_id
            target["task_id"] = task.task_id
            target["updated_at"] = now
            self.store.put_demo_pack(pack_id, target)
            self.orchestrator.decide_approval(
                task.approval_id,
                ApprovalDecisionRequest(actor="founder", decision=ApprovalStatus.APPROVED, note=decision_note),
            )
            approved_apr_id = task.approval_id

        updated = self.store.get_demo_pack(pack_id) or target
        updated["status"] = "approved_to_send"
        updated["approved_by"] = "founder"
        updated["approved_at"] = now
        updated["approval_note"] = decision_note
        updated["superseded_by"] = ""
        updated["updated_at"] = now
        self.store.put_demo_pack(pack_id, updated)
        self._sync_lead_after_demo(
            updated.get("lead_id"),
            domain=domain,
            next_action=f"Đã duyệt bản xem thử v{target_ver} — gửi khách & hẹn trao đổi 20 phút",
            profile=updated.get("profile"),
            activity_note=f"Giám đốc phê duyệt bản Demo v{target_ver} ({pack_id})",
            promote_to="proposal",
        )
        self.store.append_event({
            "timestamp": now,
            "type": "demo.version_approved",
            "severity": "high",
            "actor": "founder",
            "target_ref": pack_id,
            "details": f"Founder selected & approved {domain} v{target_ver} ({pack_id}) via {approved_apr_id}; superseded={superseded_ids}",
        })
        return {
            "approved_pack_id": pack_id,
            "version": target_ver,
            "domain": domain,
            "approval_id": approved_apr_id,
            "superseded_pack_ids": superseded_ids,
            "pack": {k: v for k, v in updated.items() if k != "html_content"},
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
        has_src_imgs = bool(pack.get("include_source_images") and pack.get("source_images_count"))
        bp = _niche_blueprint(pack.get("niche"))
        report_md = render_comparison_markdown(
            profile, pack["content"], comparison, demo_url, pack.get("niche"), has_source_images=has_src_imgs
        )
        outreach_md = render_demo_outreach_draft_markdown(
            profile, comparison, demo_url, brand_name=str(pack["content"].get("brand_name") or "")
        )

        doc_id = ""
        email_draft_id = ""
        email_draft_to = ""
        if workspace_publisher is not None:
            from .workspace_bridge import publish_workspace_artifacts

            ws_kwargs: dict[str, Any] = {
                "title": f"DEMO_COMPARISON_{pack['domain']}_v{pack.get('version', 1)}",
                "proposal_markdown": report_md,
                "email_to": draft_recipient_email,
                "email_subject": f"[THIETKEVIP Demo Draft] Ban Redesign Demo & Bao cao so sanh website {pack['domain']}",
                "email_markdown": outreach_md,
            }
            if workspace_publisher is publish_workspace_artifacts:
                import tempfile

                with tempfile.TemporaryDirectory(prefix="tkv_cmp_vis_") as tmp_dir:
                    vis_specs = build_comparison_visual_specs(
                        profile["final_url"],
                        demo_url,
                        comparison,
                        Path(tmp_dir),
                        has_source_images=has_src_imgs,
                    )
                    ws_kwargs["doc_batch_ops"] = build_comparison_report_gdocs_batch(
                        profile,
                        pack["content"],
                        comparison,
                        demo_url,
                        bp["label"],
                        bp["buyer"],
                        has_source_images=has_src_imgs,
                    )
                    if vis_specs:
                        ws_kwargs["doc_images_after"] = vis_specs
                    ws = workspace_publisher(**ws_kwargs)
            else:
                ws = workspace_publisher(**ws_kwargs)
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
