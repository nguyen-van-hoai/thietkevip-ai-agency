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
    assert "Founder Control Center" in res.text
    assert "/dashboard/full" in res.text
    assert "/approvals/" in res.text
    assert "/stage4/change-requests" in res.text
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
