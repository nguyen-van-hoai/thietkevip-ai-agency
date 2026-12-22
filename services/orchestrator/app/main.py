"""FastAPI service for THIETKEVIP AI Agency Orchestrator (Cloud Run & local)."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Query

from .audit_bridge import AuditExecutionError, AuditInputError, run_node_audit, validate_public_url
from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .models import (
    AgentId,
    ApprovalDecisionRequest,
    ApprovalStatus,
    AuditWorkflowRequest,
    Priority,
    TaskCreateRequest,
    TaskStatus,
    TaskTransitionRequest,
    utc_now_iso,
)
from .store import FirestoreStore, StateStore


def create_app(
    store: StateStore | None = None,
    audit_runner: Callable[..., dict[str, Any]] | None = None,
) -> FastAPI:
    if store is None:
        backend = os.getenv("TKV_STORE_BACKEND", "").lower()
        if backend == "firestore":
            project = os.getenv("GOOGLE_CLOUD_PROJECT", "thietkevip")
            store = FirestoreStore(project=project)
        else:
            state_file = os.getenv("TKV_STATE_FILE")
            store = StateStore(Path(state_file) if state_file else None)
    engine = OrchestratorEngine(store)
    runner = audit_runner or run_node_audit

    app = FastAPI(title="THIETKEVIP AI Agency Orchestrator", version="0.1.0")
    app.state.engine = engine

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "tkv-orchestrator",
            "version": "0.1.0",
            "storage_backend": store.backend_name,
            "timestamp": utc_now_iso(),
        }

    @app.post("/tasks")
    def create_task(req: TaskCreateRequest) -> dict[str, Any]:
        task, deduplicated = engine.create_task(req)
        return {"task": task.model_dump(), "deduplicated": deduplicated}

    @app.get("/tasks")
    def list_tasks(
        status: TaskStatus | None = Query(default=None),
        to_agent: AgentId | None = Query(default=None),
        project_id: str | None = Query(default=None),
    ) -> dict[str, Any]:
        tasks = engine.list_tasks(status=status, to_agent=to_agent, project_id=project_id)
        return {"count": len(tasks), "tasks": [t.model_dump() for t in tasks]}

    @app.get("/tasks/{task_id}")
    def get_task(task_id: str) -> dict[str, Any]:
        try:
            return engine.get_task(task_id).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/tasks/{task_id}/transition")
    def transition_task(task_id: str, req: TaskTransitionRequest) -> dict[str, Any]:
        try:
            return engine.transition_task(task_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.get("/approvals")
    def list_approvals(status: ApprovalStatus | None = Query(default=None)) -> dict[str, Any]:
        items = engine.list_approvals(status=status)
        return {"count": len(items), "approvals": [a.model_dump() for a in items]}

    @app.post("/approvals/{approval_id}/decide")
    def decide_approval(approval_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
        try:
            return engine.decide_approval(approval_id, req).model_dump()
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    @app.post("/workflows/wf03/audit")
    def run_wf03_audit(req: AuditWorkflowRequest) -> dict[str, Any]:
        try:
            clean_url = validate_public_url(req.url)
        except AuditInputError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

        date_tag = req.date_tag or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        idem = f"wf03:{clean_url}:{req.strategy}:{date_tag}"
        task, dedup = engine.create_task(
            TaskCreateRequest(
                project_id=req.project_id,
                from_agent=AgentId.A00,
                to_agent=AgentId.A03,
                task_type="website_audit",
                priority=Priority.HIGH,
                input_reference=clean_url,
                expected_output="audit_report/v1",
                acceptance_criteria=["has_evidence", "no_fabricated_psi", "robots_respected"],
                idempotency_key=idem,
            )
        )
        if dedup and task.output_reference:
            existing = store.get_audit(task.output_reference)
            if existing is not None:
                return {"deduplicated": True, "task": task.model_dump(), "audit": existing}

        if task.status == TaskStatus.ASSIGNED:
            engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.RUNNING))

        try:
            report = runner(url=clean_url, strategy=req.strategy)
        except AuditInputError as e:
            engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.FAILED, note=str(e)))
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (AuditExecutionError, TimeoutError, Exception) as e:
            engine.transition_task(task.task_id, TaskTransitionRequest(actor=AgentId.A03, to_status=TaskStatus.FAILED, note=str(e)))
            raise HTTPException(status_code=502, detail=str(e)) from e

        audit_id = report["audit_id"]
        store.put_audit(audit_id, report)
        updated = engine.transition_task(
            task.task_id,
            TaskTransitionRequest(
                actor=AgentId.A03,
                to_status=TaskStatus.NEEDS_REVIEW,
                output_reference=audit_id,
                evidence=report.get("findings", []),
                note="Audit completed; pending A09 QA / Founder review",
            ),
        )
        return {"deduplicated": False, "task": updated.model_dump(), "audit": report}

    @app.get("/dashboard/summary")
    def dashboard_summary() -> dict[str, Any]:
        return engine.dashboard_summary()

    return app


app = create_app()
