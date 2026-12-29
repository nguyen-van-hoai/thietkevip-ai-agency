"""Phase 4–5 Delivery Engine: WF05 Onboarding, WF06 PM, WF07 UX/UI, WF08 WP Staging, WF09 QA & Handover.

Enforces hard production gates (Master Plan §4, §9, §21, §22):
- WF07 requires brief_approved == True.
- WF08 requires design_frozen == True (staging only).
- WF09 requires actor == 'A09' (independent QA; A07 developer cannot self-approve).
- Production handover requires Founder-approved 'prod_deploy' Approval Gate.
"""
from __future__ import annotations

import hashlib
import re
from enum import Enum
from typing import Any, Callable

from pydantic import BaseModel, Field

from .crm_models import LeadStatus, normalize_domain
from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .handover_templates import (
    build_handover_gdocs_batch,
    build_handover_visual_specs,
    build_project_brief_gdocs_batch,
    build_project_brief_visual_specs,
    build_ux_ui_spec_gdocs_batch,
    build_ux_ui_spec_visual_specs,
    render_handover_markdown,
    render_project_brief_markdown,
    render_ux_ui_spec_markdown,
)
from .models import AgentId, ApprovalStatus, Priority, TaskCreateRequest, utc_now_iso
from .store import StateStore
from .workspace_bridge import (
    create_project_drive_workspace,
    create_proposal_gmail_draft,
    create_proposal_google_doc,
    is_workspace_cli_available,
)


class ProjectStage(str, Enum):
    ONBOARDING = "onboarding"
    UX = "ux"
    UI = "ui"
    DEV = "dev"
    QA = "qa"
    REVIEW = "review"
    LIVE = "live"
    MAINTENANCE = "maintenance"
    CLOSED = "closed"


class MilestoneStatus(str, Enum):
    PENDING = "pending"
    DONE = "done"
    OVERDUE = "overdue"


class CustomerRecord(BaseModel):
    id: str
    company_id: str | None = None
    billing_name: str
    domain: str
    tax_code: str | None = None
    primary_contact: str = ""
    is_simulation: bool = False
    status: str = "active"
    created_by: str = "A10"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class ProjectMilestone(BaseModel):
    code: str
    name: str
    owner_agent: str
    status: MilestoneStatus = MilestoneStatus.PENDING
    completed_at: str | None = None
    approval_id: str | None = None


class QADefect(BaseModel):
    id: str
    severity: str = Field(pattern="^(critical|high|medium|low)$")
    title: str
    steps_to_reproduce: str
    evidence: str
    status: str = Field(default="open", pattern="^(open|fixed|verified)$")


class QAReportRecord(BaseModel):
    id: str
    project_id: str
    build_version: str
    staging_url: str
    tested_by: str
    checks_passed: list[str]
    defects: list[QADefect] = Field(default_factory=list)
    release_recommendation: str  # pass | fail | conditional
    prod_deploy_approval_id: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class ProjectRecord(BaseModel):
    id: str
    contract_id: str
    customer_id: str
    customer_name: str
    domain: str
    proposal_id: str | None = None
    audit_id: str | None = None
    package_code: str = "RDS-1"
    price_vnd: int = 0
    is_simulation: bool = False
    stage: ProjectStage = ProjectStage.ONBOARDING
    brief_approved: bool = False
    design_frozen: bool = False
    staging_ready: bool = False
    qa_passed: bool = False
    production_approved: bool = False
    drive_folder_id: str = ""
    drive_folder_url: str = ""
    drive_subfolders: dict[str, str] = Field(default_factory=dict)
    brief_doc_url: str = ""
    ux_ui_doc_url: str = ""
    handover_doc_url: str = ""
    onboarding_draft_id: str | None = None
    staging_url: str = ""
    wp_build_manifest: dict[str, Any] = Field(default_factory=dict)
    ux_ui_package: dict[str, Any] = Field(default_factory=dict)
    prod_deploy_approval_id: str | None = None
    prod_deploy_task_id: str | None = None
    milestones: list[ProjectMilestone] = Field(default_factory=list)
    qa_reports: list[QAReportRecord] = Field(default_factory=list)
    change_requests: list[dict[str, Any]] = Field(default_factory=list)
    created_by: str = "A10"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class OnboardRequest(BaseModel):
    contract_id: str = Field(min_length=3, max_length=100)
    proposal_id: str | None = None
    customer_name: str | None = None
    domain: str | None = None
    package_code: str = "RDS-1"
    price_vnd: int = Field(default=15_000_000, ge=0)
    is_simulation: bool = False
    provision_workspace: bool = False
    drive_folder_url: str = Field(default="", max_length=500)
    draft_recipient_email: str = "vanhoai@gmail.com"


class ApproveGateRequest(BaseModel):
    actor: str = "founder"
    note: str = ""


class ChangeRequestInput(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=1000)
    estimated_hours: int = Field(default=2, ge=1, le=200)
    requested_by: str = "A10"


class UXUIProduceRequest(BaseModel):
    publish_doc: bool = False


class StagingBuildRequest(BaseModel):
    staging_url: str = Field(min_length=8, max_length=500)
    build_version: str = "v1.0-staging"
    theme: str = "astra-child-tkv"
    plugins: list[str] = Field(default_factory=lambda: ["litespeed-cache", "wpforms-lite", "seo-schema-lite"])
    redirect_301_count: int = Field(default=12, ge=0)
    notes: str = ""


class QARunRequest(BaseModel):
    actor: str = "A09"
    build_version: str = "v1.0-staging"
    checks_passed: list[str] = Field(default_factory=lambda: [
        "navigation_and_links_no_404",
        "contact_form_and_smtp_delivery",
        "responsive_375_768_1280",
        "single_h1_meta_canonical_schema",
        "mobile_cwv_lcp_cls_verified",
        "https_and_backup_ready",
    ])
    defects: list[QADefect] = Field(default_factory=list)


class HandoverRequest(BaseModel):
    actor: str = "A10"
    production_url: str = Field(min_length=8, max_length=500)
    publish_doc: bool = False


def _default_milestones() -> list[ProjectMilestone]:
    return [
        ProjectMilestone(code="M1", name="Customer Brief Approved", owner_agent="A10"),
        ProjectMilestone(code="M2", name="UX Research & IA Approved", owner_agent="A05"),
        ProjectMilestone(code="M3", name="UI Design Frozen", owner_agent="A06"),
        ProjectMilestone(code="M4", name="WordPress Staging Build Ready", owner_agent="A07"),
        ProjectMilestone(code="M5", name="Independent A09 QA Pass", owner_agent="A09"),
        ProjectMilestone(code="M6", name="Founder Production Deployment Approved", owner_agent="founder"),
        ProjectMilestone(code="M7", name="Production Handover & Care Active", owner_agent="A10"),
    ]


def _mark_milestone(proj: ProjectRecord, code: str, approval_id: str | None = None) -> None:
    now = utc_now_iso()
    for m in proj.milestones:
        if m.code == code:
            m.status = MilestoneStatus.DONE
            m.completed_at = now
            if approval_id:
                m.approval_id = approval_id
            break


class DeliveryService:
    def __init__(
        self,
        store: StateStore,
        orchestrator: OrchestratorEngine,
        workspace_creator: Callable[..., dict[str, Any]] | None = None,
        doc_creator: Callable[..., dict[str, str]] | None = None,
        draft_creator: Callable[..., dict[str, str]] | None = None,
    ) -> None:
        self.store = store
        self.orchestrator = orchestrator
        self.workspace_creator = workspace_creator or create_project_drive_workspace
        self.doc_creator = doc_creator or create_proposal_google_doc
        self.draft_creator = draft_creator or create_proposal_gmail_draft

    # --- WF05 Customer Onboarding ---
    def onboard_customer(self, req: OnboardRequest) -> dict[str, Any]:
        prop = self.store.get_proposal(req.proposal_id) if req.proposal_id else None
        if req.proposal_id and prop is None:
            raise NotFoundError(f"Proposal {req.proposal_id} not found")

        raw_cust_name = (req.customer_name or (prop.company_name if prop else "Unknown Customer")).strip()
        # Safety guardrail: auto-flag [MÔ PHỎNG] / [SIMULATION] names so test projects never pollute live commercial KPIs
        is_sim = bool(
            req.is_simulation
            or re.search(r"\[(?:mô\s*phỏng|mo\s*phong|simulation)\]", raw_cust_name, re.I)
        )

        digest = hashlib.sha256(req.contract_id.encode("utf-8")).hexdigest()[:10]
        prefix = "PRJ-SIM" if is_sim else "PRJ"
        project_id = f"{prefix}-{digest}"

        existing = self.store.get_project(project_id)
        if existing is not None:
            return {"deduplicated": True, "project": existing.model_dump()}

        cust_name = raw_cust_name
        if is_sim and "[SIMULATION]" not in cust_name and "[MÔ PHỎNG]" not in cust_name.upper():
            cust_name = f"[SIMULATION] {cust_name}"
        raw_domain = req.domain or (prop.domain if prop else "example.vn")
        try:
            domain = normalize_domain(raw_domain)
        except ValueError:
            domain = raw_domain.strip().lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").strip("/")
        pkg = prop.package_code.value if prop else req.package_code
        price = prop.total_vnd if prop else req.price_vnd
        audit_id = prop.audit_id if prop else None

        customer_id = f"{'CUST-SIM' if is_sim else 'CUST'}-{digest}"
        customer = CustomerRecord(
            id=customer_id,
            company_id=prop.company_id if prop else None,
            billing_name=cust_name,
            domain=domain,
            is_simulation=is_sim,
        )
        self.store.put_customer(customer)

        drive_id = ""
        drive_url = req.drive_folder_url.strip() if req.drive_folder_url else ""
        subfolders: dict[str, str] = {}
        brief_doc_url = f"/projects/{project_id}/docs/brief"
        draft_id: str | None = None
        workspace_mode = "crm_builtin"
        workspace_warnings: list[str] = []

        if req.provision_workspace:
            using_default_cli = (
                self.workspace_creator is create_project_drive_workspace
                and not is_workspace_cli_available()
            )
            if using_default_cli:
                workspace_mode = "crm_builtin"
                workspace_warnings.append(
                    "Máy chủ Cloud Run không gắn công cụ gdrive cục bộ — đã tự động tạo Kế hoạch Khởi động trực tiếp ngay trên CRM (xem, in PDF hoặc copy sang Google Docs)."
                )
            else:
                try:
                    folder_name = f"{project_id}_{domain.replace('.', '_')}"
                    ws = self.workspace_creator(folder_name=folder_name)
                    drive_id = ws["root_id"]
                    drive_url = ws["root_url"]
                    subfolders = ws["subfolders"]

                    brief_proj_stub = ProjectRecord(
                        id=project_id,
                        contract_id=req.contract_id,
                        customer_id=customer_id,
                        customer_name=cust_name,
                        domain=domain,
                        proposal_id=req.proposal_id,
                        audit_id=audit_id,
                        package_code=pkg,
                        price_vnd=price,
                        is_simulation=is_sim,
                        drive_folder_id=drive_id,
                        drive_folder_url=drive_url,
                        drive_subfolders=subfolders,
                        milestones=_default_milestones(),
                    )
                    brief_md = render_project_brief_markdown(brief_proj_stub)
                    brief_kwargs: dict[str, Any] = {
                        "title": f"BRIEF_{project_id}_{domain}",
                        "markdown_body": brief_md,
                        "folder_id": subfolders.get("01_Brief_and_Contract", drive_id),
                    }
                    if self.doc_creator is create_proposal_google_doc:
                        import tempfile
                        from pathlib import Path

                        with tempfile.TemporaryDirectory(prefix="tkv_brief_vis_") as tmp_dir:
                            vis_specs = build_project_brief_visual_specs(brief_proj_stub, Path(tmp_dir))
                            brief_kwargs["batch_ops"] = build_project_brief_gdocs_batch(brief_proj_stub)
                            if vis_specs:
                                brief_kwargs["images_after"] = vis_specs
                            doc = self.doc_creator(**brief_kwargs)
                    else:
                        doc = self.doc_creator(**brief_kwargs)
                    brief_doc_url = doc["doc_url"]
                    draft = self.draft_creator(
                        to_email=req.draft_recipient_email,
                        subject=f"[THIETKEVIP Onboarding Draft] Khoi dong du an {project_id} - {domain}",
                        markdown_body=(
                            f"**[BẢN NHÁP ONBOARDING – CHỜ FOUNDER DUYỆT]**\n\n"
                            f"Chào Quý khách hàng **{cust_name}**,\n\n"
                            f"THIETKEVIP đã khởi tạo không gian làm việc cho dự án **`{project_id}`** (`{pkg}`):\n"
                            f"- Thư mục dự án: {drive_url}\n"
                            f"- Tài liệu Project Brief: {brief_doc_url}\n\n"
                            f"Vui lòng rà soát Brief và phản hồi xác nhận để đội ngũ UX/UI bắt đầu triển khai.\n"
                        ),
                    )
                    draft_id = draft["draft_id"]
                    workspace_mode = "google_workspace"
                except (FileNotFoundError, OSError, RuntimeError) as exc:
                    workspace_mode = "crm_builtin"
                    workspace_warnings.append(
                        f"Không thể tự tạo thư mục Google Drive lúc này ({exc}) — đã tự động tạo Kế hoạch Khởi động trực tiếp ngay trên CRM."
                    )

        project = ProjectRecord(
            id=project_id,
            contract_id=req.contract_id,
            customer_id=customer_id,
            customer_name=cust_name,
            domain=domain,
            proposal_id=req.proposal_id,
            audit_id=audit_id,
            package_code=pkg,
            price_vnd=price,
            is_simulation=is_sim,
            stage=ProjectStage.ONBOARDING,
            drive_folder_id=drive_id,
            drive_folder_url=drive_url,
            drive_subfolders=subfolders,
            brief_doc_url=brief_doc_url,
            onboarding_draft_id=draft_id,
            milestones=_default_milestones(),
        )
        self.store.put_project(project)
        # Promote matching lead to WON only for real commercial projects (never for simulations)
        if not is_sim:
            for lead in self.store.all_leads():
                if lead.domain.lower() == domain.lower() and lead.status != LeadStatus.WON:
                    lead.status = LeadStatus.WON
                    lead.next_action = f"Đã chốt hợp đồng — theo dõi triển khai dự án {project_id}"
                    lead.updated_at = utc_now_iso()
                    lead.version += 1
                    self.store.put_lead(lead)
                    break
        self.store.append_event({
            "timestamp": project.created_at,
            "type": "project.onboarded",
            "severity": "info",
            "actor": "A10",
            "target_ref": project_id,
            "details": f"customer={cust_name}, pkg={pkg}, sim={is_sim}",
        })
        return {
            "deduplicated": False,
            "customer": customer.model_dump(),
            "project": project.model_dump(),
            "workspace_mode": workspace_mode,
            "workspace_warnings": workspace_warnings,
        }

    # --- WF06 Project Management ---
    def get_project(self, project_id: str) -> ProjectRecord:
        p = self.store.get_project(project_id)
        if p is None:
            raise NotFoundError(f"Project {project_id} not found")
        return p

    def approve_brief(self, project_id: str, req: ApproveGateRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        proj.brief_approved = True
        proj.stage = ProjectStage.UX
        _mark_milestone(proj, "M1")
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.brief_approved",
            "severity": "info",
            "actor": req.actor,
            "target_ref": project_id,
            "details": req.note or "Brief approved; unlocked WF07 UX/UI",
        })
        return proj

    def create_change_request(self, project_id: str, req: ChangeRequestInput) -> dict[str, Any]:
        proj = self.get_project(project_id)
        cost_vnd = req.estimated_hours * 500_000  # SERVICE_PACKAGES.md rate: 500k VND/hour
        cr_id = "CR-" + hashlib.sha256(f"{project_id}|{req.title}|{len(proj.change_requests)}".encode()).hexdigest()[:8]
        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=project_id,
                from_agent=AgentId.A10,
                to_agent=AgentId.A07,
                task_type="scope_change_request",
                priority=Priority.HIGH,
                input_reference=f"project://{project_id}/{cr_id}",
                expected_output="approved_scope_change",
                idempotency_key=f"wf06:cr:{project_id}:{cr_id}",
                requires_approval_action="scope_change",
                approval_impact=f"Yêu cầu bổ sung phạm vi '{req.title}' (+{req.estimated_hours} giờ · {cost_vnd:,} ₫) cho dự án {proj.domain}".replace(",", "."),
            )
        )
        cr = {
            "cr_id": cr_id,
            "title": req.title,
            "description": req.description,
            "estimated_hours": req.estimated_hours,
            "estimated_cost_vnd": cost_vnd,
            "approval_id": task.approval_id,
            "task_id": task.task_id,
            "status": "pending_approval",
            "created_at": utc_now_iso(),
        }
        proj.change_requests.append(cr)
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        return {"change_request": cr, "task": task.model_dump()}

    # --- WF07 UX/UI Production (A05 + A06) ---
    def produce_ux_ui(self, project_id: str, req: UXUIProduceRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.brief_approved:
            raise StateConflictError(f"Project {project_id} cannot start WF07 UX/UI before brief_approved=true")

        audit = self.store.get_audit(proj.audit_id) if proj.audit_id else None
        findings = audit.get("findings", []) if audit else []

        sitemap = [
            "Trang chủ (Hero định vị B2B + Năng lực + Sản phẩm chủ lực + Form báo giá nhanh)",
            "Giới thiệu năng lực & Nhà xưởng",
            "Danh mục Sản phẩm / Dịch vụ (bộ lọc theo ứng dụng)",
            "Chi tiết Sản phẩm / Dịch vụ (thông số kỹ thuật + CTA yêu cầu báo giá)",
            "Dự án đã triển khai / Case Study",
            "FAQ & Quy trình làm việc",
            "Liên hệ & Yêu cầu báo giá (Form + Hotline + Zalo)",
        ]
        design_tokens = {
            "colors": {"primary": "#0F3D6E", "accent": "#D97706", "bg": "#FFFFFF", "surface": "#F8FAFC", "text": "#0F172A"},
            "wcag_contrast_target": ">= 4.5:1 (AA)",
            "typography": {"font_family": "Inter / Be Vietnam Pro (local WOFF2, font-display: swap)", "h1_desktop": "40px", "h1_mobile": "28px", "body": "16px"},
            "breakpoints": ["375px", "768px", "1280px"],
            "lcp_guardrails": ["Hero WebP <= 120KB", "fetchpriority=high, no lazy-load above fold", "Explicit width/height to enforce CLS <= 0.1"],
        }
        ux_ui_pkg = {
            "sitemap": sitemap,
            "user_flow_mermaid": "flowchart LR\n  A[Google/Referral] --> B[Trang chủ/Dịch vụ]\n  B --> C[Xem thông số & Dự án]\n  C --> D[Điền form báo giá / Gọi Hotline]\n  D --> E[CRM Lead + Phản hồi trong 2h]",
            "addressed_audit_findings": [f.get("id") for f in findings[:6]],
            "design_tokens": design_tokens,
            "open_questions": [
                "Xác nhận bộ ảnh thực tế nhà xưởng/sản phẩm độ phân giải cao từ khách hàng.",
                "Xác nhận người nhận email thông báo từ biểu mẫu báo giá.",
            ],
            "assumptions": ["Chưa thực hiện phỏng vấn người mua cuối của khách; persona dựa trên mẫu B2B tiêu chuẩn và cần xác nhận ở buổi Kick-off."],
        }
        proj.ux_ui_package = ux_ui_pkg
        proj.stage = ProjectStage.UI
        if not proj.ux_ui_doc_url:
            proj.ux_ui_doc_url = f"/projects/{proj.id}/docs/ux-ui"

        if req.publish_doc and proj.drive_subfolders.get("03_UX_UI_Design") and (
            self.doc_creator is not create_proposal_google_doc or is_workspace_cli_available()
        ):
            ux_md = render_ux_ui_spec_markdown(proj)
            doc_kwargs: dict[str, Any] = {
                "title": f"UX_UI_SPEC_{proj.id}_{proj.domain}",
                "markdown_body": ux_md,
                "folder_id": proj.drive_subfolders["03_UX_UI_Design"],
            }
            try:
                if self.doc_creator is create_proposal_google_doc:
                    import tempfile
                    from pathlib import Path

                    with tempfile.TemporaryDirectory(prefix="tkv_ux_vis_") as tmp_dir:
                        vis_specs = build_ux_ui_spec_visual_specs(proj, Path(tmp_dir))
                        doc_kwargs["batch_ops"] = build_ux_ui_spec_gdocs_batch(proj)
                        if vis_specs:
                            doc_kwargs["images_after"] = vis_specs
                        doc = self.doc_creator(**doc_kwargs)
                else:
                    doc = self.doc_creator(**doc_kwargs)
                proj.ux_ui_doc_url = doc["doc_url"]
            except (FileNotFoundError, OSError, RuntimeError):
                proj.ux_ui_doc_url = f"/projects/{proj.id}/docs/ux-ui"

        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.ux_ui_produced",
            "severity": "info",
            "actor": "A06",
            "target_ref": project_id,
            "details": f"sitemap_pages={len(sitemap)}, doc={proj.ux_ui_doc_url or 'firestore'}",
        })
        return proj

    def freeze_design(self, project_id: str, req: ApproveGateRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.ux_ui_package:
            raise StateConflictError(f"Project {project_id} has no UX/UI package to freeze")
        proj.design_frozen = True
        proj.stage = ProjectStage.DEV
        _mark_milestone(proj, "M2")
        _mark_milestone(proj, "M3")
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.design_frozen",
            "severity": "info",
            "actor": req.actor,
            "target_ref": project_id,
            "details": req.note or "Customer/Founder approved UI design; unlocked WF08 WordPress Staging",
        })
        return proj

    # --- WF08 WordPress Staging Development (A07) ---
    def record_staging_build(self, project_id: str, req: StagingBuildRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.design_frozen:
            raise StateConflictError(f"Project {project_id} cannot start WF08 WordPress Dev before design_frozen=true")
        if f"https://{proj.domain}" == req.staging_url.rstrip("/"):
            raise PermissionDeniedError("A07 is forbidden from deploying directly to live production URL; must use staging")

        proj.staging_url = req.staging_url
        proj.staging_ready = True
        proj.qa_passed = False
        proj.stage = ProjectStage.QA
        proj.wp_build_manifest = {
            "build_version": req.build_version,
            "staging_url": req.staging_url,
            "theme": req.theme,
            "plugins": req.plugins,
            "redirect_301_count": req.redirect_301_count,
            "hardening": ["DISALLOW_FILE_EDIT=true", "HTTPS enforced", "Explicit img width/height (CLS fix)", "Meta viewport enabled"],
            "notes": req.notes,
            "built_at": utc_now_iso(),
        }
        _mark_milestone(proj, "M4")
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.staging_ready",
            "severity": "info",
            "actor": "A07",
            "target_ref": project_id,
            "details": f"version={req.build_version}, staging={req.staging_url}",
        })
        return proj

    # --- WF09 Independent QA & Release Gate (A09) ---
    def run_qa(self, project_id: str, req: QARunRequest) -> dict[str, Any]:
        if req.actor.strip() != "A09":
            raise PermissionDeniedError("Only independent QA Agent 'A09' can certify WF09 QA reports (A07 cannot self-approve)")
        proj = self.get_project(project_id)
        if not proj.staging_ready:
            raise StateConflictError(f"Project {project_id} staging build is not ready for QA")

        open_blockers = [d for d in req.defects if d.severity in ("critical", "high") and d.status == "open"]
        passed = len(open_blockers) == 0
        recommendation = "pass" if passed else "fail"

        qa_id = f"QA-{len(proj.qa_reports) + 1:02d}-{proj.id[-6:]}"
        approval_id: str | None = None

        if passed:
            proj.qa_passed = True
            proj.stage = ProjectStage.REVIEW
            _mark_milestone(proj, "M5")
            # Automatically create hard Founder Approval Gate for Production Deployment (MP §9)
            task, _ = self.orchestrator.create_task(
                TaskCreateRequest(
                    project_id=project_id,
                    from_agent=AgentId.A09,
                    to_agent=AgentId.A07,
                    task_type="wordpress_production_deploy",
                    priority=Priority.CRITICAL,
                    input_reference=proj.staging_url,
                    expected_output=f"live_production:{proj.domain}",
                    acceptance_criteria=["qa_a09_pass", "pre_deploy_backup_verified", "founder_approved"],
                    idempotency_key=f"wf09:prod_deploy:{project_id}:{req.build_version}",
                    requires_approval_action="prod_deploy",
                    approval_impact=f"Phê duyệt phát hành website chính thức ({req.build_version}) cho {proj.customer_name} ({proj.domain})",
                )
            )
            approval_id = task.approval_id
            proj.prod_deploy_approval_id = approval_id
            proj.prod_deploy_task_id = task.task_id
        else:
            proj.qa_passed = False
            proj.stage = ProjectStage.DEV  # bounce back to A07

        qa_rec = QAReportRecord(
            id=qa_id,
            project_id=project_id,
            build_version=req.build_version,
            staging_url=proj.staging_url,
            tested_by="A09",
            checks_passed=req.checks_passed,
            defects=req.defects,
            release_recommendation=recommendation,
            prod_deploy_approval_id=approval_id,
        )
        proj.qa_reports.append(qa_rec)
        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": f"project.qa_{recommendation}",
            "severity": "info" if passed else "high",
            "actor": "A09",
            "target_ref": project_id,
            "details": f"qa={qa_id}, open_blockers={len(open_blockers)}, approval={approval_id}",
        })
        return {"qa_report": qa_rec.model_dump(), "project": proj.model_dump()}

    # --- Production Handover (strictly gated by Founder 'prod_deploy' approval) ---
    def complete_handover(self, project_id: str, req: HandoverRequest) -> ProjectRecord:
        proj = self.get_project(project_id)
        if not proj.qa_passed or not proj.prod_deploy_approval_id:
            raise StateConflictError(f"Project {project_id} has not passed independent A09 QA")

        apr = self.store.get_approval(proj.prod_deploy_approval_id)
        if apr is None or apr.status != ApprovalStatus.APPROVED:
            raise PermissionDeniedError(
                f"Production deployment blocked: Founder must approve {proj.prod_deploy_approval_id} first (MP §9)"
            )

        proj.production_approved = True
        proj.stage = ProjectStage.MAINTENANCE
        proj.wp_build_manifest = {**dict(proj.wp_build_manifest or {}), "production_url": req.production_url}
        _mark_milestone(proj, "M6", approval_id=apr.approval_id)
        _mark_milestone(proj, "M7")
        if not proj.handover_doc_url:
            proj.handover_doc_url = f"/projects/{proj.id}/docs/handover"

        if req.publish_doc and proj.drive_subfolders.get("05_QA_and_Handover") and (
            self.doc_creator is not create_proposal_google_doc or is_workspace_cli_available()
        ):
            handover_md = render_handover_markdown(proj, req.production_url, approval=apr)
            doc_kwargs: dict[str, Any] = {
                "title": f"HANDOVER_{proj.id}_{proj.domain}",
                "markdown_body": handover_md,
                "folder_id": proj.drive_subfolders["05_QA_and_Handover"],
            }
            try:
                if self.doc_creator is create_proposal_google_doc:
                    import tempfile
                    from pathlib import Path

                    with tempfile.TemporaryDirectory(prefix="tkv_ho_vis_") as tmp_dir:
                        vis_specs = build_handover_visual_specs(proj, Path(tmp_dir), approval=apr)
                        doc_kwargs["batch_ops"] = build_handover_gdocs_batch(proj, req.production_url, approval=apr)
                        if vis_specs:
                            doc_kwargs["images_after"] = vis_specs
                        doc = self.doc_creator(**doc_kwargs)
                else:
                    doc = self.doc_creator(**doc_kwargs)
                proj.handover_doc_url = doc["doc_url"]
            except (FileNotFoundError, OSError, RuntimeError):
                proj.handover_doc_url = f"/projects/{proj.id}/docs/handover"

        proj.updated_at = utc_now_iso()
        proj.version += 1
        self.store.put_project(proj)
        self.store.append_event({
            "timestamp": proj.updated_at,
            "type": "project.handed_over",
            "severity": "info",
            "actor": req.actor,
            "target_ref": project_id,
            "details": f"prod={req.production_url}, approval={apr.approval_id}",
        })
        return proj
