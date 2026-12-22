"""Test suite covering all 10 mandatory testing scenarios (Master Plan §26)."""
from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.adk_agents import build_adk_root_agent
from app.audit_bridge import AuditExecutionError, validate_public_url
from app.main import create_app
from app.store import StateStore


def make_client(tmp_path: Path | None = None, audit_runner=None) -> TestClient:
    store = StateStore(tmp_path / "state.json" if tmp_path else None)
    return TestClient(create_app(store=store, audit_runner=audit_runner))


# 1. Normal input
def test_01_normal_task_lifecycle_and_dashboard(tmp_path: Path):
    client = make_client(tmp_path)
    assert client.get("/health").json()["status"] == "ok"

    res = client.post("/tasks", json={
        "project_id": "PRJ-001",
        "to_agent": "A03",
        "task_type": "website_audit",
        "input_reference": "https://example.com",
        "expected_output": "audit_report/v1",
        "idempotency_key": "norm-1",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["deduplicated"] is False
    tid = body["task"]["task_id"]
    assert body["task"]["status"] == "assigned"

    assert client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "running"}).status_code == 200
    assert client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "completed", "output_reference": "rep-1"}).status_code == 200

    dash = client.get("/dashboard/summary").json()
    assert dash["data_type"] == "live_operational"
    assert dash["tasks_by_status"]["completed"] == 1
    assert dash["workflow_success_rate_pct"] == 100.0

    # Persistence check across reload
    reloaded = make_client(tmp_path)
    assert reloaded.get(f"/tasks/{tid}").json()["status"] == "completed"


# 2. Missing required data
def test_02_missing_required_fields_returns_422():
    client = make_client()
    res = client.post("/tasks", json={"to_agent": "A03"})
    assert res.status_code == 422


# 3. Invalid input
def test_03_invalid_agent_and_invalid_state_transition():
    client = make_client()
    assert client.post("/tasks", json={
        "to_agent": "A99",
        "task_type": "audit",
        "input_reference": "x",
        "expected_output": "y",
        "idempotency_key": "inv-1",
    }).status_code == 422

    tid = client.post("/tasks", json={
        "to_agent": "A03",
        "task_type": "audit",
        "input_reference": "https://example.com",
        "expected_output": "y",
        "idempotency_key": "inv-2",
    }).json()["task"]["task_id"]
    # Cannot jump directly from assigned -> completed without running
    assert client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "completed"}).status_code == 409


# 4. Duplicate request (Idempotency)
def test_04_duplicate_request_is_idempotent():
    client = make_client()
    payload = {
        "to_agent": "A02",
        "task_type": "lead_generation",
        "input_reference": "niche:xay_dung",
        "expected_output": "leads",
        "idempotency_key": "dup-key-123",
    }
    r1 = client.post("/tasks", json=payload).json()
    r2 = client.post("/tasks", json=payload).json()
    assert r1["deduplicated"] is False
    assert r2["deduplicated"] is True
    assert r1["task"]["task_id"] == r2["task"]["task_id"]
    assert client.get("/tasks").json()["count"] == 1


# 5. External API failure
def test_05_external_audit_failure_marks_task_failed():
    def failing_runner(**kwargs):
        raise AuditExecutionError("Upstream HTTP 503")

    client = make_client(audit_runner=failing_runner)
    res = client.post("/workflows/wf03/audit", json={"url": "https://example.com", "date_tag": "2026-12-22"})
    assert res.status_code == 502
    tasks = client.get("/tasks").json()["tasks"]
    assert tasks[0]["status"] == "failed"


# 6. Timeout
def test_06_timeout_marks_task_failed_and_preserves_attempt():
    def slow_runner(**kwargs):
        raise TimeoutError("Audit timed out after 150s")

    client = make_client(audit_runner=slow_runner)
    res = client.post("/workflows/wf03/audit", json={"url": "https://example.com", "date_tag": "2026-12-22"})
    assert res.status_code == 502
    t = client.get("/tasks").json()["tasks"][0]
    assert t["status"] == "failed"
    assert t["attempt"] == 1


# 7. Permission denial (Approval Gate & Non-Founder self-approval blocked)
def test_07_sensitive_action_blocked_and_agent_cannot_self_approve():
    client = make_client()
    res = client.post("/tasks", json={
        "to_agent": "A07",
        "task_type": "wordpress_prod_deploy",
        "input_reference": "staging://site-1",
        "expected_output": "live_deploy",
        "idempotency_key": "deploy-prod-1",
        "requires_approval_action": "prod_deploy",
        "approval_impact": "Deploy staging build to customer production site",
    }).json()["task"]

    assert res["status"] == "blocked"
    tid = res["task_id"]
    aid = res["approval_id"]
    assert aid is not None

    # Agent tries to bypass gate by transitioning directly
    assert client.post(f"/tasks/{tid}/transition", json={"actor": "A07", "to_status": "assigned"}).status_code == 403

    # Agent tries to approve its own request -> 403 Forbidden
    assert client.post(f"/approvals/{aid}/decide", json={"actor": "A07", "decision": "approved"}).status_code == 403

    # Founder approves -> unlocks task
    dec = client.post(f"/approvals/{aid}/decide", json={"actor": "founder", "decision": "approved", "note": "QA passed"})
    assert dec.status_code == 200
    assert client.get(f"/tasks/{tid}").json()["status"] == "assigned"

    # Approval record is immutable after decision
    assert client.post(f"/approvals/{aid}/decide", json={"actor": "founder", "decision": "rejected"}).status_code == 409


# 8. Partial completion (needs_review before completed)
def test_08_wf03_partial_completion_holds_at_needs_review():
    def fake_ok(**kwargs):
        return {
            "audit_id": "aud123",
            "final_url": kwargs["url"],
            "opportunity_score": 10,
            "findings": [{"id": "CWV-LCP-POOR", "severity": "high"}],
        }

    client = make_client(audit_runner=fake_ok)
    res = client.post("/workflows/wf03/audit", json={"url": "https://example.com", "date_tag": "2026-12-22"})
    assert res.status_code == 200
    body = res.json()
    assert body["task"]["status"] == "needs_review"
    assert body["task"]["requires_review"] is True

    # Calling again same day returns deduplicated cached result
    res2 = client.post("/workflows/wf03/audit", json={"url": "https://example.com", "date_tag": "2026-12-22"})
    assert res2.json()["deduplicated"] is True


# 9. Retry and recovery (with max_attempts cap)
def test_09_retry_and_recovery_respects_max_attempts():
    client = make_client()
    tid = client.post("/tasks", json={
        "to_agent": "A03",
        "task_type": "audit",
        "input_reference": "https://example.com",
        "expected_output": "audit",
        "idempotency_key": "retry-1",
        "max_attempts": 2,
    }).json()["task"]["task_id"]

    # Attempt 1 fails -> retry allowed
    client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "running"})
    client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "failed", "note": "503"})
    assert client.post(f"/tasks/{tid}/transition", json={"actor": "A00", "to_status": "assigned"}).status_code == 200

    # Attempt 2 fails -> retry now capped (409)
    client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "running"})
    client.post(f"/tasks/{tid}/transition", json={"actor": "A03", "to_status": "failed", "note": "503 again"})
    assert client.post(f"/tasks/{tid}/transition", json={"actor": "A00", "to_status": "assigned"}).status_code == 409


# 10. Unexpected or malicious input (SSRF & control-character injection)
def test_10_malicious_inputs_blocked():
    client = make_client()
    for bad_url in [
        "http://127.0.0.1:8080/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost/secret",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ]:
        with pytest.raises(ValueError):
            validate_public_url(bad_url)
        assert client.post("/workflows/wf03/audit", json={"url": bad_url}).status_code == 400

    # Control char injection in task fields
    assert client.post("/tasks", json={
        "to_agent": "A03",
        "task_type": "audit\nrm -rf",
        "input_reference": "https://example.com",
        "expected_output": "ok",
        "idempotency_key": "mal-1",
    }).status_code == 422


# Bonus: Verify Google ADK agent hierarchy constructs cleanly on Python 3.13
def test_11_google_adk_agent_hierarchy_constructs():
    root = build_adk_root_agent()
    assert root.name == "a00_orchestrator"
    assert len(root.sub_agents) == 1
    assert root.sub_agents[0].name == "a03_website_audit"


def test_12_adk_reason_endpoint_requires_key_and_delegates(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    client = TestClient(create_app(store=StateStore()))
    assert client.get("/health").json()["adk_llm_enabled"] is False
    assert client.post("/adk/reason", json={"prompt": "Audit https://thietkevip.com"}).status_code == 503

    async def fake_adk_runner(**kwargs):
        return {
            "status": "completed",
            "model": "gemini-2.5-flash",
            "session_id": "adk-test-1",
            "agents_invoked": ["a00_orchestrator", "a03_website_audit"],
            "final_agent": "a03_website_audit",
            "tool_calls": [{"agent": "a03_website_audit", "name": "audit_website_tool", "args": {"url": "https://thietkevip.com"}}],
            "tool_responses": [{"agent": "a03_website_audit", "name": "audit_website_tool", "audit_id": "aud123"}],
            "response": "Đã audit https://thietkevip.com qua a03_website_audit.",
        }

    client_ok = TestClient(create_app(store=StateStore(), adk_runner=fake_adk_runner))
    res = client_ok.post("/adk/reason", json={"prompt": "Hãy audit https://thietkevip.com"})
    assert res.status_code == 200
    body = res.json()
    assert "a00_orchestrator" in body["agents_invoked"]
    assert "a03_website_audit" in body["agents_invoked"]
    assert body["tool_calls"][0]["name"] == "audit_website_tool"


def test_13_run_audit_auto_falls_back_in_shallow_container_path(monkeypatch):
    import app.audit_bridge as ab

    called = {}
    monkeypatch.setattr(ab, "__file__", "/app/app/audit_bridge.py")
    monkeypatch.setattr(ab, "run_python_audit", lambda url, strategy="mobile": called.setdefault("res", {"audit_id": "py1", "final_url": url, "strategy": strategy}))
    out = ab.run_audit_auto("https://thietkevip.com", strategy="mobile")
    assert out["audit_id"] == "py1"
