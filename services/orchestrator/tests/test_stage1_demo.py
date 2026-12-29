"""Stage 1 tests: Redesign Demo Generator, comparison report, Gate 1, approval propagation."""
from __future__ import annotations

import json
from pathlib import Path

from app.demo_service import (
    PLACEHOLDER,
    DemoService,
    build_redesign_content,
    compare_audits,
    parse_site_profile,
    render_comparison_markdown,
    render_demo_html,
)
from app.engine import OrchestratorEngine
from app.models import ApprovalDecisionRequest, ApprovalStatus, SENSITIVE_APPROVAL_ACTIONS
from app.store import StateStore

SAMPLE = """<html><head><title>Cơ khí ABC - Gia công CNC chính xác</title>
<meta name="description" content="Gia công cơ khí CNC, chế tạo khuôn mẫu tại Bình Dương.">
<meta name="theme-color" content="#1a4f8b"></head><body>
<header><nav><a href="/">Trang chủ</a><a href="/sp">Sản phẩm</a><a href="/lh">Liên hệ</a></nav></header>
<h1>Gia công CNC</h1><h1>Khuôn mẫu</h1>
<h2>Gia công tiện CNC</h2><h2>Chế tạo khuôn ép nhựa</h2><h3>Cắt laser kim loại tấm</h3>
<p>Chúng tôi chuyên gia công các chi tiết cơ khí chính xác theo bản vẽ cho nhà máy sản xuất.</p>
<p>Xưởng được trang bị máy CNC và đội ngũ kỹ thuật vận hành theo quy trình kiểm soát chất lượng.</p>
<p>Địa chỉ: 12 Đường số 5, KCN Sóng Thần, Bình Dương</p>
<a href="tel:0908123456">0908 123 456</a> <span>sales@abc.vn</span>
<script>var x='#ff0000';</script></body></html>"""

OLD_AUDIT = {
    "audit_id": "old1",
    "final_url": "https://abc.vn/",
    "psi": {"strategy": "mobile", "scores": {"performance": 55, "seo": 80, "accessibility": 70, "best-practices": 90},
            "metrics": {"lcpMs": 5200, "cls": 0.4, "tbtMs": 300}},
    "findings": [
        {"id": "MOB-VIEWPORT", "severity": "high", "issue": "Thiếu meta viewport"},
        {"id": "CRO-NO-FORM", "severity": "medium", "issue": "Không có form"},
        {"id": "SEO-H1-MULTI", "severity": "low", "issue": "Nhiều H1"},
    ],
}
NEW_AUDIT = {
    "audit_id": "new1",
    "final_url": "https://demo.web.app/",
    "psi": {"strategy": "mobile", "scores": {"performance": 98, "seo": 66, "accessibility": 96, "best-practices": 100},
            "metrics": {"lcpMs": 1400, "cls": 0.0, "tbtMs": 0}},
    "findings": [{"id": "SEO-NOINDEX", "severity": "critical", "issue": "noindex (chủ đích cho demo)"}],
}


def test_parse_site_profile_grounded():
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    assert p["domain"] == "abc.vn"
    assert p["site_name"] == "Cơ khí ABC"
    assert "0908123456" in p["phones"]
    assert p["emails"] == ["sales@abc.vn"]
    assert "Sóng Thần" in p["address"]
    assert p["brand_colors"][0] == "#1a4f8b"
    assert "Gia công tiện CNC" in p["headings"]
    assert "Sản phẩm" in p["nav"]


def test_fallback_content_never_invents_facts(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    c = build_redesign_content(p, niche="manufacturing")
    assert c["source"] == "deterministic_fallback"
    assert c["trust_points"] == []
    assert any(f["a"] == PLACEHOLDER for f in c["faq"])
    assert "bản vẽ" in c["primary_cta"].lower()


def test_llm_content_merged_and_bad_llm_falls_back():
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    good = lambda _: "```json\n" + json.dumps({"hero_title": "Gia công CNC theo bản vẽ", "services": [{"title": "Tiện CNC", "desc": "x"}]}) + "\n```"
    c = build_redesign_content(p, niche="manufacturing", llm=good)
    assert c["source"] == "gemini" and c["hero_title"] == "Gia công CNC theo bản vẽ"
    c2 = build_redesign_content(p, niche="manufacturing", llm=lambda _: "not json")
    assert c2["source"] == "deterministic_fallback" and "llm_error" in c2


def test_grounding_guard_drops_unsupported_claims():
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    llm = lambda _: json.dumps({
        "hero_title": "Gia công CNC",
        "services": [{"title": "Tiện CNC", "desc": "x"}],
        "value_props": [{"title": "Gia công chính xác theo bản vẽ", "desc": "a"}, {"title": "Đạt chứng nhận ISO 9001", "desc": "b"}],
        "trust_points": ["20 năm kinh nghiệm", "Quy trình kiểm soát chất lượng"],
    })
    c = build_redesign_content(p, llm=llm)
    titles = [v["title"] for v in c["value_props"]]
    assert "Gia công chính xác theo bản vẽ" in titles and "Đạt chứng nhận ISO 9001" not in titles
    assert len(titles) >= 3
    assert c["trust_points"] == ["Quy trình kiểm soát chất lượng"]
    assert "20 năm kinh nghiệm" in c["ungrounded_removed"]


def test_render_demo_html_is_safe_fast_and_noindex():
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    c = build_redesign_content(p, llm=lambda _: json.dumps({"hero_title": "<script>alert(1)</script>", "services": [{"title": "A", "desc": "B"}]}))
    h = render_demo_html(c, p, "2027-01-22T00:00:00Z")
    assert 'name="robots" content="noindex' in h
    assert 'name="viewport"' in h and 'lang="vi"' in h
    assert h.count("<h1>") == 1
    assert "<script>alert(1)</script>" not in h and "&lt;script&gt;" in h
    assert "application/ld+json" in h and "<form" in h and "tel:0908123456" in h
    assert "BẢN DEMO ĐỀ XUẤT" in h
    assert "<img" not in h  # no third-party/copyrighted images in demo


def test_compare_audits_and_report_use_only_measured_numbers():
    cmp = compare_audits(OLD_AUDIT, NEW_AUDIT)
    perf = next(r for r in cmp["score_rows"] if r["metric"] == "performance")
    assert perf == {"metric": "performance", "old": 55, "new": 98, "delta": 43}
    lcp = next(r for r in cmp["score_rows"] if r["metric"] == "LCP (s)")
    assert lcp["old"] == 5.2 and lcp["new"] == 1.4
    assert cmp["resolved_finding_ids"] == ["CRO-NO-FORM", "MOB-VIEWPORT", "SEO-H1-MULTI"]
    assert cmp["new_finding_ids"] == []
    assert cmp["intentional_demo_findings"] == ["SEO-NOINDEX"]
    assert cmp["severity_points_new"] == 0
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    md = render_comparison_markdown(p, build_redesign_content(p, llm=lambda _: "x"), cmp, "https://demo.web.app/", "manufacturing")
    assert "| Tốc độ mở trang trên điện thoại | 55 | 98 | +43 điểm ✓ |" in md
    assert "Những Hạn chế Hiện tại" in md and "Phù hợp Doanh nghiệp" in md and "Cam kết Minh bạch" in md


def test_demo_pack_gate1_and_approval_propagation(tmp_path: Path):
    store = StateStore()
    engine = OrchestratorEngine(store)
    svc = DemoService(store, engine, out_root=tmp_path)
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    built = svc.build("https://abc.vn/", niche="manufacturing", profile=p, llm=lambda _: "x", old_audit=OLD_AUDIT)
    pack = built["pack"]
    assert Path(pack["local_path"]).exists() and pack["status"] == "built"
    assert "send_redesign_demo" in SENSITIVE_APPROVAL_ACTIONS

    final = svc.finalize(pack["id"], "https://demo.web.app/", OLD_AUDIT, NEW_AUDIT)
    assert final["status"] == "awaiting_founder_approval"
    task = store.get_task(final["task_id"])
    assert task.status.value == "blocked"

    engine.decide_approval(final["approval_id"], ApprovalDecisionRequest(actor="founder", decision=ApprovalStatus.APPROVED, note="ok"))
    assert store.get_demo_pack(pack["id"])["status"] == "approved_to_send"
    assert store.get_task(final["task_id"]).status.value == "assigned"


def test_stage1_demo_pack_api_and_workspace_publish(tmp_path: Path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    store = StateStore()
    app = create_app(store=store)
    app.state.demos.out_root = tmp_path
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    pack = app.state.demos.build("https://abc.vn/", niche="manufacturing", profile=p, llm=lambda _: "x", old_audit=OLD_AUDIT)["pack"]

    def fake_ws(**kwargs):
        return {
            "doc_id": "doc-demo-1",
            "doc_url": "https://docs.google.com/document/d/doc-demo-1/edit",
            "draft_id": "draft-demo-1",
            "draft_to": kwargs["email_to"],
        }

    final = app.state.demos.finalize(
        pack["id"],
        "https://thietkevip--d-test.web.app/",
        OLD_AUDIT,
        NEW_AUDIT,
        workspace_publisher=fake_ws,
        draft_recipient_email="vanhoai@gmail.com",
    )
    assert final["report_doc_url"] == "https://docs.google.com/document/d/doc-demo-1/edit"
    assert final["email_draft_id"] == "draft-demo-1"
    assert "Từ chối" in final["email_markdown"]

    client = TestClient(app)
    r_list = client.get("/stage1/demo-packs")
    assert r_list.status_code == 200 and r_list.json()["count"] == 1
    r_one = client.get(f"/stage1/demo-packs/{pack['id']}")
    assert r_one.status_code == 200 and r_one.json()["id"] == pack["id"]
    assert client.get("/stage1/demo-packs/DEMO-missing").status_code == 404
    dash = client.get("/dashboard/full").json()
    assert dash["business"]["demo_packs_total"] == 1
    assert dash["business"]["demo_packs"][0]["report_doc_url"] == "https://docs.google.com/document/d/doc-demo-1/edit"


def test_stage1_demo_redesign_revision_and_live_preview(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    store = StateStore()
    app = create_app(store=store)
    app.state.demos.out_root = tmp_path
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    v1 = app.state.demos.build("https://abc.vn/", niche="manufacturing", profile=p, llm=lambda _: "x", old_audit=OLD_AUDIT)["pack"]
    v1 = app.state.demos.finalize(v1["id"], "https://v1.web.app/", OLD_AUDIT, NEW_AUDIT)
    v1_apr = v1["approval_id"]

    client = TestClient(app)
    # Invalid color_override rejected with 422
    assert client.post(f"/stage1/demo-packs/{v1['id']}/redesign", json={
        "feedback": "Đổi màu đỏ đậm hơn",
        "color_override": "not-a-hex",
    }).status_code == 422

    # Request redesign v2 (industrial_bold + #991b1b + custom CTA)
    r2 = client.post(f"/stage1/demo-packs/{v1['id']}/redesign", json={
        "feedback": "Nhấn mạnh năng lực gia công CNC chính xác và khuôn mẫu, dùng bố cục công nghiệp đậm",
        "color_override": "#991b1b",
        "layout_style": "industrial_bold",
        "cta_override": "Gửi bản vẽ CNC ngay",
        "refetch_source": False,
    })
    assert r2.status_code == 200
    body = r2.json()
    v2 = body["pack"]
    assert v2["version"] == 2
    assert v2["parent_pack_id"] == v1["id"]
    assert v2["status"] == "awaiting_founder_approval"
    assert v2["approval_id"] != v1_apr

    # Old v1 pack marked revision_requested & its pending Gate 1 superseded cleanly
    assert store.get_demo_pack(v1["id"])["status"] == "revision_requested"
    assert store.get_approval(v1_apr).status == ApprovalStatus.REJECTED

    # Live preview route serves redesigned HTML with custom color, style, CTA & noindex headers
    prev = client.get(body["preview_path"])
    assert prev.status_code == 200
    assert "text/html" in prev.headers["content-type"]
    assert "noindex" in prev.headers.get("x-robots-tag", "")
    assert "#991b1b" in prev.text
    assert "Gửi bản vẽ CNC ngay" in prev.text
    assert "#0b1320" in prev.text  # industrial_bold CSS

    # Second redesign with a long multi-line brief (>3000 chars) creates v3 cleanly without 422
    long_brief = "1. Mục tiêu & đánh giá hiện trạng\n" + ("• Cải thiện UX/UI mobile, nhấn mạnh dịch vụ cốt lõi, tăng chuyển đổi B2B.\n" * 60)
    assert len(long_brief) > 3000
    r3 = client.post(f"/stage1/demo-packs/{v2['id']}/redesign", json={
        "feedback": long_brief,
        "layout_style": "modern_minimal",
        "refetch_source": False,
    })
    assert r3.status_code == 200 and r3.json()["pack"]["version"] == 3


def test_stage1_private_google_sites_edit_blocked_without_screenshot_and_bespoke_html_sanitized(tmp_path: Path):
    import base64
    from fastapi.testclient import TestClient

    from app.demo_service import DemoRedesignRequest, sanitize_and_guard_demo_html
    from app.main import create_app

    store = StateStore()
    app = create_app(store=store)
    app.state.demos.out_root = tmp_path
    sample_with_imgs = SAMPLE + '<img src="/images/may cnc 1.jpg" alt="Máy CNC"><img src="/images/blank.gif">'
    p = parse_site_profile(sample_with_imgs, "https://abc.vn/")
    assert len(p["images"]) == 1 and "may%20cnc%201.jpg" in p["images"][0]["url"]

    v1 = app.state.demos.build("https://abc.vn/", niche="manufacturing", profile=p, llm=lambda _: "x", old_audit=OLD_AUDIT)["pack"]
    client = TestClient(app)

    # Private Google Sites /edit URL WITHOUT screenshot -> 400 with clear Vietnamese instruction
    bad = client.post(f"/stage1/demo-packs/{v1['id']}/redesign", json={
        "feedback": "tôi muốn follow https://sites.google.com/d/1J-abc/p/1hXYZ/edit",
        "refetch_source": False,
    })
    assert bad.status_code == 400
    assert "Ctrl+V" in bad.json()["detail"]

    # Bespoke multimodal AI HTML path with fake reference image + unsafe <script> gets sanitized cleanly
    fake_png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 200).decode()
    captured_parts = []

    def fake_html_llm(parts):
        captured_parts.extend(parts)
        return (
            '```html\n<!doctype html><html lang="vi"><head><title>ABC Custom</title>'
            '<script type="application/ld+json">{"@type":"Organization"}</script>'
            '<script>evil()</script></head><body><h1>Bản Thiết Kế Tùy Biến</h1>'
            '<img src="https://abc.vn/images/may%20cnc%201.jpg" alt="Máy CNC"></body></html>\n```',
            "gemini-3.5-flash",
        )

    res = app.state.demos.request_redesign(
        v1["id"],
        DemoRedesignRequest(
            feedback="Thiết kế giống ảnh mẫu, dùng ảnh máy CNC thật",
            design_mode="ai_custom",
            include_source_images=True,
            reference_image_base64=fake_png,
            refetch_source=False,
        ),
        html_llm=fake_html_llm,
    )
    assert res["model_used"] == "gemini-3.5-flash"
    assert res["pack"]["has_reference_image"] is True
    assert len(captured_parts) == 2  # prompt + multimodal image Part!
    saved = store.get_demo_pack(res["pack"]["id"])
    html_out = saved["html_content"]
    assert html_out.lower().startswith("<!doctype html>")
    assert "evil()" not in html_out
    assert 'application/ld+json' in html_out
    assert 'name="robots" content="noindex' in html_out
    assert "BẢN DEMO ĐỀ XUẤT" in html_out
    assert "Bản Thiết Kế Tùy Biến" in html_out
    assert len(saved["profile"]["images"]) == 1

    # Direct sanitizer check
    safe = sanitize_and_guard_demo_html("<html><head></head><body><a href='javascript:alert(1)'>x</a></body></html>", "ABC", "abc.vn", "2027-01-01")
    assert "javascript:" not in safe and "BẢN DEMO ĐỀ XUẤT" in safe


def test_google_sites_full_page_embed_extraction_and_tailwind_sanitizer():
    import html as html_lib
    from app.demo_service import inspect_reference_url, sanitize_and_guard_demo_html

    inner = """<!DOCTYPE html><html lang="vi"><head>
    <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;700&display=swap" rel="stylesheet" />
    <script src="https://cdn.tailwindcss.com"></script>
    <script>tailwind.config = { theme: { extend: { colors: { deepnavy: '#00284D', brandred: '#D71920' } } } };</script>
    <style>.bg-tech-grid { background-color: #EDF4FB; }</style>
    </head><body><header class="sticky top-0">Logo</header>
    <section class="bg-deepnavy text-white"><i data-lucide="shield-check"></i><img src="https://images.unsplash.com/photo-123" alt="Ref"><h1>Mẫu Công Nghiệp</h1></section>
    <footer class="bg-deepnavy">Footer</footer></body></html>"""
    google_sites_shell = f'<html><body><div data-code="{html_lib.escape(inner, quote=True)}"></div></body></html>'

    info = inspect_reference_url(
        "https://sites.google.com/view/sampledemo/full-page-embed",
        fetcher=lambda u: (google_sites_shell, u),
    )
    assert info["accessible"] is True
    assert info["is_google_sites_embed"] is True
    bp = info["blueprint"]
    assert bp["uses_tailwind"] is True
    assert "#00284D" in bp["tailwind_config"]
    assert ".bg-tech-grid" in bp["custom_css"]
    assert len(bp["google_fonts_links"]) == 1
    assert len(bp["sections_sample"]) == 1
    assert "images.unsplash.com" not in bp["sections_sample"][0]
    assert "[THAY_BANG_ANH_THAT_CUA_DOANH_NGHIEP]" in bp["sections_sample"][0]

    # Sanitizer strips ```html fence, keeps safe Tailwind CDN + pure tailwind.config, auto-injects Lucide for data-lucide, strips malicious JS
    mixed = "```html\n" + inner.replace(
        "</body>",
        "<script>tailwind.config = { x: fetch('https://evil.test') };</script><script>alert(1)</script></body>",
    ) + "\n```"
    cleaned = sanitize_and_guard_demo_html(mixed, "Cơ Khí ABC", "abc.vn", "2027-01-22")
    assert cleaned.lower().startswith("<!doctype html>")
    assert 'https://cdn.tailwindcss.com' in cleaned
    assert "#00284D" in cleaned
    assert "https://unpkg.com/lucide@latest" in cleaned
    assert "lucide.createIcons()" in cleaned
    assert "evil.test" not in cleaned and "alert(1)" not in cleaned
    assert "BẢN DEMO ĐỀ XUẤT" in cleaned


def test_stage1_select_specific_version_to_approve(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    store = StateStore()
    app = create_app(store=store)
    app.state.demos.out_root = tmp_path
    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    v1 = app.state.demos.build("https://abc.vn/", niche="manufacturing", profile=p, llm=lambda _: "x", old_audit=OLD_AUDIT)["pack"]
    v1 = app.state.demos.finalize(v1["id"], "https://v1.web.app/", OLD_AUDIT, NEW_AUDIT)

    client = TestClient(app)
    v2 = client.post(f"/stage1/demo-packs/{v1['id']}/redesign", json={"feedback": "Bản v2 tối giản", "refetch_source": False}).json()["pack"]
    v3 = client.post(f"/stage1/demo-packs/{v2['id']}/redesign", json={"feedback": "Bản v3 công nghiệp", "refetch_source": False}).json()["pack"]
    v3_apr = v3["approval_id"]

    # Non-founder rejected with 403
    assert client.post(f"/stage1/demo-packs/{v1['id']}/approve", json={"actor": "A06", "note": "bypass"}).status_code == 403

    # Founder picks OLDER version v1 while v3 is currently pending -> v1 approved via fresh immutable Gate 1, v3 superseded & pending closed
    r_v1 = client.post(f"/stage1/demo-packs/{v1['id']}/approve", json={"actor": "founder", "note": "Ưng bố cục v1 hơn"})
    assert r_v1.status_code == 200
    body = r_v1.json()
    assert body["approved_pack_id"] == v1["id"] and body["version"] == 1
    assert v3["id"] in body["superseded_pack_ids"]
    assert store.get_demo_pack(v1["id"])["status"] == "approved_to_send"
    assert store.get_demo_pack(v3["id"])["status"] == "superseded"
    assert store.get_approval(v3_apr).status == ApprovalStatus.REJECTED
    assert store.get_approval(body["approval_id"]).status == ApprovalStatus.APPROVED

    # Re-approving same already-approved v1 returns 409 Conflict
    assert client.post(f"/stage1/demo-packs/{v1['id']}/approve", json={"actor": "founder"}).status_code == 409

    # Founder changes mind and switches approval to v2 -> v2 becomes approved_to_send, v1 cleanly superseded
    r_v2 = client.post(f"/stage1/demo-packs/{v2['id']}/approve", json={"actor": "founder", "note": "Đổi sang v2"})
    assert r_v2.status_code == 200
    assert store.get_demo_pack(v2["id"])["status"] == "approved_to_send"
    assert store.get_demo_pack(v1["id"])["status"] == "superseded"

    # Approving a currently-pending version (v4) reuses its pending Gate 1 cleanly
    v4 = client.post(f"/stage1/demo-packs/{v2['id']}/redesign", json={"feedback": "Bản v4 cuối", "refetch_source": False}).json()["pack"]
    r_v4 = client.post(f"/stage1/demo-packs/{v4['id']}/approve", json={"actor": "founder", "note": "Chốt v4"})
    assert r_v4.status_code == 200
    assert r_v4.json()["approval_id"] == v4["approval_id"]
    assert store.get_demo_pack(v4["id"])["status"] == "approved_to_send"
    assert store.get_demo_pack(v2["id"])["status"] == "revision_requested"
    assert sum(1 for x in store.all_demo_packs() if x.get("status") == "approved_to_send") == 1


def test_crm_lead_update_activity_log_and_build_demo_from_lead(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.crm_models import LeadIngestRequest, LeadNiche
    from app.demo_service import BuildDemoFromLeadRequest
    from app.main import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    store = StateStore()
    app = create_app(store=store)
    app.state.demos.out_root = tmp_path
    ing = app.state.sales.ingest_lead(
        LeadIngestRequest(
            legal_name="Công ty TNHH Cơ khí ABC",
            website="https://abc.vn",
            niche=LeadNiche.SAN_XUAT_B2B,
            province="Bình Dương",
            source_url="https://abc.vn",
        )
    )
    lead_id = ing["lead"]["id"]
    client = TestClient(app)

    # Invalid follow_up_date rejected (422)
    assert client.patch(f"/leads/{lead_id}", json={"follow_up_date": "23/12/2026"}).status_code == 422

    # Founder updates contact, follow-up date, estimated value & logs a call
    r_upd = client.patch(
        f"/leads/{lead_id}",
        json={
            "status": "contacted",
            "contact_person": "Anh Hùng – Giám đốc",
            "primary_contact": "sales@abc.vn | 0908111222",
            "follow_up_date": "2026-12-26",
            "estimated_value_vnd": 15000000,
            "notes": "Cần redesign website catalog CNC",
            "log_channel": "call",
            "log_note": "Đã gọi giới thiệu và xin gửi bản Demo",
        },
    )
    assert r_upd.status_code == 200
    ld = r_upd.json()
    assert ld["status"] == "contacted"
    assert ld["contact_person"] == "Anh Hùng – Giám đốc"
    assert ld["estimated_value_vnd"] == 15000000
    assert len(ld["activity_log"]) == 1 and ld["activity_log"][0]["channel"] == "call"

    # Build Stage 1 Demo directly from Lead (auto-opens Gate 1 + updates lead.next_action & activity_log)
    res = app.state.demos.build_from_lead(
        BuildDemoFromLeadRequest(lead_id=lead_id, design_mode="template"),
        llm=lambda _: "x",
        fetcher=lambda u: (SAMPLE, u),
    )
    assert res["pack"]["version"] == 1
    assert res["pack"]["lead_id"] == lead_id
    assert res["pack"]["status"] == "awaiting_founder_approval"
    assert "Từ chối" in res["pack"]["email_markdown"]
    updated_lead = store.get_lead(lead_id)
    assert res["approval_id"] in updated_lead.next_action
    assert len(updated_lead.activity_log) == 2

    # Dashboard returns new CRM fields & pipeline_value_vnd
    dash = client.get("/dashboard/full").json()
    assert dash["version"] == "0.13.0"
    assert "pipeline_value_vnd" in dash["business"]
    assert dash["business"]["leads"][0]["contact_person"] == "Anh Hùng – Giám đốc"


def test_executive_comparison_report_ux_ui_template():
    from app.comparison_templates import build_comparison_report_gdocs_batch
    from app.demo_service import compare_audits, fallback_redesign_content, render_comparison_markdown

    p = parse_site_profile(SAMPLE, "https://abc.vn/")
    content = fallback_redesign_content(p, "manufacturing")
    comp = compare_audits(OLD_AUDIT, NEW_AUDIT)
    demo_url = "https://thietkevip--d-test.web.app/"

    md = render_comparison_markdown(p, content, comp, demo_url, "manufacturing")
    assert "BÁO CÁO ĐÁNH GIÁ WEBSITE & BẢN MẪU NÂNG CẤP" in md
    assert "Tốc độ mở trang trên điện thoại" in md
    assert "Ấn tượng 5 giây đầu" in md
    assert "noindex" in md

    batch = build_comparison_report_gdocs_batch(p, content, comp, demo_url, "Sản xuất / Cơ khí / Công nghiệp", "Phòng mua hàng, kỹ sư, chủ doanh nghiệp B2B")
    assert batch[0]["op"] == "set-default-style"
    assert batch[1]["op"] == "delete-bullets"
    assert sum(1 for o in batch if o["op"] == "insert-table") == 1
    assert sum(1 for o in batch if o["op"] == "horizontal-rule") == 2
    # Non-tech regression check: no raw technical error IDs leaked in client table
    tbl = next(o for o in batch if o["op"] == "insert-table")
    flat_tbl = " ".join(" ".join(r) for r in tbl["table_data"])
    assert "MOB-VIEWPORT" not in flat_tbl and "CWV-CLS-POOR" not in flat_tbl

    from app.doc_visuals import build_comparison_scores_html, build_comparison_ux_roadmap_html

    assert "Tốc độ điện thoại" in build_comparison_scores_html(comp)
    assert "Lộ trình Hợp tác" in build_comparison_ux_roadmap_html(comp)







