"""FastAPI service for THIETKEVIP AI Agency Orchestrator (A00) + Sales Engine (A02/A03/WF01-WF03)."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from .audit_bridge import AuditExecutionError, AuditInputError, run_node_audit, validate_public_url
from .crm_models import (
    DiscoverWebsiteLeadRequest,
    LeadClass,
    LeadIngestRequest,
    LeadNiche,
    LeadStatus,
    QualifyLeadRequest,
)
from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .lead_service import SalesEngineService
from .proposal_service import AuditApproveRequest, ProposalGenerateRequest, ProposalService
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
from .sheets_sync import pull_edits_from_gsheets_cli, sync_leads_to_gsheets_cli
from .store import FirestoreStore, StateStore


def create_app(
    store: StateStore | None = None,
    audit_runner: Callable[..., dict[str, Any]] | None = None,
    workspace_publisher: Callable[..., dict[str, Any]] | None = None,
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
    sales = SalesEngineService(store=store, audit_runner=runner)
    proposals = ProposalService(store=store, orchestrator=engine, workspace_publisher=workspace_publisher)

    app = FastAPI(title="THIETKEVIP AI Agency Orchestrator", version="0.4.0")
    app.state.engine = engine
    app.state.sales = sales
    app.state.proposals = proposals

    static_index = Path(__file__).resolve().parent / "static" / "index.html"

    @app.get("/", response_class=HTMLResponse)
    def founder_control_center() -> HTMLResponse:
        if not static_index.exists():
            raise HTTPException(status_code=500, detail="Control Center UI bundle missing")
        return HTMLResponse(content=static_index.read_text(encoding="utf-8"))

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "tkv-orchestrator",
            "version": "0.4.0",
            "storage_backend": store.backend_name,
            "timestamp": utc_now_iso(),
        }

    # --- A00 Task & Approval Endpoints ---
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

    # --- WF03 Website Audit ---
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

    # --- Phase 3: A02 Lead Generation & WF02 Qualification ---
    @app.post("/leads")
    def ingest_lead(req: LeadIngestRequest) -> dict[str, Any]:
        try:
            return sales.ingest_lead(req)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @app.get("/leads")
    def list_leads(
        niche: LeadNiche | None = Query(default=None),
        lead_class: LeadClass | None = Query(default=None),
        status: LeadStatus | None = Query(default=None),
    ) -> dict[str, Any]:
        items = sales.list_leads(niche=niche, lead_class=lead_class, status=status)
        return {"count": len(items), "leads": [x.model_dump() for x in items]}

    @app.post("/leads/{lead_id}/qualify")
    def qualify_lead(lead_id: str, req: QualifyLeadRequest) -> dict[str, Any]:
        try:
            return sales.qualify_lead(lead_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except AuditInputError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (AuditExecutionError, TimeoutError) as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/workflows/wf01/discover")
    def wf01_discover(req: DiscoverWebsiteLeadRequest) -> dict[str, Any]:
        try:
            return sales.discover_and_qualify(req)
        except (ValueError, AuditInputError) as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except (AuditExecutionError, TimeoutError) as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/crm/sync-sheets")
    def sync_sheets(spreadsheet_id: str = Query(min_length=10)) -> dict[str, Any]:
        try:
            return sync_leads_to_gsheets_cli(store=store, spreadsheet_id=spreadsheet_id)
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.post("/crm/pull-sheets")
    def pull_sheets(spreadsheet_id: str = Query(min_length=10)) -> dict[str, Any]:
        try:
            return pull_edits_from_gsheets_cli(store=store, spreadsheet_id=spreadsheet_id)
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    # --- Phase 3: WF04 Sales Proposal Generator & Audit QA Approval ---
    @app.post("/audits/{audit_id}/approve")
    def approve_audit(audit_id: str, req: AuditApproveRequest) -> dict[str, Any]:
        try:
            return proposals.approve_audit(audit_id, req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except PermissionDeniedError as e:
            raise HTTPException(status_code=403, detail=str(e)) from e

    @app.post("/workflows/wf04/proposal")
    def wf04_generate_proposal(req: ProposalGenerateRequest) -> dict[str, Any]:
        try:
            return proposals.generate_proposal(req)
        except NotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        except StateConflictError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except Exception as e:
            raise HTTPException(status_code=502, detail=str(e)) from e

    @app.get("/proposals")
    def list_proposals() -> dict[str, Any]:
        items = sorted(store.all_proposals(), key=lambda p: p.created_at, reverse=True)
        return {"count": len(items), "proposals": [p.model_dump() for p in items]}

    @app.get("/proposals/{proposal_id}")
    def get_proposal(proposal_id: str) -> dict[str, Any]:
        prop = store.get_proposal(proposal_id)
        if prop is None:
            raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found")
        return prop.model_dump()

    @app.get("/dashboard/summary")
    def dashboard_summary() -> dict[str, Any]:
        base = engine.dashboard_summary()
        leads = store.all_leads()
        base["leads_total"] = len(leads)
        base["leads_qualified"] = sum(1 for x in leads if x.lead_class in (LeadClass.A, LeadClass.B))
        base["proposals_total"] = len(store.all_proposals())
        return base

    @app.get("/dashboard/full")
    def dashboard_full() -> dict[str, Any]:
        summary = engine.dashboard_summary()
        leads = sorted(
            store.all_leads(),
            key=lambda x: (x.score if x.score is not None else -1, x.updated_at),
            reverse=True,
        )
        proposals_list = sorted(store.all_proposals(), key=lambda p: p.created_at, reverse=True)
        approvals_list = engine.list_approvals()
        pending_approvals = [a.model_dump() for a in approvals_list if a.status == ApprovalStatus.PENDING]
        decided_approvals = [a.model_dump() for a in approvals_list if a.status != ApprovalStatus.PENDING][:20]
        tasks_list = engine.list_tasks()[:30]
        audits_raw = store.all_audits()
        audits_compact = []
        for a in sorted(audits_raw, key=lambda x: str(x.get("audited_at", "")), reverse=True):
            psi = a.get("psi") or {}
            audits_compact.append({
                "audit_id": a.get("audit_id") or a.get("id"),
                "url": a.get("final_url") or a.get("url") or "",
                "scope": a.get("scope", "single_page"),
                "status": a.get("status", "needs_review"),
                "reviewed_by": a.get("reviewed_by"),
                "opportunity_score": a.get("opportunity_score", 0),
                "findings_count": len(a.get("findings", [])) if isinstance(a.get("findings"), list) else a.get("pages_audited", 0),
                "psi_scores": psi.get("scores") if not psi.get("skipped") else None,
                "psi_metrics": psi.get("metricsText") if not psi.get("skipped") else psi.get("reason"),
                "report_doc_url": a.get("report_doc_url", ""),
                "audited_at": a.get("audited_at", ""),
            })

        leads_by_class = {"A": 0, "B": 0, "C": 0, "D": 0, "unscored": 0}
        for l in leads:
            key = l.lead_class.value if l.lead_class else "unscored"
            leads_by_class[key] = leads_by_class.get(key, 0) + 1

        pipeline_vnd = sum(p.total_vnd for p in proposals_list)

        return {
            "data_type": "live_operational",
            "version": "0.4.0",
            "storage_backend": store.backend_name,
            "generated_at": utc_now_iso(),
            "workspace_links": {
                "drive_root": "https://drive.google.com/drive/folders/1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln",
                "crm_sheets": "https://docs.google.com/spreadsheets/d/1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw/edit",
                "self_audit_doc": "https://docs.google.com/document/d/1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA/edit",
                "gcp_budgets": "https://console.cloud.google.com/billing/01F438-E50047-83179D/budgets",
            },
            "business": {
                "leads_total": len(leads),
                "leads_by_class": leads_by_class,
                "leads_qualified_ab": leads_by_class["A"] + leads_by_class["B"],
                "proposals_total": len(proposals_list),
                "customers_total": 0,
                "active_projects": 0,
                "revenue_vnd": 0,
                "outstanding_payments_vnd": 0,
                "leads": [l.model_dump() for l in leads],
                "proposals": [
                    {
                        "id": p.id,
                        "company_name": p.company_name,
                        "domain": p.domain,
                        "audit_id": p.audit_id,
                        "package_code": p.package_code.value,
                        "package_name": p.package_name,
                        "total_vnd": p.total_vnd,
                        "doc_url": p.doc_url,
                        "email_draft_id": p.email_draft_id,
                        "approval_id": p.approval_id,
                        "status": p.status,
                        "created_at": p.created_at,
                    }
                    for p in proposals_list
                ],
            },
            "ai_operations": {
                "agents_registered": store.all_agents(),
                "tasks_total": summary["tasks_total"],
                "tasks_by_status": summary["tasks_by_status"],
                "workflow_success_rate_pct": summary["workflow_success_rate_pct"],
                "pending_approvals_count": len(pending_approvals),
                "pending_approvals": pending_approvals,
                "decided_approvals": decided_approvals,
                "tasks": [t.model_dump() for t in tasks_list],
                "recent_events": store.recent_events(25),
            },
            "production": {
                "audits_recorded": len(audits_compact),
                "audits": audits_compact,
                "projects_by_stage": {},
                "stage_note": "Chưa có dự án khách hàng đang thi công (Phase 4 chưa mở).",
            },
            "financial": {
                "gcp_tier": "Always Free (Firestore freeTier=true, Cloud Run min=0 max=3)",
                "gcp_spend_recorded_vnd": 0,
                "gemini_spend_recorded_vnd": 0,
                "proposal_pipeline_vnd": pipeline_vnd,
                "pipeline_note": "Tổng giá trị báo giá nháp đang chờ duyệt — không phải doanh thu đã chốt.",
            },
        }

    return app


app = create_app()
