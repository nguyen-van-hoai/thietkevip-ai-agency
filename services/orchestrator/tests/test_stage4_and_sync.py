"""Tests for Stage 4 Change Request Loop (WF12) and expanded 4-stage Google Sheets sync."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.change_request_service import ChangeRequestRecord, CRCategory, CRStatus
from app.delivery_service import ProjectRecord, ProjectStage
from app.main import create_app
from app.maintenance_service import MaintenanceCheckRecord
from app.models import ApprovalRecord, ApprovalStatus
from app.sheets_sync import (
    build_change_requests_sheet_matrix,
    build_demo_packs_sheet_matrix,
    build_maintenance_sheet_matrix,
    merge_approval_inbox_rows,
)
from app.store import StateStore


def _seed_maintenance_project(store: StateStore) -> ProjectRecord:
    proj = ProjectRecord(
        id="PRJ-SIM-test01",
        customer_id="CUST-test01",
        customer_name="[SIMULATION] Cơ khí Mẫu",
        domain="cokhimau.vn",
        package_code="RDS-1",
        price_vnd=15_000_000,
        contract_id="SIM-01",
        is_simulation=True,
        stage=ProjectStage.MAINTENANCE,
    )
    store.put_project(proj)
    return proj


def _fake_cr_probe_ok(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": 200,
        "latency_ms": 180,
        "ssl_valid": True,
        "ssl_days_remaining": 120,
        "html": "<html><head><title>OK</title></head><body><h1>OK</h1></body></html>",
        "error": None,
    }


def _fake_cr_probe_dead(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": None,
        "latency_ms": 100,
        "ssl_valid": False,
        "ssl_days_remaining": None,
        "html": "",
        "error": "Không tìm thấy tên miền trên DNS",
    }


def test_stage4_cr_closed_loop_gate4_and_independent_qa():
    store = StateStore()
    proj = _seed_maintenance_project(store)
    client = TestClient(create_app(store=store, qa_probe=_fake_cr_probe_ok))

    # Unknown project -> 404
    assert client.post("/stage4/change-requests", json={
        "project_id": "PRJ-missing",
        "request_summary": "Thêm trang sản phẩm mới",
    }).status_code == 404

    # 1) Create paid feature upgrade CR (3h x 500k = 1.5M) -> opens Gate 4
    r1 = client.post("/stage4/change-requests", json={
        "project_id": proj.id,
        "request_summary": "Thêm form gửi bản vẽ CAD tại trang Sản phẩm",
        "category": "feature_upgrade",
        "est_hours": 3.0,
        "included_in_care_plan": False,
    })
    assert r1.status_code == 200
    body = r1.json()
    assert body["deduplicated"] is False
    cr = body["change_request"]
    assert cr["quote_vnd"] == 1_500_000
    assert cr["status"] == "awaiting_approval"
    assert cr["approval_id"].startswith("APR-")

    # Idempotency: same request same day returns cached CR
    r1_dup = client.post("/stage4/change-requests", json={
        "project_id": proj.id,
        "request_summary": "Thêm form gửi bản vẽ CAD tại trang Sản phẩm",
        "category": "feature_upgrade",
        "est_hours": 3.0,
    })
    assert r1_dup.status_code == 200 and r1_dup.json()["deduplicated"] is True

    # 2) Cannot start work before Founder approves Gate 4 -> 403
    assert client.post(f"/stage4/change-requests/{cr['id']}/start", json={"actor": "A07"}).status_code == 403

    # 3) Founder approves Gate 4 -> auto-propagates CR status to 'approved'
    dec = client.post(f"/approvals/{cr['approval_id']}/decide", json={
        "actor": "founder",
        "decision": "approved",
        "note": "Khách đã chốt báo giá CR",
    })
    assert dec.status_code == 200
    assert store.get_change_request(cr["id"]).status == CRStatus.APPROVED

    # 4) Start implementation -> in_progress
    st = client.post(f"/stage4/change-requests/{cr['id']}/start", json={
        "actor": "A07",
        "staging_note": "Triển khai form CAD trên staging",
    })
    assert st.status_code == 200 and st.json()["status"] == "in_progress"

    # 5) Developer A07 cannot self-QA -> 403
    assert client.post(f"/stage4/change-requests/{cr['id']}/complete", json={
        "qa_actor": "A07",
        "qa_passed": True,
    }).status_code == 403

    # 6) Independent A09 QA pass -> done & project cleanly returned to Stage 3 maintenance
    done = client.post(f"/stage4/change-requests/{cr['id']}/complete", json={
        "qa_actor": "A09",
        "qa_passed": True,
        "handover_note": "QA Pass, bàn giao và quay về bảo trì",
    })
    assert done.status_code == 200
    assert done.json()["returned_to_stage3"] is True
    assert done.json()["project_stage"] == "maintenance"
    assert done.json()["change_request"]["status"] == "done"

    # Dashboard reflects completed CR, zero open CRs & CR invoice synced to parent project payments
    summary = client.get("/dashboard/summary").json()
    assert summary["change_requests_total"] == 1
    assert summary["change_requests_open"] == 0
    updated_proj = store.get_project(proj.id)
    assert any(p.id == f"PAY-{cr['id']}" and p.amount_vnd == 1_500_000 for p in updated_proj.payments)


def test_stage4_complete_blocks_dead_live_site_and_forbids_real_skip():
    """Stage 4 completion MUST live-probe website; real projects forbid skip_live_probe=True."""
    store = StateStore()
    real_proj = ProjectRecord(
        id="PRJ-real01",
        customer_id="CUST-real01",
        customer_name="Công ty Thật",
        domain="congtythat.vn",
        package_code="RDS-1",
        price_vnd=15_000_000,
        contract_id="HD-REAL-01",
        is_simulation=False,
        stage=ProjectStage.MAINTENANCE,
    )
    store.put_project(real_proj)
    client = TestClient(create_app(store=store, qa_probe=_fake_cr_probe_dead))

    cr = client.post("/stage4/change-requests", json={
        "project_id": real_proj.id,
        "request_summary": "Cập nhật bảng giá sản phẩm 2027",
        "category": "content_edit",
        "est_hours": 1.0,
        "included_in_care_plan": True,
    }).json()["change_request"]
    client.post(f"/approvals/{cr['approval_id']}/decide", json={"actor": "founder", "decision": "approved"})
    client.post(f"/stage4/change-requests/{cr['id']}/start", json={"actor": "A07"})

    # Real project cannot skip live probe -> 403
    assert client.post(f"/stage4/change-requests/{cr['id']}/complete", json={
        "qa_actor": "A09", "qa_passed": True, "skip_live_probe": True,
    }).status_code == 403

    # Dead live website after CR edit -> 409 Conflict, CR stays in_progress!
    assert client.post(f"/stage4/change-requests/{cr['id']}/complete", json={
        "qa_actor": "A09", "qa_passed": True,
    }).status_code == 409
    assert store.get_change_request(cr["id"]).status == CRStatus.IN_PROGRESS


def test_stage4_minor_bug_included_in_care_plan_is_zero_vnd():
    store = StateStore()
    proj = _seed_maintenance_project(store)
    client = TestClient(create_app(store=store))
    r = client.post("/stage4/change-requests", json={
        "project_id": proj.id,
        "request_summary": "Sửa lỗi nút Zalo bị lệch trên iPhone SE",
        "category": "bug_fix",
        "est_hours": 1.0,
        "included_in_care_plan": True,
    })
    assert r.status_code == 200
    cr = r.json()["change_request"]
    assert cr["included_in_care_plan"] is True
    assert cr["quote_vnd"] == 0


def test_4stage_sheets_matrix_builders_and_approval_inbox_merge():
    demo_matrix = build_demo_packs_sheet_matrix([{
        "id": "DEMO-123",
        "domain": "abc.vn",
        "niche": "manufacturing",
        "profile": {"site_name": "Cơ khí ABC"},
        "demo_url": "https://demo.web.app/",
        "report_doc_url": "https://docs.google.com/document/d/abc/edit",
        "expires_at": "2027-01-22T00:00:00Z",
        "status": "awaiting_founder_approval",
        "approval_id": "APR-123",
        "email_draft_id": "r123",
        "comparison": {
            "old": {"scores": {"performance": 70}, "lcp_s": 2.1, "cls": 0.4, "findings_total": 5},
            "new": {"scores": {"performance": 100}, "lcp_s": 0.8, "cls": 0},
            "resolved_finding_ids": ["A", "B", "C", "D"],
        },
        "created_at": "2026-12-23T00:00:00Z",
    }])
    assert len(demo_matrix) == 2
    assert demo_matrix[1][4] == "70 → 100 (+30)"
    assert demo_matrix[1][6] == "4/5 nhóm lỗi"

    maint_matrix = build_maintenance_sheet_matrix([
        MaintenanceCheckRecord(
            id="MNT-1", project_id="PRJ-1", url="https://abc.vn/", period="2026-12-23",
            http_status=200, latency_ms=120, ssl_valid=True, ssl_expires_at="2027-02-01T00:00:00Z",
            ssl_days_remaining=40, form_ok=True, status="ok",
        )
    ])
    assert len(maint_matrix) == 2 and maint_matrix[1][1] == "abc.vn" and maint_matrix[1][7] == "OK"

    cr_matrix = build_change_requests_sheet_matrix([
        ChangeRequestRecord(
            id="CR-abc", project_id="PRJ-SIM-1", domain="abc.vn", customer_name="ABC", is_simulation=True,
            request_summary="Thêm form CAD", category=CRCategory.FEATURE_UPGRADE, est_hours=3.0,
            quote_vnd=1_500_000, proposed_solution="plan", status=CRStatus.DONE, approval_id="APR-cr1",
            completed_at="2026-12-23T05:00:00Z",
        )
    ])
    assert len(cr_matrix) == 2 and cr_matrix[1][3].startswith("[SIM]") and cr_matrix[1][6] == "1500000 (SIM)"

    # Approval merge preserves BLK-* / DEC-* while updating APR-* and appending new APR-*
    existing = [
        ["approval_id", "action_type", "target_ref", "impact", "requested_by", "created_at", "status"],
        ["BLK-GCP-02", "budget_alert_setup", "https://console", "Set alert", "A00", "2026-12-22", "in_progress_console"],
        ["APR-old", "final_quote", "doc", "old", "A04", "2026-12-22", "pending"],
    ]
    merged = merge_approval_inbox_rows(existing, [
        ApprovalRecord(approval_id="APR-old", task_id="T1", action_type="final_quote", target_ref="doc", impact="old", requested_by="A04", status=ApprovalStatus.APPROVED),
        ApprovalRecord(approval_id="APR-new", task_id="T2", action_type="change_request_quote", target_ref="cr", impact="new", requested_by="A10", status=ApprovalStatus.PENDING),
    ])
    by_id = {r[0]: r for r in merged[1:]}
    assert by_id["BLK-GCP-02"][6] == "in_progress_console"
    assert by_id["APR-old"][6] == "approved"
    assert by_id["APR-new"][6] == "pending"
