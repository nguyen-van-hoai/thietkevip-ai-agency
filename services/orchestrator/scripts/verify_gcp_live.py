"""Live Phase 2 verification against GCP project 'thietkevip' (Firestore Native + Cloud Logging)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.cloud import logging as cloud_logging

from app.engine import OrchestratorEngine, PermissionDeniedError
from app.models import (
    AgentId,
    ApprovalDecisionRequest,
    ApprovalStatus,
    Priority,
    TaskCreateRequest,
    TaskStatus,
    TaskTransitionRequest,
    utc_now_iso,
)
from app.store import FirestoreStore

PROJECT = "thietkevip"


def main() -> None:
    store = FirestoreStore(project=PROJECT)
    engine = OrchestratorEngine(store)

    # 1. Seed real agent registry docs (idempotent set)
    now = utc_now_iso()
    for agent_doc in [
        {
            "id": "A00",
            "agent_id": "A00",
            "name": "Orchestrator",
            "version": "0.1.0",
            "status": "enabled",
            "enabled": True,
            "model": "gemini-2.5-flash",
            "service_account": f"sa-tkv-orchestrator@{PROJECT}.iam.gserviceaccount.com",
            "updated_at": now,
            "created_by": "system",
        },
        {
            "id": "A03",
            "agent_id": "A03",
            "name": "Website Audit",
            "version": "0.2.0",
            "status": "enabled",
            "enabled": True,
            "model": "gemini-2.5-flash",
            "service_account": f"sa-tkv-audit@{PROJECT}.iam.gserviceaccount.com",
            "updated_at": now,
            "created_by": "system",
        },
    ]:
        store.client.collection("agents").document(agent_doc["id"]).set(agent_doc, merge=True)

    # 2. Import real 13-page self-audit summary into audit_reports/
    site_json = (
        Path(__file__).resolve().parents[3]
        / "10_REPORTS"
        / "evidence"
        / "audits"
        / "thietkevip.com_site_mobile_2026-12-22.json"
    )
    audit_loaded = False
    if site_json.exists():
        raw = json.loads(site_json.read_text(encoding="utf-8"))
        summary_doc = {
            "id": raw["audit_id"],
            "url": raw["origin"],
            "final_url": raw["origin"],
            "scope": raw["scope"],
            "strategy": raw["strategy"],
            "pages_audited": raw["pages_audited"],
            "pages_with_psi": raw["pages_with_psi"],
            "opportunity_score": raw["opportunity_score"],
            "report_doc_url": "https://docs.google.com/document/d/1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA/edit",
            "audited_at": raw["audited_at"],
            "created_by": "A03",
            "status": "needs_review",
        }
        store.put_audit(raw["audit_id"], summary_doc)
        assert store.get_audit(raw["audit_id"]) is not None
        audit_loaded = True

    # 3. Task R/W + Idempotency + Transition test against live Firestore
    t_key = f"p2-smoke-task-{now}"
    task, dedup1 = engine.create_task(
        TaskCreateRequest(
            project_id="PRJ-000-SMOKE",
            to_agent=AgentId.A03,
            task_type="firestore_rw_verify",
            priority=Priority.LOW,
            input_reference="https://thietkevip.com/",
            expected_output="ok",
            idempotency_key=t_key,
        )
    )
    assert dedup1 is False
    task_dup, dedup2 = engine.create_task(
        TaskCreateRequest(
            project_id="PRJ-000-SMOKE",
            to_agent=AgentId.A03,
            task_type="firestore_rw_verify",
            priority=Priority.LOW,
            input_reference="https://thietkevip.com/",
            expected_output="ok",
            idempotency_key=t_key,
        )
    )
    assert dedup2 is True and task_dup.task_id == task.task_id

    engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.RUNNING))
    done_task = engine.transition_task(
        task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.COMPLETED, output_reference="ok")
    )
    assert done_task.status == TaskStatus.COMPLETED

    # 4. Approval gate test against live Firestore
    a_key = f"p2-smoke-approval-{now}"
    blocked_task, _ = engine.create_task(
        TaskCreateRequest(
            to_agent=AgentId.A07,
            task_type="prod_deploy_smoke",
            input_reference="staging://smoke",
            expected_output="blocked",
            idempotency_key=a_key,
            requires_approval_action="prod_deploy",
        )
    )
    assert blocked_task.status == TaskStatus.BLOCKED and blocked_task.approval_id
    non_founder_blocked = False
    try:
        engine.decide_approval(
            blocked_task.approval_id,
            ApprovalDecisionRequest(actor="A07", decision=ApprovalStatus.APPROVED),
        )
    except PermissionDeniedError:
        non_founder_blocked = True
    assert non_founder_blocked is True

    engine.decide_approval(
        blocked_task.approval_id,
        ApprovalDecisionRequest(actor="founder", decision=ApprovalStatus.APPROVED, note="Smoke test"),
    )
    assert engine.get_task(blocked_task.task_id).status == TaskStatus.ASSIGNED

    # Clean up ephemeral smoke docs so Firestore stays clean
    store.client.collection("tasks").document(task.task_id).delete()
    store.client.collection("tasks").document(blocked_task.task_id).delete()
    store.client.collection("approvals").document(blocked_task.approval_id).delete()

    # 5. Structured Cloud Logging write test
    log_client = cloud_logging.Client(project=PROJECT)
    logger = log_client.logger("tkv-orchestrator")
    logger.log_struct(
        {
            "event": "phase2.firestore_and_logging_verified",
            "project": PROJECT,
            "firestore_free_tier": True,
            "audit_loaded": audit_loaded,
            "timestamp": now,
        },
        severity="INFO",
    )

    print(
        json.dumps(
            {
                "project": PROJECT,
                "firestore_rw_pass": True,
                "firestore_idempotency_pass": True,
                "firestore_approval_gate_pass": True,
                "audit_report_seeded": audit_loaded,
                "cloud_logging_written": True,
                "agents_seeded": ["A00", "A03"],
                "timestamp": now,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
