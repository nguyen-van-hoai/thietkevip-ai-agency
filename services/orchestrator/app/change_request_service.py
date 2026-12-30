"""Stage 4 (4-stage model, WF12): Post-handover Change Request Loop -> Gate 4 -> QA -> Return to Stage 3 Maintenance.

Lifecycle:
  1. create_request()   -> analyzes category/effort/quote, opens Gate 4 (`change_request_quote`), status='awaiting_approval'
  2. Founder approves   -> engine._propagate_decision sets status='approved' (or 'rejected')
  3. start_work()       -> blocks (403) unless approved; sets status='in_progress'
  4. complete_request() -> requires independent QA (`A09` or `founder`, blocks `A07` with 403), sets status='done',
                           confirms parent project stays/returns to stage='maintenance' (closed loop back to Stage 3).
"""
from __future__ import annotations

import hashlib
from enum import Enum
from typing import Any, Callable

from pydantic import BaseModel, Field

from .delivery_service import PaymentRecord, ProjectStage, default_qa_probe
from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .models import AgentId, Priority, TaskCreateRequest, utc_now_iso
from .store import StateStore

HOURLY_RATE_VND = 500_000
CATEGORY_DEFAULT_HOURS: dict[str, float] = {
    "bug_fix": 1.0,
    "content_edit": 1.0,
    "seo_perf": 3.0,
    "feature_upgrade": 4.0,
}
CATEGORY_SOLUTION_PLAN: dict[str, str] = {
    "bug_fix": "1) Tái hiện lỗi trên staging → 2) Vá mã nguồn/cấu hình → 3) QA kiểm tra hồi quy → 4) Cập nhật production & theo dõi lại.",
    "content_edit": "1) Chuẩn hóa nội dung & tối ưu ảnh (WebP, alt) → 2) Cập nhật trên staging → 3) Duyệt hiển thị mobile/desktop → 4) Xuất bản.",
    "seo_perf": "1) Đo baseline PSI/HTML → 2) Tối ưu LCP/CLS/Schema/Meta trên staging → 3) Đo lại so sánh bằng Audit Engine → 4) Phát hành.",
    "feature_upgrade": "1) Phân tích yêu cầu & tác động giao diện → 2) Triển khai tính năng trên staging → 3) QA độc lập (A09) → 4) Bàn giao & quay về bảo trì.",
}
CATEGORY_LABEL_VI: dict[str, str] = {
    "bug_fix": "Sửa lỗi vận hành",
    "content_edit": "Chỉnh sửa nội dung",
    "seo_perf": "Tối ưu tốc độ & Google",
    "feature_upgrade": "Nâng cấp tính năng",
}
ALLOWED_CR_QA_ACTORS = frozenset({"A09", "founder"})


class CRCategory(str, Enum):
    BUG_FIX = "bug_fix"
    CONTENT_EDIT = "content_edit"
    FEATURE_UPGRADE = "feature_upgrade"
    SEO_PERF = "seo_perf"


class CRStatus(str, Enum):
    NEW = "new"
    ANALYZING = "analyzing"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class Stage4CRCreateRequest(BaseModel):
    project_id: str = Field(min_length=3, max_length=64)
    request_summary: str = Field(min_length=5, max_length=400)
    category: CRCategory = CRCategory.FEATURE_UPGRADE
    est_hours: float | None = Field(default=None, gt=0, le=80)
    included_in_care_plan: bool = False
    requested_by: str = Field(default="client", min_length=2, max_length=80)


class Stage4CRStartRequest(BaseModel):
    actor: str = Field(default="A07", min_length=2, max_length=40)
    staging_note: str = Field(default="", max_length=300)


class Stage4CRCompleteRequest(BaseModel):
    qa_actor: str = Field(default="A09", min_length=2, max_length=40)
    qa_passed: bool = True
    handover_note: str = Field(default="", max_length=400)
    skip_live_probe: bool = False
    verify_url: str = Field(default="", max_length=500)


class ChangeRequestRecord(BaseModel):
    id: str
    schema_version: str = "change_request/v1"
    stage: int = 4
    project_id: str
    domain: str
    customer_name: str
    is_simulation: bool = False
    request_summary: str
    category: CRCategory
    est_hours: float
    included_in_care_plan: bool = False
    quote_vnd: int
    proposed_solution: str
    status: CRStatus = CRStatus.AWAITING_APPROVAL
    approval_id: str | None = None
    task_id: str | None = None
    requested_by: str = "client"
    staging_note: str = ""
    qa_actor: str | None = None
    qa_probe_summary: dict[str, Any] = Field(default_factory=dict)
    handover_note: str = ""
    returned_to_stage3: bool = False
    created_by: str = "A10"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    completed_at: str | None = None
    version: int = 1


def cr_id_for_request(project_id: str, summary: str, date_tag: str) -> str:
    norm = " ".join(summary.strip().lower().split())
    digest = hashlib.sha256(f"wf12:{project_id}:{norm}:{date_tag}".encode("utf-8")).hexdigest()[:10]
    return f"CR-{digest}"


class ChangeRequestService:
    def __init__(
        self,
        store: StateStore,
        orchestrator: OrchestratorEngine,
        qa_probe: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.store = store
        self.orchestrator = orchestrator
        self.qa_probe = qa_probe or default_qa_probe

    def create_request(self, req: Stage4CRCreateRequest) -> dict[str, Any]:
        proj = self.store.get_project(req.project_id)
        if proj is None:
            raise NotFoundError(f"Project {req.project_id} not found")

        now = utc_now_iso()
        cid = cr_id_for_request(proj.id, req.request_summary, now[:10])
        existing = self.store.get_change_request(cid)
        if existing is not None:
            return {"deduplicated": True, "change_request": existing.model_dump()}

        hours = round(float(req.est_hours if req.est_hours is not None else CATEGORY_DEFAULT_HOURS[req.category.value]), 1)
        # Included in care plan covers minor bug fixes / content edits <= 1.5h at 0 VND
        covered = bool(req.included_in_care_plan and req.category in (CRCategory.BUG_FIX, CRCategory.CONTENT_EDIT) and hours <= 1.5)
        quote_vnd = 0 if covered else int(round(hours * HOURLY_RATE_VND))
        price_label = "0 ₫ (Trong gói bảo trì)" if covered else f"{quote_vnd:,.0f} ₫ ({hours}h × 500k)".replace(",", ".")

        cat_label_vi = CATEGORY_LABEL_VI.get(req.category.value, req.category.value)
        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=proj.id,
                from_agent=AgentId.A10,
                to_agent=AgentId.A07,
                task_type="stage4_change_request",
                priority=Priority.MEDIUM if req.category != CRCategory.BUG_FIX else Priority.HIGH,
                input_reference=f"firestore://change_requests/{cid}",
                expected_output="cr_deployed_and_returned_to_stage3_maintenance",
                acceptance_criteria=["founder_and_client_confirmed_quote", "independent_qa_passed", "returned_to_maintenance"],
                idempotency_key=f"wf12:{cid}",
                requires_approval_action="change_request_quote",
                approval_impact=f"[GĐ4 · {cat_label_vi}] {proj.domain}: {req.request_summary[:120]} · Báo giá: {price_label}",
            )
        )

        rec = ChangeRequestRecord(
            id=cid,
            project_id=proj.id,
            domain=proj.domain,
            customer_name=proj.customer_name,
            is_simulation=bool(proj.is_simulation),
            request_summary=req.request_summary.strip(),
            category=req.category,
            est_hours=hours,
            included_in_care_plan=covered,
            quote_vnd=quote_vnd,
            proposed_solution=CATEGORY_SOLUTION_PLAN[req.category.value],
            status=CRStatus.AWAITING_APPROVAL,
            approval_id=task.approval_id,
            task_id=task.task_id,
            requested_by=req.requested_by.strip(),
            created_at=now,
            updated_at=now,
        )
        self.store.put_change_request(rec)
        self.store.append_event({
            "timestamp": now,
            "type": "stage4.cr_created",
            "severity": "info",
            "actor": "A10",
            "target_ref": cid,
            "details": f"project={proj.id}, domain={proj.domain}, category={req.category.value}, quote_vnd={quote_vnd}, gate={task.approval_id}",
        })
        return {"deduplicated": False, "change_request": rec.model_dump(), "task": task.model_dump()}

    def start_work(self, cr_id: str, req: Stage4CRStartRequest) -> ChangeRequestRecord:
        rec = self.store.get_change_request(cr_id)
        if rec is None:
            raise NotFoundError(f"Change request {cr_id} not found")
        if rec.status != CRStatus.APPROVED:
            raise PermissionDeniedError(
                f"Change request {cr_id} has status='{rec.status.value}'; Gate 4 ({rec.approval_id}) must be approved by Founder first"
            )
        now = utc_now_iso()
        rec.status = CRStatus.IN_PROGRESS
        rec.staging_note = req.staging_note.strip() or "Đang triển khai trên môi trường staging"
        rec.updated_at = now
        rec.version += 1
        self.store.put_change_request(rec)
        self.store.append_event({
            "timestamp": now,
            "type": "stage4.cr_started",
            "severity": "info",
            "actor": req.actor,
            "target_ref": cr_id,
            "details": rec.staging_note,
        })
        return rec

    def complete_request(self, cr_id: str, req: Stage4CRCompleteRequest) -> dict[str, Any]:
        rec = self.store.get_change_request(cr_id)
        if rec is None:
            raise NotFoundError(f"Change request {cr_id} not found")
        qa_actor = req.qa_actor.strip()
        if qa_actor not in ALLOWED_CR_QA_ACTORS:
            raise PermissionDeniedError(
                f"Actor '{qa_actor}' cannot sign off QA for {cr_id}; only independent A09 QA or Founder is authorized"
            )
        if rec.status not in (CRStatus.IN_PROGRESS, CRStatus.APPROVED):
            raise StateConflictError(f"Change request {cr_id} cannot complete from status='{rec.status.value}'")
        if not req.qa_passed:
            rec.status = CRStatus.IN_PROGRESS
            rec.qa_actor = qa_actor
            rec.handover_note = req.handover_note.strip() or "QA chưa đạt — trả lại chỉnh sửa"
            rec.updated_at = utc_now_iso()
            rec.version += 1
            self.store.put_change_request(rec)
            return {"change_request": rec.model_dump(), "returned_to_stage3": False}

        if req.skip_live_probe and not rec.is_simulation:
            raise PermissionDeniedError(
                "Dự án thương mại THỰC TẾ bắt buộc quét sống lại website sau khi nâng cấp — không được phép bỏ qua kiểm tra mạng."
            )

        proj = self.store.get_project(rec.project_id)
        verify_url = req.verify_url.strip() or f"https://{rec.domain}"
        probe_summary: dict[str, Any] = {"probe_mode": "skipped_simulation", "url": verify_url}
        if not req.skip_live_probe:
            impl_val = proj.implementation_type.value if proj is not None else "wordpress"
            probe = self.qa_probe(verify_url, store=self.store, implementation_type=impl_val)
            p_err = probe.get("error")
            p_status = probe.get("http_status")
            probe_summary = {
                "probe_mode": probe.get("probe_mode", "live_http"),
                "url": verify_url,
                "http_status": p_status,
                "latency_ms": probe.get("latency_ms"),
                "ssl_valid": probe.get("ssl_valid"),
                "error": p_err,
            }
            if p_err or p_status is None or int(p_status) >= 400:
                reason = p_err or f"HTTP {p_status}"
                rec.qa_probe_summary = probe_summary
                rec.updated_at = utc_now_iso()
                rec.version += 1
                self.store.put_change_request(rec)
                raise StateConflictError(
                    f"Chưa thể nghiệm thu {cr_id}: Website {verify_url} chưa truy cập được ({reason}). "
                    f"Hãy kiểm tra & khắc phục trước khi đóng yêu cầu!"
                )

        now = utc_now_iso()
        rec.status = CRStatus.DONE
        rec.qa_actor = qa_actor
        rec.qa_probe_summary = probe_summary
        rec.handover_note = req.handover_note.strip() or "Kiểm duyệt đạt chuẩn, đã bàn giao và quay về giai đoạn bảo trì (GĐ3)"
        rec.returned_to_stage3 = True
        rec.completed_at = now
        rec.updated_at = now
        rec.version += 1
        self.store.put_change_request(rec)

        # Ensure parent project returns cleanly to Stage 3 Maintenance & logs paid CR invoice if > 0 VND
        project_stage = None
        if proj is not None:
            proj.stage = ProjectStage.MAINTENANCE
            if rec.quote_vnd > 0 and not any(p.id == f"PAY-{rec.id}" for p in proj.payments):
                proj.payments.append(PaymentRecord(
                    id=f"PAY-{rec.id}",
                    label=f"Phí nâng cấp GĐ4 ({rec.id}): {rec.request_summary[:70]}",
                    amount_vnd=rec.quote_vnd,
                    status="pending",
                    created_at=now,
                ))
            proj.updated_at = now
            proj.version += 1
            self.store.put_project(proj)
            project_stage = proj.stage.value

        self.store.append_event({
            "timestamp": now,
            "type": "stage4.cr_completed_returned_to_stage3",
            "severity": "info",
            "actor": qa_actor,
            "target_ref": cr_id,
            "details": f"project={rec.project_id} returned to stage={project_stage}; quote_vnd={rec.quote_vnd}; probe={probe_summary.get('probe_mode')}",
        })
        return {"change_request": rec.model_dump(), "returned_to_stage3": True, "project_stage": project_stage}

    def list_requests(self, project_id: str | None = None, status: CRStatus | None = None) -> list[ChangeRequestRecord]:
        items = self.store.all_change_requests()
        if project_id:
            items = [x for x in items if x.project_id == project_id]
        if status:
            items = [x for x in items if x.status == status]
        return sorted(items, key=lambda x: x.created_at, reverse=True)
