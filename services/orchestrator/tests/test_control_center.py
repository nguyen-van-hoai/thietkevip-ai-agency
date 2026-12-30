"""Tests for Founder Control Center web UI (/) and unified /dashboard/full API."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.store import StateStore


def test_cc_01_root_serves_control_center_html():
    client = TestClient(create_app(store=StateStore()))
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "THIETKEVIP" in res.text
    assert "/static/crm.js" in res.text
    js_res = client.get("/static/crm.js")
    assert js_res.status_code == 200
    assert "/dashboard/full" in js_res.text
    assert "/approvals/" in js_res.text
    assert "/stage4/change-requests" in js_res.text
    assert "4 Giai đoạn khép kín" in res.text


def test_cc_02_dashboard_full_reflects_live_data_and_approval_flow():
    client = TestClient(create_app(store=StateStore()))
    # Empty state: strictly zeros, zero fabricated business data
    d0 = client.get("/dashboard/full").json()
    assert d0["data_type"] == "live_operational"
    assert d0["business"]["leads_total"] == 0
    assert d0["business"]["revenue_vnd"] == 0
    assert d0["ai_operations"]["pending_approvals_count"] == 0

    # Create a sensitive task -> shows up in pending_approvals
    t = client.post("/tasks", json={
        "to_agent": "A10",
        "task_type": "send_sales_proposal",
        "input_reference": "https://docs.google.com/document/d/example/edit",
        "expected_output": "sent",
        "idempotency_key": "cc-apr-1",
        "requires_approval_action": "final_quote",
        "approval_impact": "Approve test quote",
    }).json()["task"]
    aid = t["approval_id"]

    d1 = client.get("/dashboard/full").json()
    assert d1["ai_operations"]["pending_approvals_count"] == 1
    assert d1["ai_operations"]["pending_approvals"][0]["approval_id"] == aid

    # Simulate clicking Approve button on Founder Control Center
    dec = client.post(f"/approvals/{aid}/decide", json={"actor": "founder", "decision": "approved", "note": "OK from UI"})
    assert dec.status_code == 200

    d2 = client.get("/dashboard/full").json()
    assert d2["ai_operations"]["pending_approvals_count"] == 0
    assert len(d2["ai_operations"]["decided_approvals"]) == 1
    assert d2["ai_operations"]["decided_approvals"][0]["status"] == "approved"
    assert d2["ai_operations"]["tasks_by_status"]["assigned"] == 1


def test_cc_03_all_7_bugs_and_5_nontech_ux_regressions():
    """Verify all 7 CRM/Demo bugs and 5 non-tech UX upgrades discovered in Founder E2E walkthrough."""
    from app.crm_models import LeadNiche, LeadStatus
    from app.demo_service import sanitize_and_guard_demo_html
    from app.maintenance_service import MaintenanceCheckRecord

    def fake_probe(url: str):
        return {
            "url": url,
            "http_status": 200,
            "latency_ms": 180,
            "form_ok": True,
            "ssl_valid": True,
            "ssl_expires_at": "2027-06-01T00:00:00Z",
            "ssl_days_remaining": 150,
            "error": None,
        }

    def fake_qa_probe(url: str, **_kwargs):
        return {
            "url": url,
            "probe_mode": "live_http",
            "http_status": 200,
            "latency_ms": 170,
            "ssl_valid": True,
            "ssl_days_remaining": 150,
            "html": (
                "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width, initial-scale=1'>"
                "<title>Kiểm thử UX</title></head>"
                "<body><h1>Kiểm thử Website B2B</h1>"
                "<p>Nội dung doanh nghiệp đầy đủ cho kiểm duyệt sống tự động trên bản chạy thử.</p>"
                "<form><input name='email'/></form></body></html>"
            ),
            "error": None,
        }

    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=fake_probe, qa_probe=fake_qa_probe))

    # --- UX 1, 2, 3, 4, Bug 7 & v0.19.0 Overhaul: Control Center HTML assertions ---
    assert client.get("/health").json()["version"] == "0.19.0"
    html = client.get("/").text
    assert 'id="ob-impl-type"' in html
    assert 'id="stg-impl-type"' in html
    assert 'id="stg-demo-select"' in html
    assert 'id="qa-modal"' in html
    assert 'id="qa-skip-probe"' in html
    assert 'id="staging-modal"' in html
    assert 'id="handover-modal"' in html
    assert 'id="decision-modal"' in html
    assert 'id="placeholder-modal"' in html
    assert 'id="cr-complete-modal"' in html
    assert 'id="project-drawer"' in html
    assert 'id="mobile-stage-tabs"' in html
    assert 'id="approval-compact-bar"' in html
    assert 'id="menu-tools"' in html
    assert 'id="kpi-revenue"' in html
    assert 'id="cr-quote-preview"' in html
    assert 'id="busy-banner"' in html
    assert 'id="ob-sim-banner"' in html
    assert 'aria-pressed="true"' in html
    assert "Chạy QA A09" not in html
    assert "Phát hành Production" not in html
    assert "window.open(" not in html
    assert "prompt(" not in html
    assert "confirm(" not in html

    # --- Bug 3: Auto-detect [MÔ PHỎNG] on WF05 onboarding even when is_simulation=False ---
    ob = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-SIM-AUTO-01",
        "customer_name": "[MÔ PHỎNG] Công ty Kiểm thử UX",
        "domain": "https://www.KiemThuUX.vn/",
        "package_code": "RDS-1",
        "price_vnd": 15_000_000,
        "is_simulation": False,
    })
    assert ob.status_code == 200
    proj = ob.json()["project"]
    pid = proj["id"]
    assert pid.startswith("PRJ-SIM-")
    assert proj["is_simulation"] is True
    assert proj["domain"] == "kiemthuux.vn"

    # --- Bug 4 + UX 1: Gate 3 approval propagates production_approved + M6 = done (6/7), Vietnamese impact ---
    assert client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf07/ux-ui/{pid}", json={}).status_code == 200
    assert client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.kiemthuux.vn"}).status_code == 200
    qa_res = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09", "defects": []})
    assert qa_res.status_code == 200
    g3_apr_id = qa_res.json()["qa_report"]["prod_deploy_approval_id"]

    # Before Gate 3 approval: 5/7 milestones, production_approved=False, impact in Vietnamese
    d_pre = client.get("/dashboard/full").json()
    p_pre = next(p for p in d_pre["production"]["projects"] if p["id"] == pid)
    assert p_pre["milestones_done"] == 5
    assert p_pre["production_approved"] is False
    g3_card = next(a for a in d_pre["ai_operations"]["pending_approvals"] if a["approval_id"] == g3_apr_id)
    assert "Phê duyệt phát hành website chính thức" in g3_card["impact"]
    assert "Authorize production deployment" not in g3_card["impact"]

    # Approve Gate 3 -> immediately advances to 6/7 milestones & production_approved=True!
    assert client.post(f"/approvals/{g3_apr_id}/decide", json={"actor": "founder", "decision": "approved"}).status_code == 200
    d_post = client.get("/dashboard/full").json()
    p_post = next(p for p in d_post["production"]["projects"] if p["id"] == pid)
    assert p_post["milestones_done"] == 6
    assert p_post["production_approved"] is True

    # Handover -> 7/7 and automatically appears in Stage 3 maintenance list even before first probe!
    assert client.post(f"/projects/{pid}/handover", json={"production_url": "https://kiemthuux.vn"}).status_code == 200
    d_ho = client.get("/dashboard/full").json()
    m_auto = [m for m in d_ho["production"]["maintenance_checks"] if m["domain"] == "kiemthuux.vn"]
    assert len(m_auto) == 1 and m_auto[0]["linked_project_id"] == pid

    # --- Bug 1 & Bug 2: Trailing-slash deduplication & project linking even with mismatched project_id ---
    store.put_maintenance_check(MaintenanceCheckRecord(
        id="MNT-OLD-SLASH", project_id="PRJ-000-INTERNAL", url="https://kiemthuux.vn/",
        period="2026-12-20", http_status=200, latency_ms=250, ssl_valid=True, ssl_days_remaining=54,
        form_ok=True, status="ok", checked_at="2026-12-20T09:00:00Z",
    ))
    chk = client.post("/workflows/wf10/maintenance-check", json={"project_id": "INTERNAL-TKV", "url": "https://kiemthuux.vn/"})
    assert chk.status_code == 200
    assert chk.json()["url"] == "https://kiemthuux.vn"  # normalized without trailing slash
    d_mnt = client.get("/dashboard/full").json()
    m_list = [m for m in d_mnt["production"]["maintenance_checks"] if m["domain"] == "kiemthuux.vn"]
    assert len(m_list) == 1  # deduplicated!
    assert m_list[0]["linked_project_id"] == pid  # linked so "+ Yêu cầu GĐ4" shows!
    assert m_list[0]["project_id"] == pid

    # --- UX 1 on Gate 4 CR: Plain Vietnamese category in approval_impact ---
    cr = client.post("/stage4/change-requests", json={
        "project_id": pid,
        "request_summary": "Thêm mục Hỏi đáp nhanh trên trang chủ",
        "category": "feature_upgrade",
        "est_hours": 2.0,
    }).json()["change_request"]
    g4_apr = store.get_approval(cr["approval_id"])
    assert g4_apr is not None
    assert "Nâng cấp tính năng" in g4_apr.impact
    assert "feature_upgrade" not in g4_apr.impact

    # --- Bug 5: Disqualified low-score lead gets promoted on Demo creation & Demo approval ---
    lead_res = client.post("/leads", json={
        "legal_name": "Công ty Điểm Thấp Demo",
        "website": "https://lowscore-demo.vn",
        "niche": LeadNiche.DICH_VU_B2B.value,
        "province": "TP.HCM",
        "source_url": "https://lowscore-demo.vn",
    }).json()["lead"]
    lead = store.get_lead(lead_res["id"])
    assert lead is not None
    lead.status = LeadStatus.DISQUALIFIED
    lead.score = 18
    store.put_lead(lead)

    demo_res = client.post("/stage1/demo-packs/build-from-lead", json={
        "lead_id": lead.id,
        "design_mode": "template",
    })
    assert demo_res.status_code == 200
    pack_id = demo_res.json()["pack"]["id"]
    assert store.get_lead(lead.id).status == LeadStatus.QUALIFIED  # no longer stuck in Loại!

    # Approve demo -> promoted to PROPOSAL
    apv = client.post(f"/stage1/demo-packs/{pack_id}/approve", json={"actor": "founder", "note": "OK"})
    assert apv.status_code == 200
    assert store.get_lead(lead.id).status == LeadStatus.PROPOSAL

    # --- Bug 6: Demo HTML preview injects header anti-overlap guardrail ---
    prev_html = client.get(f"/stage1/demo-packs/{pack_id}/preview").text
    assert 'id="tkv-header-guard"' in prev_html
    guarded = sanitize_and_guard_demo_html("<!doctype html><html><head></head><body><header></header></body></html>", "ABC", "abc.vn", "2027-01-01")
    assert 'id="tkv-header-guard"' in guarded

