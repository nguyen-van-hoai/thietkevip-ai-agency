"""Core A00 Orchestrator engine: task routing, idempotency, MP §9 approval gates, retries."""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from .models import (
    ALLOWED_TRANSITIONS,
    SENSITIVE_APPROVAL_ACTIONS,
    AgentId,
    ApprovalDecisionRequest,
    ApprovalRecord,
    ApprovalStatus,
    AuditTrailEntry,
    TaskCreateRequest,
    TaskRecord,
    TaskStatus,
    TaskTransitionRequest,
    utc_now_iso,
)
from .store import StateStore, task_id_for_key

logger = logging.getLogger("tkv.orchestrator")


class PermissionDeniedError(Exception):
    pass


class StateConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


class OrchestratorEngine:
    def __init__(self, store: StateStore) -> None:
        self.store = store

    def _emit_event(self, event_type: str, severity: str, actor: str, target_ref: str, details: str) -> None:
        ev = {
            "timestamp": utc_now_iso(),
            "type": event_type,
            "severity": severity,
            "actor": actor,
            "target_ref": target_ref,
            "details": details,
        }
        self.store.append_event(ev)
        logger.info(json.dumps(ev, ensure_ascii=False))

    def create_task(self, req: TaskCreateRequest) -> tuple[TaskRecord, bool]:
        existing = self.store.find_task_by_idempotency(req.idempotency_key)
        if existing is not None:
            return existing, True

        task_id = task_id_for_key(req.idempotency_key)
        digest = hashlib.sha256(req.idempotency_key.encode("utf-8")).hexdigest()[:12]

        needs_approval = bool(
            req.requires_approval_action and req.requires_approval_action in SENSITIVE_APPROVAL_ACTIONS
        )
        initial_status = TaskStatus.BLOCKED if needs_approval else TaskStatus.ASSIGNED
        approval_id: str | None = None
        blocked_reason: str | None = None

        if needs_approval:
            approval_id = f"APR-{digest}"
            blocked_reason = f"awaiting_founder_approval:{req.requires_approval_action}"
            approval = ApprovalRecord(
                approval_id=approval_id,
                task_id=task_id,
                action_type=req.requires_approval_action or "sensitive_action",
                target_ref=req.input_reference,
                impact=req.approval_impact or f"Sensitive action '{req.requires_approval_action}' for {req.to_agent.value}",
                requested_by=req.from_agent.value,
            )
            self.store.put_approval(approval)
            self._emit_event(
                "approval.requested",
                "high",
                req.from_agent.value,
                approval_id,
                f"Task {task_id} blocked pending Founder approval ({req.requires_approval_action})",
            )

        task = TaskRecord(
            task_id=task_id,
            project_id=req.project_id,
            from_agent=req.from_agent,
            to_agent=req.to_agent,
            task_type=req.task_type,
            status=initial_status,
            priority=req.priority,
            input_reference=req.input_reference,
            expected_output=req.expected_output,
            acceptance_criteria=req.acceptance_criteria,
            requires_approval_action=req.requires_approval_action,
            approval_id=approval_id,
            blocked_reason=blocked_reason,
            idempotency_key=req.idempotency_key,
            max_attempts=req.max_attempts,
            deadline=req.deadline,
            created_by=req.from_agent.value,
            audit_trail=[
                AuditTrailEntry(
                    actor=req.from_agent.value,
                    event="created",
                    details=f"Assigned to {req.to_agent.value} with status={initial_status.value}",
                )
            ],
        )
        self.store.put_task(task)
        self._emit_event("task.created", "info", req.from_agent.value, task_id, f"{req.task_type} -> {req.to_agent.value}")
        return task, False

    def get_task(self, task_id: str) -> TaskRecord:
        task = self.store.get_task(task_id)
        if task is None:
            raise NotFoundError(f"Task {task_id} not found")
        return task

    def list_tasks(
        self,
        status: TaskStatus | None = None,
        to_agent: AgentId | None = None,
        project_id: str | None = None,
    ) -> list[TaskRecord]:
        items = self.store.all_tasks()
        if status:
            items = [t for t in items if t.status == status]
        if to_agent:
            items = [t for t in items if t.to_agent == to_agent]
        if project_id:
            items = [t for t in items if t.project_id == project_id]
        return sorted(items, key=lambda t: t.created_at, reverse=True)

    def transition_task(self, task_id: str, req: TaskTransitionRequest) -> TaskRecord:
        task = self.get_task(task_id)

        if task.status == TaskStatus.BLOCKED and task.approval_id:
            apr = self.store.get_approval(task.approval_id)
            if req.to_status != TaskStatus.CANCELLED and (not apr or apr.status != ApprovalStatus.APPROVED):
                self._emit_event(
                    "security.approval_bypass_blocked",
                    "high",
                    req.actor.value,
                    task_id,
                    f"Attempted transition {task.status.value}->{req.to_status.value} without approval",
                )
                raise PermissionDeniedError(
                    f"Task {task_id} requires Founder approval ({task.approval_id}) before proceeding"
                )

        if req.to_status not in ALLOWED_TRANSITIONS[task.status]:
            raise StateConflictError(f"Invalid transition: {task.status.value} -> {req.to_status.value}")

        if task.status == TaskStatus.FAILED and req.to_status == TaskStatus.ASSIGNED:
            if task.attempt >= task.max_attempts:
                raise StateConflictError(f"Max retry attempts ({task.max_attempts}) reached for {task_id}")

        if req.to_status == TaskStatus.RUNNING:
            task.attempt += 1

        prev = task.status
        task.status = req.to_status
        task.updated_at = utc_now_iso()
        task.version += 1
        if req.output_reference is not None:
            task.output_reference = req.output_reference
        if req.evidence is not None:
            task.evidence = req.evidence
        if req.to_status == TaskStatus.NEEDS_REVIEW:
            task.requires_review = True
        if req.to_status == TaskStatus.COMPLETED:
            task.requires_review = False
        task.audit_trail.append(
            AuditTrailEntry(
                actor=req.actor.value,
                event=f"transition:{prev.value}->{req.to_status.value}",
                details=req.note,
            )
        )
        self.store.put_task(task)
        self._emit_event("task.transitioned", "info", req.actor.value, task_id, f"{prev.value}->{req.to_status.value}")
        return task

    def list_approvals(self, status: ApprovalStatus | None = None) -> list[ApprovalRecord]:
        items = self.store.all_approvals()
        if status:
            items = [a for a in items if a.status == status]
        return sorted(items, key=lambda a: a.created_at, reverse=True)

    def decide_approval(self, approval_id: str, req: ApprovalDecisionRequest) -> ApprovalRecord:
        apr = self.store.get_approval(approval_id)
        if apr is None:
            raise NotFoundError(f"Approval {approval_id} not found")
        if req.actor.strip().lower() != "founder":
            self._emit_event(
                "security.unauthorized_approval_attempt",
                "critical",
                req.actor,
                approval_id,
                "Non-founder actor attempted to decide approval",
            )
            raise PermissionDeniedError("Only the Founder can approve or reject sensitive actions")

        if apr.status != ApprovalStatus.PENDING:
            raise StateConflictError(f"Approval {approval_id} is already {apr.status.value} (immutable)")

        apr.status = req.decision
        apr.decided_by = "founder"
        apr.decided_at = utc_now_iso()
        apr.updated_at = apr.decided_at
        apr.note = req.note
        apr.version += 1
        self.store.put_approval(apr)

        task = self.store.get_task(apr.task_id)
        if task and task.status == TaskStatus.BLOCKED:
            if req.decision == ApprovalStatus.APPROVED:
                task.status = TaskStatus.ASSIGNED
                task.blocked_reason = None
                task.audit_trail.append(AuditTrailEntry(actor="founder", event="approval:approved", details=req.note))
            else:
                task.status = TaskStatus.CANCELLED
                task.blocked_reason = "rejected_by_founder"
                task.audit_trail.append(AuditTrailEntry(actor="founder", event="approval:rejected", details=req.note))
            task.updated_at = utc_now_iso()
            task.version += 1
            self.store.put_task(task)

        self._propagate_decision(apr, req)
        self._emit_event("approval.decided", "high", "founder", approval_id, f"decision={req.decision.value}")
        return apr

    def _propagate_decision(self, apr: ApprovalRecord, req: ApprovalDecisionRequest) -> None:
        """Propagate a Founder decision to linked business records (proposal / demo pack / lead)."""
        approved = req.decision == ApprovalStatus.APPROVED
        now = utc_now_iso()
        lead_id: str | None = None
        try:
            if apr.action_type == "final_quote":
                for prop in self.store.all_proposals():
                    if prop.approval_id == apr.approval_id:
                        prop.status = "approved" if approved else "rejected"
                        prop.updated_at = now
                        prop.version += 1
                        self.store.put_proposal(prop)
                        lead_id = prop.lead_id
                        break
            elif apr.action_type == "send_redesign_demo":
                getter = getattr(self.store, "all_demo_packs", None)
                for pack in (getter() if getter else []):
                    if pack.get("approval_id") == apr.approval_id:
                        pack["status"] = "approved_to_send" if approved else "rejected"
                        pack["updated_at"] = now
                        self.store.put_demo_pack(pack["id"], pack)
                        lead_id = pack.get("lead_id")
                        break
            elif apr.action_type == "prod_deploy":
                getter = getattr(self.store, "all_projects", None)
                for proj in (getter() if getter else []):
                    if proj.prod_deploy_approval_id == apr.approval_id:
                        from .delivery_service import MilestoneStatus, ProjectStage

                        if approved:
                            proj.production_approved = True
                            for m in proj.milestones:
                                if m.code == "M6":
                                    m.status = MilestoneStatus.DONE
                                    m.completed_at = now
                                    m.approval_id = apr.approval_id
                                    break
                        else:
                            proj.production_approved = False
                            proj.qa_passed = False
                            proj.stage = ProjectStage.DEV
                        proj.updated_at = now
                        proj.version += 1
                        self.store.put_project(proj)
                        break
            elif apr.action_type == "change_request_quote":
                getter = getattr(self.store, "all_change_requests", None)
                for cr in (getter() if getter else []):
                    if cr.approval_id == apr.approval_id:
                        from .change_request_service import CRStatus

                        cr.status = CRStatus.APPROVED if approved else CRStatus.REJECTED
                        cr.updated_at = now
                        cr.version += 1
                        self.store.put_change_request(cr)
                        break
            if lead_id and approved:
                lead = self.store.get_lead(lead_id)
                if lead is not None:
                    from .crm_models import LeadStatus

                    order = list(LeadStatus)
                    should_promote = (
                        lead.status == LeadStatus.DISQUALIFIED
                        or (
                            order.index(lead.status) < order.index(LeadStatus.PROPOSAL)
                            and lead.status != LeadStatus.LOST
                        )
                    )
                    if should_promote:
                        lead.status = LeadStatus.PROPOSAL
                        lead.next_action = "Đã duyệt — gửi bản xem thử / đề xuất cho khách và theo dõi phản hồi"
                        lead.updated_at = now
                        lead.version += 1
                        self.store.put_lead(lead)
        except Exception as exc:  # propagation must never undo an immutable Founder decision
            self._emit_event("approval.propagation_failed", "high", "A00", apr.approval_id, str(exc))

    def dashboard_summary(self) -> dict[str, Any]:
        tasks = self.store.all_tasks()
        counts = {s.value: 0 for s in TaskStatus}
        for t in tasks:
            counts[t.status.value] += 1
        terminal = counts["completed"] + counts["failed"]
        success_rate = round((counts["completed"] / terminal) * 100, 1) if terminal > 0 else None
        pending_approvals = sum(1 for a in self.store.all_approvals() if a.status == ApprovalStatus.PENDING)
        return {
            "data_type": "live_operational",
            "storage_backend": self.store.backend_name,
            "tasks_total": len(tasks),
            "tasks_by_status": counts,
            "pending_approvals": pending_approvals,
            "audits_recorded": self.store.count_audits(),
            "workflow_success_rate_pct": success_rate,
            "generated_at": utc_now_iso(),
        }
