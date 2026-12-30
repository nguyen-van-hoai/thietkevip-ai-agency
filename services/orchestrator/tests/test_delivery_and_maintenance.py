"""Full test suite for Phase 4–5: WF05 Onboarding, WF06 PM, WF07 UX/UI, WF08 WP Staging, WF09 QA, WF10 Maintenance."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.store import StateStore


def _fake_probe_ok(url: str):
    return {
        "url": url,
        "http_status": 200,
        "latency_ms": 220,
        "form_ok": True,
        "ssl_valid": True,
        "ssl_expires_at": "2027-06-01T00:00:00Z",
        "ssl_days_remaining": 160,
        "error": None,
    }


def _fake_probe_incident(url: str):
    return {
        "url": url,
        "http_status": 503,
        "latency_ms": 4200,
        "form_ok": False,
        "ssl_valid": True,
        "ssl_expires_at": "2026-12-28T00:00:00Z",
        "ssl_days_remaining": 6,
        "error": None,
    }


def _fake_qa_probe_ok(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": 200,
        "latency_ms": 190,
        "ssl_valid": True,
        "ssl_days_remaining": 150,
        "html": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Bản chạy thử Website Doanh nghiệp B2B</title></head>"
            "<body><h1>Giải pháp Cơ khí Chính xác B2B</h1>"
            "<p>Năng lực nhà xưởng đạt chuẩn chất lượng công nghiệp, nhận gia công theo bản vẽ và báo giá nhanh trong 2 giờ.</p>"
            "<form><input name='phone'/><button>Gửi báo giá</button></form></body></html>"
        ),
        "error": None,
    }


def _fake_qa_probe_dead(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": None,
        "latency_ms": 120,
        "ssl_valid": False,
        "ssl_days_remaining": None,
        "html": "",
        "error": "Không tìm thấy tên miền trên DNS (máy chủ chạy thử chưa được cấu hình hoặc sai đường dẫn)",
    }


def test_e2e_wf05_to_wf09_all_hard_gates_and_defect_retest():
    client = TestClient(create_app(store=StateStore(), maintenance_probe=_fake_probe_ok, qa_probe=_fake_qa_probe_ok))

    # 1. WF05 Onboard + Idempotency by contract_id
    r1 = client.post("/workflows/wf05/onboard", json={
        "contract_id": "CTR-SIM-001",
        "customer_name": "Công ty Cơ khí Tấn Tài",
        "domain": "cokhitantai.com",
        "package_code": "RDS-1",
        "price_vnd": 15_000_000,
        "is_simulation": True,
    })
    assert r1.status_code == 200 and r1.json()["deduplicated"] is False
    pid = r1.json()["project"]["id"]
    assert pid.startswith("PRJ-SIM-")
    assert "[SIMULATION]" in r1.json()["project"]["customer_name"]

    r1_dup = client.post("/workflows/wf05/onboard", json={
        "contract_id": "CTR-SIM-001",
        "customer_name": "Dup",
        "domain": "cokhitantai.com",
        "is_simulation": True,
    })
    assert r1_dup.status_code == 200 and r1_dup.json()["deduplicated"] is True

    # 2. WF07 blocked before Brief approval -> 409
    assert client.post(f"/workflows/wf07/ux-ui/{pid}", json={}).status_code == 409

    # Approve Brief (M1) -> WF07 succeeds
    assert client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf07/ux-ui/{pid}", json={}).status_code == 200

    # 3. WF06 Scope Change Request creates hard Approval Gate ('scope_change')
    cr = client.post(f"/projects/{pid}/change-request", json={
        "title": "Thêm trang tra cứu catalog PDF",
        "description": "Khách hàng yêu cầu bổ sung trang thư viện tài liệu kỹ thuật",
        "estimated_hours": 4,
    })
    assert cr.status_code == 200
    assert cr.json()["change_request"]["estimated_cost_vnd"] == 2_000_000
    assert cr.json()["task"]["status"] == "blocked"

    # 4. WF08 blocked before Design Freeze -> 409
    assert client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.cokhitantai.com"}).status_code == 409

    # Design Freeze (M2, M3) -> WF08 blocks live production URL (403) & accepts staging URL (200)
    assert client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://cokhitantai.com"}).status_code == 403
    assert client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.cokhitantai.com"}).status_code == 200

    # 5. WF09 blocks developer A07 self-QA -> 403
    assert client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A07"}).status_code == 403

    # A09 logs High defect -> Fail -> bounces stage back to 'dev'
    qa_fail = client.post(f"/workflows/wf09/qa/{pid}", json={
        "actor": "A09",
        "defects": [{
            "id": "DEF-001",
            "severity": "high",
            "title": "Hero image thiếu explicit height gây CLS 0.31 trên 375px",
            "steps_to_reproduce": "Mở staging trên mobile 375px",
            "evidence": "PSI CLS=0.31",
            "status": "open",
        }],
    })
    assert qa_fail.status_code == 200
    assert qa_fail.json()["qa_report"]["release_recommendation"] == "fail"
    assert qa_fail.json()["project"]["stage"] == "dev"

    # A07 fixes & pushes v1.1-staging -> A09 retests -> Pass -> auto-creates hard 'prod_deploy' Approval Gate
    assert client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.cokhitantai.com", "build_version": "v1.1-staging"}).status_code == 200
    qa_pass = client.post(f"/workflows/wf09/qa/{pid}", json={
        "actor": "A09",
        "build_version": "v1.1-staging",
        "defects": [{
            "id": "DEF-001",
            "severity": "high",
            "title": "Hero image thiếu explicit height gây CLS 0.31 trên 375px",
            "steps_to_reproduce": "Mở staging trên mobile 375px",
            "evidence": "Retest PSI CLS=0.01",
            "status": "verified",
        }],
    })
    assert qa_pass.status_code == 200
    assert qa_pass.json()["qa_report"]["release_recommendation"] == "pass"
    prod_apr_id = qa_pass.json()["qa_report"]["prod_deploy_approval_id"]
    assert prod_apr_id is not None

    # 6. Handover blocked before Founder approves prod_deploy -> 403
    assert client.post(f"/projects/{pid}/handover", json={"production_url": "https://cokhitantai.com"}).status_code == 403

    # Founder approves prod_deploy -> Handover succeeds (M6, M7 done, stage=maintenance)
    assert client.post(f"/approvals/{prod_apr_id}/decide", json={"actor": "founder", "decision": "approved"}).status_code == 200
    ho = client.post(f"/projects/{pid}/handover", json={"production_url": "https://cokhitantai.com"})
    assert ho.status_code == 200
    assert ho.json()["stage"] == "maintenance"
    assert all(m["status"] == "done" for m in ho.json()["milestones"])

    # Simulation project must NOT inflate live revenue or live active_projects in /dashboard/full
    dash = client.get("/dashboard/full").json()
    assert dash["business"]["active_projects"] == 0
    assert dash["business"]["simulation_projects"] == 1
    assert dash["business"]["revenue_vnd"] == 0


def test_wf10_maintenance_ok_incident_and_ssrf_block():
    c_ok = TestClient(create_app(store=StateStore(), maintenance_probe=_fake_probe_ok))
    r = c_ok.post("/workflows/wf10/maintenance-check", json={"project_id": "PRJ-1", "url": "https://thietkevip.com/"})
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["ssl_days_remaining"] == 160

    # SSRF blocked -> 400
    assert c_ok.post("/workflows/wf10/maintenance-check", json={"project_id": "PRJ-1", "url": "http://127.0.0.1/"}).status_code == 400

    # Incident detection (HTTP 503 + SSL < 14 days)
    c_inc = TestClient(create_app(store=StateStore(), maintenance_probe=_fake_probe_incident))
    r2 = c_inc.post("/workflows/wf10/maintenance-check", json={"project_id": "PRJ-1", "url": "https://down.vn/"})
    assert r2.status_code == 200 and r2.json()["status"] == "incident" and len(r2.json()["findings"]) >= 2


def test_professional_handover_and_ux_ui_templates():
    from app.delivery_service import ProjectMilestone, ProjectRecord, QADefect, QAReportRecord
    from app.handover_templates import (
        build_handover_gdocs_batch,
        build_ux_ui_spec_gdocs_batch,
        render_handover_markdown,
        render_ux_ui_spec_markdown,
    )

    proj = ProjectRecord(
        id="PRJ-DEMO-01",
        contract_id="HD-2026-001",
        customer_id="CUST-01",
        customer_name="Công ty TNHH Cơ khí Minh Phát",
        domain="minhphat.vn",
        package_code="RDS-1",
        price_vnd=15_000_000,
        is_simulation=False,
        design_frozen=True,
        staging_url="https://staging.minhphat.vn",
        drive_folder_url="https://drive.google.com/drive/folders/test",
        brief_doc_url="https://docs.google.com/document/d/brief/edit",
        ux_ui_doc_url="https://docs.google.com/document/d/uxui/edit",
        ux_ui_package={
            "sitemap": ["Trang chủ (Hero B2B)", "Sản phẩm (Danh mục lọc)"],
            "addressed_audit_findings": ["MOB-VIEWPORT", "SEO-H1-MISSING"],
            "design_tokens": {"colors": {"primary": "#0F3D6E", "accent": "#D97706"}},
            "open_questions": ["Xác nhận ảnh nhà xưởng"],
            "assumptions": ["Chưa phỏng vấn khách cuối"],
        },
        wp_build_manifest={"theme": "astra-child-tkv", "plugins": ["litespeed-cache"], "redirect_301_count": 12},
        milestones=[ProjectMilestone(code="M1", name="Brief", owner_agent="A10")],
        qa_reports=[
            QAReportRecord(
                id="QA-01",
                project_id="PRJ-DEMO-01",
                build_version="v1.0",
                staging_url="https://staging.minhphat.vn",
                tested_by="A09",
                checks_passed=["navigation_and_links_no_404"],
                defects=[QADefect(id="D1", severity="high", title="CLS", steps_to_reproduce="m", evidence="e", status="verified")],
                release_recommendation="pass",
            )
        ],
    )

    ho_md = render_handover_markdown(proj, "https://minhphat.vn/")
    assert "HỒ SƠ BÀN GIAO WEBSITE & HƯỚNG DẪN SỬ DỤNG" in ho_md
    assert "Bảng màu" in ho_md and "QUY TẮC BẢO MẬT" in ho_md and "ĐẠI DIỆN KHÁCH HÀNG" in ho_md

    ho_batch = build_handover_gdocs_batch(proj, "https://minhphat.vn/", include_preview_anchor=True)
    assert ho_batch[0]["op"] == "set-default-style"
    assert ho_batch[1]["op"] == "delete-bullets"
    assert sum(1 for o in ho_batch if o["op"] == "insert-table") == 4
    assert sum(1 for o in ho_batch if o["op"] == "horizontal-rule") == 2
    ho_text = " ".join(str(o.get("text", "")) + " ".join(str(r.get("text", "")) for r in o.get("runs", [])) for o in ho_batch)
    assert "astra-child-tkv" not in ho_text and "Gate 3" not in ho_text

    ux_md = render_ux_ui_spec_markdown(proj)
    assert "BẢN CHỐT GIAO DIỆN & BỐ CỤC WEBSITE" in ux_md
    ux_batch = build_ux_ui_spec_gdocs_batch(proj, include_preview_anchor=True)
    assert ux_batch[0]["op"] == "set-default-style"
    assert ux_batch[1]["op"] == "delete-bullets"
    assert sum(1 for o in ux_batch if o["op"] == "horizontal-rule") == 2
    ux_text = " ".join(str(o.get("text", "")) + " ".join(str(r.get("text", "")) for r in o.get("runs", [])) for o in ux_batch)
    assert "Design Freeze" not in ux_text and "MOB-VIEWPORT" not in ux_text

    # Pure HTML builders in doc_visuals produce crisp non-tech visual cards/charts without requiring Chrome
    from app.doc_visuals import (
        build_handover_overview_html,
        build_project_brief_checklist_html,
        build_project_brief_overview_html,
        build_qa_guide_aftercare_html,
        build_ux_design_system_html,
        build_ux_personas_html,
    )
    from app.handover_templates import build_project_brief_gdocs_batch, render_project_brief_markdown

    ho_html = build_handover_overview_html(proj)
    assert "Bước 1" in ho_html and "A05" not in ho_html and "A09" not in ho_html
    assert "#0F3D6E" in build_ux_design_system_html(proj)
    assert "90 ngày" in build_qa_guide_aftercare_html(proj)
    assert "Chủ doanh nghiệp" in build_ux_personas_html(proj)
    assert "4 Mục tiêu" in build_project_brief_overview_html(proj)
    assert "01 · Hợp đồng" in build_project_brief_checklist_html(proj)

    brief_md = render_project_brief_markdown(proj)
    assert "KẾ HOẠCH KHỞI ĐỘNG DỰ ÁN WEBSITE" in brief_md
    brief_batch = build_project_brief_gdocs_batch(proj)
    assert brief_batch[0]["op"] == "set-default-style"
    assert brief_batch[1]["op"] == "delete-bullets"
    assert sum(1 for o in brief_batch if o["op"] == "insert-table") == 2
    assert sum(1 for o in brief_batch if o["op"] == "horizontal-rule") == 2


def test_cloud_run_onboard_with_provision_workspace_falls_back_cleanly_without_gdrive(monkeypatch):
    """On Cloud Run (no local gdrive/gdocs CLI), provision_workspace=True must succeed & serve built-in HTML docs."""
    from app import delivery_service

    monkeypatch.setattr(delivery_service, "is_workspace_cli_available", lambda: False)
    client = TestClient(create_app(store=StateStore(), maintenance_probe=_fake_probe_ok, qa_probe=_fake_qa_probe_ok))

    r = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-20261229-LITHACO",
        "customer_name": "Công ty CP Cơ Điện Liên Thành Việt (Lithaco)",
        "domain": "lithaco.vn",
        "package_code": "RDS-1",
        "price_vnd": 15_000_000,
        "is_simulation": True,
        "provision_workspace": True,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["workspace_mode"] == "crm_builtin"
    pid = body["project"]["id"]
    assert body["project"]["brief_doc_url"] == f"/projects/{pid}/docs/brief"

    # Built-in printable Executive Brief doc renders cleanly
    brief_html = client.get(f"/projects/{pid}/docs/brief")
    assert brief_html.status_code == 200
    assert "Kế hoạch Khởi động Dự án Website" in brief_html.text
    assert "Lithaco" in brief_html.text

    # UX/UI & Handover built-in docs also render cleanly without gdrive/gdocs CLI
    assert client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"}).status_code == 200
    ux = client.post(f"/workflows/wf07/ux-ui/{pid}", json={"publish_doc": True})
    assert ux.status_code == 200 and ux.json()["ux_ui_doc_url"] == f"/projects/{pid}/docs/ux-ui"
    assert "Bản chốt Giao diện" in client.get(f"/projects/{pid}/docs/ux-ui").text

    assert client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.lithaco.vn"}).status_code == 200
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09", "defects": []})
    apr_id = qa.json()["qa_report"]["prod_deploy_approval_id"]
    assert client.post(f"/approvals/{apr_id}/decide", json={"actor": "founder", "decision": "approved"}).status_code == 200

    ho = client.post(f"/projects/{pid}/handover", json={"production_url": "https://lithaco.vn", "publish_doc": True})
    assert ho.status_code == 200 and ho.json()["handover_doc_url"] == f"/projects/{pid}/docs/handover"
    ho_html = client.get(f"/projects/{pid}/docs/handover")
    assert ho_html.status_code == 200 and "Hồ sơ Bàn giao Website" in ho_html.text


def test_live_qa_blocks_dead_staging_url_and_enforces_simulation_only_skip():
    """Dead staging URL like staging.lithaco.vn MUST fail QA; real projects cannot skip live probe."""
    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=_fake_qa_probe_dead))

    # 1. Real commercial project: dead URL fails QA AND skip_live_probe=True is strictly 403!
    r_real = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-REAL-LITHACO",
        "customer_name": "Công ty CP Cơ Điện Liên Thành Việt",
        "domain": "lithaco.vn",
        "implementation_type": "wordpress",
        "is_simulation": False,
    })
    pid_real = r_real.json()["project"]["id"]
    assert client.post(f"/projects/{pid_real}/brief-approve", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf07/ux-ui/{pid_real}", json={}).status_code == 200
    assert client.post(f"/projects/{pid_real}/design-freeze", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf08/staging-build/{pid_real}", json={"staging_url": "https://staging.lithaco.vn"}).status_code == 200

    # Real project cannot skip live probe -> 403 Forbidden
    skip_err = client.post(f"/workflows/wf09/qa/{pid_real}", json={"actor": "A09", "skip_live_probe": True})
    assert skip_err.status_code == 403

    # Real live QA on dead staging URL -> FAIL, stage bounces to dev, NO Gate 3 approval created!
    qa_dead = client.post(f"/workflows/wf09/qa/{pid_real}", json={"actor": "A09", "defects": []})
    assert qa_dead.status_code == 200
    body_dead = qa_dead.json()
    assert body_dead["passed"] is False
    assert body_dead["qa_report"]["release_recommendation"] == "fail"
    assert body_dead["qa_report"]["prod_deploy_approval_id"] is None
    assert body_dead["project"]["stage"] == "dev"
    assert any(d["id"] == "QA-HTTP-FAIL" and d["severity"] == "critical" for d in body_dead["qa_report"]["defects"])

    # Step 4 live probe endpoint also flags the broken URL cleanly
    pr = client.post("/workflows/wf08/probe-staging", json={"staging_url": "https://staging.lithaco.vn", "implementation_type": "wordpress"})
    assert pr.status_code == 200 and pr.json()["passed"] is False

    # 2. Simulation project: dead URL fails by default, BUT explicit skip_live_probe=True succeeds with clear simulation audit trail
    r_sim = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-SIM-LITHACO",
        "customer_name": "Công ty Lithaco",
        "domain": "lithaco.vn",
        "implementation_type": "wordpress",
        "is_simulation": True,
    })
    pid_sim = r_sim.json()["project"]["id"]
    assert client.post(f"/projects/{pid_sim}/brief-approve", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf07/ux-ui/{pid_sim}", json={}).status_code == 200
    assert client.post(f"/projects/{pid_sim}/design-freeze", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf08/staging-build/{pid_sim}", json={"staging_url": "https://staging.lithaco.vn"}).status_code == 200

    # Default still probes & blocks dead URL even on simulation
    qa_sim_default = client.post(f"/workflows/wf09/qa/{pid_sim}", json={"actor": "A09"})
    assert qa_sim_default.status_code == 200 and qa_sim_default.json()["passed"] is False

    # Explicit opt-in skip_live_probe=True on simulation succeeds and tags probe_mode="skipped_simulation"
    qa_sim_skip = client.post(f"/workflows/wf09/qa/{pid_sim}", json={"actor": "A09", "skip_live_probe": True})
    assert qa_sim_skip.status_code == 200
    assert qa_sim_skip.json()["passed"] is True
    assert qa_sim_skip.json()["qa_report"]["probe_mode"] == "skipped_simulation"
    assert qa_sim_skip.json()["qa_report"]["prod_deploy_approval_id"] is not None


def test_custom_web_flow_uses_approved_stage1_demo_as_live_crm_staging():
    """Flow B (custom_web): select approved Stage 1 Demo directly at Step 4 -> live CRM staging preview -> passes real QA."""
    from app.delivery_service import default_qa_probe

    def hybrid_probe(url: str, **kwargs):
        if url.startswith("/projects/") or url.startswith("/stage1/"):
            return default_qa_probe(url, **kwargs)
        return _fake_qa_probe_ok(url, **kwargs)

    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=hybrid_probe))

    # Create a Stage 1 Demo Pack for lithaco.vn and approve it
    store.put_demo_pack("DEMO-LITHACO-V2", {
        "id": "DEMO-LITHACO-V2",
        "version": 2,
        "domain": "lithaco.vn",
        "niche": "dien_mat_troi",
        "status": "approved_to_send",
        "design_mode": "ai_custom",
        "html_content": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Lithaco — Điện mặt trời doanh nghiệp</title></head>"
            "<body><h1>Giải pháp Điện mặt trời Công nghiệp Lithaco</h1>"
            "<p>Chuyên tư vấn, thiết kế và lắp đặt hệ thống điện mặt trời áp mái cho nhà máy và khu công nghiệp toàn quốc.</p>"
            "<a href='tel:1900252527'>Gọi ngay 1900 2525 27</a><form><input name='email'/><button>Nhận báo giá</button></form>"
            "</body></html>"
        ),
        "created_at": "2026-12-29T08:00:00Z",
    })

    # Onboard as custom_web (even as a REAL project, no skip_live_probe needed!)
    ob = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-CUSTOM-LITHACO-01",
        "customer_name": "Công ty CP Cơ Điện Liên Thành Việt (Lithaco)",
        "domain": "lithaco.vn",
        "package_code": "RDS-1",
        "implementation_type": "custom_web",
        "is_simulation": False,
    })
    assert ob.status_code == 200
    proj = ob.json()["project"]
    pid = proj["id"]
    assert proj["implementation_type"] == "custom_web"
    assert proj["source_demo_pack_id"] == "DEMO-LITHACO-V2"

    # Brief doc adapts to custom_web (no cPanel requirement!)
    brief_html = client.get(f"/projects/{pid}/docs/brief").text
    assert "Website tự phát triển" in brief_html
    assert "không cần mua hosting PHP/cPanel" in brief_html

    assert client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf07/ux-ui/{pid}", json={}).status_code == 200
    assert client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"}).status_code == 200

    # Step 4: attach approved Stage 1 Demo Pack directly as live CRM staging
    stg = client.post(f"/workflows/wf08/staging-build/{pid}", json={
        "implementation_type": "custom_web",
        "source_demo_pack_id": "DEMO-LITHACO-V2",
        "build_version": "v1.0-custom",
    })
    assert stg.status_code == 200
    assert stg.json()["staging_url"] == f"/projects/{pid}/staging-preview"

    # Live CRM staging preview renders guarded HTML with noindex
    prev = client.get(f"/projects/{pid}/staging-preview")
    assert prev.status_code == 200
    assert "noindex" in prev.headers.get("x-robots-tag", "")
    assert 'id="tkv-header-guard"' in prev.text
    assert "Lithaco" in prev.text

    # Step 5: REAL live QA (skip_live_probe=False) inspects internal CRM HTML -> PASS!
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"})
    assert qa.status_code == 200
    qbody = qa.json()
    assert qbody["passed"] is True
    assert qbody["qa_report"]["probe_mode"] == "crm_internal_html"
    assert "live_http_200" in qbody["qa_report"]["checks_passed"]
    apr_id = qbody["qa_report"]["prod_deploy_approval_id"]
    assert apr_id is not None

    # Approve Gate 3 -> Handover -> Handover doc reflects custom_web without WordPress clutter
    assert client.post(f"/approvals/{apr_id}/decide", json={"actor": "founder", "decision": "approved"}).status_code == 200
    ho = client.post(f"/projects/{pid}/handover", json={"production_url": "https://lithaco.vn"})
    assert ho.status_code == 200
    ho_html = client.get(f"/projects/{pid}/docs/handover").text
    assert "Website tự phát triển" in ho_html
    assert "Không dùng plugin bên thứ ba" in ho_html


def test_wordpress_fatal_error_html_blocked_by_live_qa():
    """WordPress staging returning HTTP 200 with PHP/DB fatal error text MUST be blocked by QA."""
    def wp_fatal_probe(url: str, **_kwargs):
        return {
            "url": url,
            "probe_mode": "live_http",
            "http_status": 200,
            "latency_ms": 150,
            "ssl_valid": True,
            "ssl_days_remaining": 90,
            "html": "<html><head><title>Database Error</title><meta name='viewport' content='width=device-width'></head><body><h1>Error establishing a database connection</h1><form></form></body></html>",
            "error": None,
        }

    client = TestClient(create_app(store=StateStore(), maintenance_probe=_fake_probe_ok, qa_probe=wp_fatal_probe))
    pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-WP-FATAL",
        "customer_name": "Công ty WP Test",
        "domain": "wptest.vn",
        "implementation_type": "wordpress",
    }).json()["project"]["id"]
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})
    client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.wptest.vn"})
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa["passed"] is False
    assert any(d["id"] == "QA-WP-RUNTIME-ERROR" for d in qa["qa_report"]["defects"])


def test_v16_cashflow_ledger_duplicate_guard_placeholder_editor_and_live_handover():
    """Verify v0.16.0 Package 1: duplicate domain guard, cashflow KPI, placeholder blocker+editor, HTML export & live handover."""
    from app.delivery_service import default_qa_probe

    prod_state = {"alive": False}

    def hybrid_probe(url: str, **kwargs):
        if url.startswith("/projects/") or url.startswith("/stage1/"):
            return default_qa_probe(url, **kwargs)
        if not prod_state["alive"]:
            return _fake_qa_probe_dead(url, **kwargs)
        return _fake_qa_probe_ok(url, **kwargs)

    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=hybrid_probe))

    # Demo pack containing a `[Cần khách cung cấp]` placeholder + noindex meta
    store.put_demo_pack("DEMO-PH-01", {
        "id": "DEMO-PH-01",
        "version": 1,
        "domain": "minhphat.vn",
        "status": "approved_to_send",
        "design_mode": "ai_custom",
        "html_content": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='robots' content='noindex, nofollow'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Cơ khí Minh Phát</title></head>"
            "<body><h1>Gia công Cơ khí Minh Phát</h1>"
            "<p>Nhà xưởng gia công cơ khí chính xác theo bản vẽ kỹ thuật, hotline: [Cần khách cung cấp] — phục vụ toàn quốc.</p>"
            "<form><input name='phone'/><button>Báo giá</button></form></body></html>"
        ),
        "created_at": "2026-12-30T01:00:00Z",
    })

    # 1. Onboard real custom_web project -> auto-seeds 2 payment tranches (50%/50%)
    ob = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-MP-01",
        "customer_name": "Công ty TNHH Cơ khí Minh Phát",
        "domain": "minhphat.vn",
        "package_code": "RDS-1",
        "price_vnd": 15_000_000,
        "implementation_type": "custom_web",
        "is_simulation": False,
    })
    assert ob.status_code == 200
    proj = ob.json()["project"]
    pid = proj["id"]
    assert len(proj["payments"]) == 2
    assert sum(p["amount_vnd"] for p in proj["payments"]) == 15_000_000

    # Duplicate active domain blocked with 409 unless allow_duplicate_domain=True
    dup_block = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-MP-02",
        "customer_name": "Công ty TNHH Cơ khí Minh Phát",
        "domain": "minhphat.vn",
        "is_simulation": False,
    })
    assert dup_block.status_code == 409

    # 2. Cashflow ledger: mark PAY-01 paid -> real revenue_vnd updates to 7.5M, outstanding = 7.5M
    p_upd = client.patch(f"/projects/{pid}/payments/PAY-01", json={"status": "paid", "method": "Chuyển khoản"})
    assert p_upd.status_code == 200
    p_add = client.post(f"/projects/{pid}/payments", json={"label": "Phí bảo trì tháng 01", "amount_vnd": 1_000_000, "status": "pending"})
    assert p_add.status_code == 200
    d1 = client.get("/dashboard/full").json()
    assert d1["business"]["revenue_vnd"] == 7_500_000
    assert d1["business"]["outstanding_payments_vnd"] == 8_500_000

    # 3. Advance to Step 4 & Step 5 -> placeholder MUST BLOCK real commercial custom_web project!
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})
    client.post(f"/workflows/wf08/staging-build/{pid}", json={"implementation_type": "custom_web", "source_demo_pack_id": "DEMO-PH-01"})

    qa_blocked = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa_blocked["passed"] is False
    assert any(d["id"] == "QA-PLACEHOLDER-PENDING" and d["severity"] == "high" for d in qa_blocked["qa_report"]["defects"])

    # 4. Quick Placeholder Editor replaces placeholder -> re-running live QA PASSES!
    ph_list = client.get(f"/projects/{pid}/staging-placeholders").json()
    assert ph_list["count"] == 1
    ph_save = client.post(f"/projects/{pid}/staging-content", json={"replacements": ["0909 888 777"]}).json()
    assert ph_save["replaced_count"] == 1 and ph_save["remaining_placeholders"] == 0

    qa_ok = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa_ok["passed"] is True
    apr_id = qa_ok["qa_report"]["prod_deploy_approval_id"]
    assert apr_id is not None

    # Clean HTML export strips noindex meta
    exp = client.get(f"/projects/{pid}/export-html")
    assert exp.status_code == 200
    assert "0909 888 777" in exp.text
    assert "noindex" not in exp.text.lower()

    # 5. Approve Gate 3 -> Step 7 Handover blocks dead production URL (409) & forbids real skip (403)
    client.post(f"/approvals/{apr_id}/decide", json={"actor": "founder", "decision": "approved"})
    assert client.post(f"/projects/{pid}/handover", json={"production_url": "https://minhphat.vn", "skip_live_probe": True}).status_code == 403
    assert client.post(f"/projects/{pid}/handover", json={"production_url": "https://minhphat.vn"}).status_code == 409

    # Once live production URL responds 200 -> handover succeeds!
    prod_state["alive"] = True
    ho = client.post(f"/projects/{pid}/handover", json={"production_url": "https://minhphat.vn"})
    assert ho.status_code == 200 and ho.json()["stage"] == "maintenance"


