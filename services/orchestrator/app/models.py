"""Domain schemas aligned with Master Plan §9, §12, §15 and API_SPECIFICATION.md."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class AgentId(str, Enum):
    FOUNDER = "founder"
    SYSTEM = "system"
    A00 = "A00"
    A01 = "A01"
    A02 = "A02"
    A03 = "A03"
    A04 = "A04"
    A05 = "A05"
    A06 = "A06"
    A07 = "A07"
    A08 = "A08"
    A09 = "A09"
    A10 = "A10"


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    RUNNING = "running"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"
    CANCELLED = "cancelled"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


# Mandatory Founder-only approval actions (Master Plan §9)
SENSITIVE_APPROVAL_ACTIONS: frozenset[str] = frozenset({
    "final_quote",
    "contract_sign",
    "bulk_outreach",
    "customer_data_delete",
    "customer_data_export",
    "payment",
    "iam_change",
    "prod_deploy",
    "scope_change",
    "legal_privacy",
    "send_redesign_demo",  # Gate 1 (4-stage model): Founder approves sending demo + comparison report
    "change_request_quote",  # Gate 4 (4-stage model): Founder approves CR quote before sending
})

ALLOWED_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.PENDING: frozenset({TaskStatus.ASSIGNED, TaskStatus.BLOCKED, TaskStatus.CANCELLED}),
    TaskStatus.ASSIGNED: frozenset({TaskStatus.RUNNING, TaskStatus.BLOCKED, TaskStatus.CANCELLED}),
    TaskStatus.RUNNING: frozenset({
        TaskStatus.COMPLETED,
        TaskStatus.NEEDS_REVIEW,
        TaskStatus.FAILED,
        TaskStatus.BLOCKED,
        TaskStatus.CANCELLED,
    }),
    TaskStatus.BLOCKED: frozenset({TaskStatus.ASSIGNED, TaskStatus.CANCELLED}),
    TaskStatus.FAILED: frozenset({TaskStatus.ASSIGNED, TaskStatus.CANCELLED}),
    TaskStatus.NEEDS_REVIEW: frozenset({TaskStatus.COMPLETED, TaskStatus.ASSIGNED, TaskStatus.FAILED, TaskStatus.CANCELLED}),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}


class AuditTrailEntry(BaseModel):
    timestamp: str = Field(default_factory=utc_now_iso)
    actor: str
    event: str
    details: str = ""


class TaskCreateRequest(BaseModel):
    project_id: str | None = None
    from_agent: AgentId = AgentId.A00
    to_agent: AgentId
    task_type: str = Field(min_length=2, max_length=100)
    priority: Priority = Priority.MEDIUM
    input_reference: str = Field(min_length=1, max_length=500)
    expected_output: str = Field(min_length=1, max_length=300)
    acceptance_criteria: list[str] = Field(default_factory=list)
    deadline: str | None = None
    max_attempts: int = Field(default=3, ge=1, le=5)
    idempotency_key: str = Field(min_length=3, max_length=200)
    requires_approval_action: str | None = None
    approval_impact: str | None = None

    @field_validator("task_type", "input_reference", "expected_output", "idempotency_key")
    @classmethod
    def no_control_chars(cls, v: str) -> str:
        if any(ord(ch) < 32 for ch in v):
            raise ValueError("Control characters are not allowed")
        return v.strip()


class TaskRecord(BaseModel):
    task_id: str
    project_id: str | None = None
    from_agent: AgentId
    to_agent: AgentId
    task_type: str
    status: TaskStatus
    priority: Priority
    input_reference: str
    expected_output: str
    output_reference: str | None = None
    acceptance_criteria: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    requires_review: bool = False
    requires_approval_action: str | None = None
    approval_id: str | None = None
    blocked_reason: str | None = None
    idempotency_key: str
    attempt: int = 0
    max_attempts: int = 3
    deadline: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    created_by: str = "A00"
    version: int = 1
    audit_trail: list[AuditTrailEntry] = Field(default_factory=list)


class TaskTransitionRequest(BaseModel):
    actor: AgentId
    to_status: TaskStatus
    output_reference: str | None = None
    evidence: list[dict[str, Any]] | None = None
    note: str = ""


class ApprovalRecord(BaseModel):
    approval_id: str
    task_id: str
    action_type: str
    target_ref: str
    impact: str
    requested_by: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    decided_by: str | None = None
    decided_at: str | None = None
    note: str = ""
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class ApprovalDecisionRequest(BaseModel):
    actor: str
    decision: ApprovalStatus
    note: str = ""

    @field_validator("decision")
    @classmethod
    def only_approve_or_reject(cls, v: ApprovalStatus) -> ApprovalStatus:
        if v not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
            raise ValueError("Decision must be 'approved' or 'rejected'")
        return v


class AuditWorkflowRequest(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    strategy: str = Field(default="mobile", pattern="^(mobile|desktop)$")
    project_id: str | None = None
    date_tag: str | None = None
