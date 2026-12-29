"""A04 Business Strategy & WF04 Sales Proposal Generator (04_AUTOMATION/WF04_SALES_PROPOSAL.md).

Strict guardrails:
- Proposal can ONLY be generated from an audit_report with status == 'approved' (A09 QA or Founder).
- Deterministic pricing aligned with 01_BUSINESS_STRATEGY/SERVICE_PACKAGES.md §4.
- Includes all 10 mandatory service boundaries (Master Plan §3.2) and zero fabricated claims.
- Always creates a hard Founder Approval Gate ('final_quote') before any external send.
"""
from __future__ import annotations

import hashlib
import tempfile
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field

from .engine import NotFoundError, OrchestratorEngine, PermissionDeniedError, StateConflictError
from .models import AgentId, Priority, TaskCreateRequest, utc_now_iso
from .proposal_templates import build_proposal_gdocs_batch, build_proposal_visual_specs
from .store import StateStore
from .workspace_bridge import publish_workspace_artifacts

APPROVERS_ALLOWED_FOR_AUDIT = frozenset({"founder", "A09"})


class PackageCode(str, Enum):
    AUD_1 = "AUD-1"
    AUD_2 = "AUD-2"
    RDS_1 = "RDS-1"
    RDS_2 = "RDS-2"


PACKAGE_CATALOG: dict[PackageCode, dict[str, Any]] = {
    PackageCode.AUD_1: {
        "name": "Website Audit Express",
        "base_vnd": 1_500_000,
        "included_templates": 5,
        "included_migrated_posts": 0,
        "timeline_days": "3–5 ngày làm việc",
        "summary": "Audit kỹ thuật, di động, tốc độ (PSI đo thật), SEO on-page và chuyển đổi tối đa 5 trang + 30 phút trao đổi.",
    },
    PackageCode.AUD_2: {
        "name": "Website Audit Business",
        "base_vnd": 3_000_000,
        "included_templates": 15,
        "included_migrated_posts": 0,
        "timeline_days": "5–7 ngày làm việc",
        "summary": "Audit đến 15 trang + phân tích 3 đối thủ cùng ngành, hành trình khách hàng và backlog ưu tiên triển khai.",
    },
    PackageCode.RDS_1: {
        "name": "Website Redesign Business (UX/UI + WordPress)",
        "base_vnd": 15_000_000,
        "included_templates": 10,
        "included_migrated_posts": 20,
        "timeline_days": "3–5 tuần làm việc",
        "summary": "Audit + Sitemap + Wireframe + UI Figma + lập trình WordPress chuẩn Core Web Vitals, redirect 301 và bàn giao.",
    },
    PackageCode.RDS_2: {
        "name": "Website Redesign Growth (UX Research + WordPress mở rộng)",
        "base_vnd": 28_000_000,
        "included_templates": 15,
        "included_migrated_posts": 40,
        "timeline_days": "5–7 tuần làm việc",
        "summary": "Toàn bộ gói RDS-1 + nghiên cứu UX chuyên sâu, đa ngôn ngữ tùy chọn, landing page chiến dịch và đo lường GA4/GTM.",
    },
}

EXTRA_TEMPLATE_VND = 1_200_000
EXTRA_MIGRATED_POST_VND = 50_000
CARE_BUSINESS_MONTHLY_VND = 1_000_000


class AuditApproveRequest(BaseModel):
    actor: str
    note: str = ""


class ProposalLineItem(BaseModel):
    code: str
    description: str
    quantity: int = 1
    unit_vnd: int
    subtotal_vnd: int


class ProposalGenerateRequest(BaseModel):
    audit_id: str = Field(min_length=4, max_length=100)
    lead_id: str | None = None
    package_code: PackageCode | None = None
    extra_templates: int = Field(default=0, ge=0, le=30)
    extra_migrated_posts: int = Field(default=0, ge=0, le=500)
    include_care_option: bool = True
    version: int = Field(default=1, ge=1, le=20)
    publish_workspace: bool = False
    draft_recipient_email: str = "vanhoai@gmail.com"


class ProposalRecord(BaseModel):
    id: str
    lead_id: str | None = None
    company_id: str | None = None
    company_name: str
    domain: str
    audit_id: str
    package_code: PackageCode
    package_name: str
    line_items: list[ProposalLineItem]
    total_vnd: int
    optional_care_monthly_vnd: int | None = None
    recommended_entry_offer: str
    top_findings_referenced: list[str]
    doc_id: str | None = None
    doc_url: str = ""
    email_draft_id: str | None = None
    email_draft_to: str | None = None
    approval_id: str
    task_id: str
    proposal_markdown: str
    email_markdown: str
    status: str = "needs_review"
    version: int = 1
    created_by: str = "A04"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


def fmt_vnd(amount: int) -> str:
    return f"{amount:,} ₫".replace(",", ".")


def recommend_package_from_audit(audit: dict[str, Any]) -> PackageCode:
    findings = audit.get("findings", [])
    high_or_crit = sum(1 for f in findings if f.get("severity") in ("high", "critical"))
    if high_or_crit >= 2 or len(findings) >= 6:
        return PackageCode.RDS_1
    if high_or_crit >= 1 or len(findings) >= 3:
        return PackageCode.AUD_2
    return PackageCode.AUD_1


def calculate_pricing(
    package_code: PackageCode,
    extra_templates: int = 0,
    extra_migrated_posts: int = 0,
) -> tuple[list[ProposalLineItem], int]:
    pkg = PACKAGE_CATALOG[package_code]
    items = [
        ProposalLineItem(
            code=package_code.value,
            description=f"{pkg['name']} (bao gồm ≤{pkg['included_templates']} template"
            + (f", chuyển đổi ≤{pkg['included_migrated_posts']} bài viết" if pkg["included_migrated_posts"] else "")
            + ")",
            quantity=1,
            unit_vnd=pkg["base_vnd"],
            subtotal_vnd=pkg["base_vnd"],
        )
    ]
    if extra_templates > 0:
        items.append(
            ProposalLineItem(
                code="ADD-TPL",
                description="Template trang bổ sung ngoài gói tiêu chuẩn",
                quantity=extra_templates,
                unit_vnd=EXTRA_TEMPLATE_VND,
                subtotal_vnd=extra_templates * EXTRA_TEMPLATE_VND,
            )
        )
    if extra_migrated_posts > 0:
        items.append(
            ProposalLineItem(
                code="ADD-MIG",
                description="Chuyển đổi (migrate) bài viết/sản phẩm bổ sung",
                quantity=extra_migrated_posts,
                unit_vnd=EXTRA_MIGRATED_POST_VND,
                subtotal_vnd=extra_migrated_posts * EXTRA_MIGRATED_POST_VND,
            )
        )
    total = sum(x.subtotal_vnd for x in items)
    return items, total


def render_proposal_markdown(
    company_name: str,
    domain: str,
    audit: dict[str, Any],
    package_code: PackageCode,
    line_items: list[ProposalLineItem],
    total_vnd: int,
    include_care_option: bool,
    version: int,
) -> str:
    pkg = PACKAGE_CATALOG[package_code]
    findings = audit.get("findings", [])
    sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    top_findings = sorted(findings, key=lambda x: sev_order.get(x.get("severity", "low"), 9))[:6]

    psi = audit.get("psi", {})
    if psi and not psi.get("skipped") and psi.get("scores"):
        sc = psi["scores"]
        psi_line = (
            f"Mobile Performance **{sc.get('performance', 'n/a')}**, Accessibility **{sc.get('accessibility', 'n/a')}**, "
            f"Best Practices **{sc.get('best-practices', 'n/a')}**, SEO **{sc.get('seo', 'n/a')}** ({psi.get('metricsText', '')})"
        )
    else:
        psi_line = "Chưa đo PageSpeed Insights cho báo cáo này (không ước đoán điểm hiệu năng)."

    finding_rows = "\n".join(
        f"| {f.get('id')} | {f.get('severity')} | {str(f.get('issue', '')).replace('|', '/')} | "
        f"{str(f.get('evidence', '')).replace('|', '/').replace('<', '‹').replace('>', '›')} | {str(f.get('recommendation', '')).replace('|', '/')} |"
        for f in top_findings
    ) or "| — | — | Không có lỗi kỹ thuật tự động | — | Tiếp tục kiểm tra UX thủ công |"

    price_rows = "\n".join(
        f"| {it.code} | {it.description} | {it.quantity} | {fmt_vnd(it.unit_vnd)} | {fmt_vnd(it.subtotal_vnd)} |"
        for it in line_items
    )

    care_line = (
        f"- **Tùy chọn Website Care Business:** {fmt_vnd(CARE_BUSINESS_MONTHLY_VND)}/tháng "
        "(sao lưu định kỳ, cập nhật an toàn trên staging trước, giám sát uptime/SSL/form, báo cáo tháng)."
        if include_care_option
        else "- Chưa bao gồm gói chăm sóc định kỳ hàng tháng (có thể bổ sung sau bàn giao)."
    )

    return f"""# Đề xuất Giải pháp Nâng cấp & Thiết kế lại Website – {company_name}

**Đơn vị đề xuất:** THIETKEVIP AI AGENCY (`https://thietkevip.com`)  
**Khách hàng:** {company_name} (`https://{domain}`)  
**Phiên bản đề xuất:** v{version} · **Ngày lập:** {utc_now_iso()[:10]}  
**Nguồn dữ liệu kiểm chứng:** Audit ID `{audit.get('audit_id')}` (Phạm vi: `{audit.get('scope', 'single_page')}`, trạng thái `approved`)  
**Trạng thái báo giá:** Bản nháp đề xuất chờ Founder THIETKEVIP phê duyệt chính thức trước khi gửi khách hàng.

## 1. Tóm tắt hiện trạng website (dựa trên bằng chứng đo thực tế)

- **URL đã kiểm tra:** `{audit.get('final_url', f'https://{domain}')}` (HTTP `{audit.get('http_status', 'n/a')}`)
- **Chỉ số PageSpeed Insights (đo thật):** {psi_line}
- **Tổng số phát hiện kỹ thuật tự động:** {len(findings)} phát hiện (Điểm cơ hội cải thiện kỹ thuật: {audit.get('opportunity_score', 0)}/30).

| Mã | Mức độ | Vấn đề đo được | Bằng chứng thực tế | Khuyến nghị cải thiện |
|---|---|---|---|---|
{finding_rows}

## 2. Gói giải pháp đề xuất & Khung chi phí dự kiến

**Gói khuyến nghị chính:** **{package_code.value} – {pkg['name']}**  
{pkg['summary']}

- **Lộ trình gợi ý giảm rủi ro:** Khách hàng có thể bắt đầu bằng gói **AUD-2 (Website Audit Business – 3.000.000 ₫)** để đánh giá đầy đủ 15 trang + 3 đối thủ trước; **100% phí Audit sẽ được trừ vào hợp đồng Redesign** nếu triển khai trong vòng 30 ngày.

| Mã | Hạng mục | SL | Đơn giá | Thành tiền |
|---|---|---:|---:|---:|
{price_rows}
| **TỔNG** | **Tổng chi phí dự kiến (chưa VAT)** | — | — | **{fmt_vnd(total_vnd)}** |

{care_line}

## 3. Ranh giới dịch vụ & Điều khoản minh bạch (bắt buộc)

1. **Trang & template bao gồm:** Tối đa {pkg['included_templates']} template trang tiêu chuẩn (cộng thêm phần bổ sung nếu liệt kê ở bảng giá).
2. **Nội dung & chuyển đổi dữ liệu (migration):** Bao gồm chuyển đổi tối đa {pkg['included_migrated_posts']} bài viết/sản phẩm sẵn có; chưa bao gồm dịch vụ viết mới toàn bộ nội dung chuyên ngành hoặc chụp ảnh sản phẩm.
3. **Số vòng chỉnh sửa thiết kế:** Tối đa **2 vòng chỉnh sửa** trên bản thiết kế Figma trước khi đóng băng giao diện để lập trình.
4. **Tích hợp kỹ thuật:** Biểu mẫu yêu cầu báo giá, cấu hình SMTP gửi mail ổn định, nút gọi/Zalo và gắn công cụ đo lường GA4/GTM cơ bản; chưa bao gồm tích hợp ERP/CRM phức tạp.
5. **Phạm vi SEO:** Chuẩn hóa cấu trúc heading, meta, Schema JSON-LD, sitemap và bảng chuyển hướng **301 Redirect** giữ URL cũ. **THIETKEVIP không đưa ra cam kết vô căn cứ về thứ hạng từ khóa, lưu lượng truy cập hay doanh thu.**
6. **Hosting & Tên miền:** Khách hàng giữ toàn quyền sở hữu tên miền và hosting/VPS; THIETKEVIP hỗ trợ triển khai trên môi trường staging trước khi đưa lên production khi khách xác nhận.
7. **Tài liệu khách hàng cung cấp:** Logo gốc, bộ nhận diện thương hiệu (nếu có), thông tin pháp lý, danh mục sản phẩm/dịch vụ, hình ảnh thực tế và đầu mối duyệt nội dung.
8. **Tiến độ dự kiến:** {pkg['timeline_days']}, phụ thuộc tiến độ cung cấp tài liệu và phản hồi duyệt thiết kế của khách hàng.
9. **Bảo hành & Bảo trì:** Bảo hành lỗi kỹ thuật **3 tháng** sau bàn giao; thay đổi nội dung/cập nhật định kỳ áp dụng theo gói Website Care.
10. **Loại trừ & Yêu cầu phát sinh (Change Request):** Mọi tính năng hoặc số trang ngoài phạm vi đã ký được báo giá riêng theo đơn giá tham khảo **500.000 ₫/giờ** và chỉ thực hiện sau khi hai bên xác nhận bằng văn bản.

## 4. Bước tiếp theo đề xuất

1. Buổi trao đổi trực tuyến 20–30 phút để rà soát các phát hiện đo được và xác nhận mục tiêu kinh doanh của {company_name}.
2. Chốt phạm vi cuối cùng (bắt đầu bằng Audit chuyên sâu hoặc ký triển khai Redesign).
"""


def render_email_draft_markdown(
    company_name: str,
    domain: str,
    audit: dict[str, Any],
    package_code: PackageCode,
    total_vnd: int,
    prospect_contact: str,
) -> str:
    top_3 = sorted(
        audit.get("findings", []),
        key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(x.get("severity", "low"), 9),
    )[:3]
    bullets = "\n".join(
        f"- **{f.get('issue')}** ({f.get('severity')}): {f.get('evidence')} → {f.get('recommendation')}."
        for f in top_3
    ) or "- Đề xuất rà soát UX và luồng chuyển đổi trên di động."

    return f"""**[BẢN NHÁP CHỜ FOUNDER DUYỆT – KHÔNG GỬI TỰ ĐỘNG]**  
**Kênh liên hệ công khai của doanh nghiệp:** {prospect_contact or 'Chưa thu thập trên trang chủ – kiểm tra trang Liên hệ trước khi gửi'}  
**Tài liệu Đề xuất Google Docs:** {{{{PROPOSAL_DOC_URL}}}}

---

Kính gửi Anh/Chị phụ trách kinh doanh tại **{company_name}**,

Em đại diện cho **THIETKEVIP** (chuyên phân tích & thiết kế lại website theo mục tiêu kinh doanh cho doanh nghiệp B2B tại Việt Nam). Trong quá trình rà soát kỹ thuật công khai website **`https://{domain}`**, đội ngũ kỹ thuật của em ghi nhận một số điểm đang ảnh hưởng trực tiếp tới trải nghiệm khách hàng trên điện thoại:

{bullets}

Em đã tổng hợp chi tiết các chỉ số đo được cùng phương án khắc phục theo gói **{package_code.value}** (khung tham khảo **{fmt_vnd(total_vnd)}**, hoặc bắt đầu bằng gói Audit chuyên sâu 3 triệu được trừ 100% khi nâng cấp) trong tài liệu đính kèm tại đây: {{{{PROPOSAL_DOC_URL}}}}.

Nếu phù hợp, em xin phép đề xuất một cuộc gọi ngắn 20 phút trong tuần này để chia sẻ rõ hơn cách tối ưu các điểm trên — hoàn toàn không ràng buộc.

Trân trọng,  
**THIETKEVIP AI AGENCY**  
Website: https://thietkevip.com · Hotline/Zalo: 0908 253 547

*Ghi chú minh bạch: Email được gửi tới kênh liên hệ doanh nghiệp công khai trên website của Quý công ty. Nếu Anh/Chị không có nhu cầu nhận thông tin tương tự, vui lòng phản hồi "Từ chối" để chúng em gỡ khỏi danh sách ngay lập tức.*
"""


class ProposalService:
    def __init__(
        self,
        store: StateStore,
        orchestrator: OrchestratorEngine,
        workspace_publisher: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.store = store
        self.orchestrator = orchestrator
        self.workspace_publisher = workspace_publisher or publish_workspace_artifacts

    def approve_audit(self, audit_id: str, req: AuditApproveRequest) -> dict[str, Any]:
        actor = req.actor.strip()
        if actor not in APPROVERS_ALLOWED_FOR_AUDIT:
            raise PermissionDeniedError(
                f"Actor '{actor}' cannot approve audit reports; only A09 QA or Founder is authorized"
            )
        audit = self.store.get_audit(audit_id)
        if audit is None:
            raise NotFoundError(f"Audit report {audit_id} not found")
        audit["status"] = "approved"
        audit["reviewed_by"] = actor
        audit["review_note"] = req.note
        audit["reviewed_at"] = utc_now_iso()
        self.store.put_audit(audit_id, audit)
        self.store.append_event({
            "timestamp": audit["reviewed_at"],
            "type": "audit.approved",
            "severity": "info",
            "actor": actor,
            "target_ref": audit_id,
            "details": req.note or "Audit approved for WF04 proposal generation",
        })
        return audit

    def generate_proposal(self, req: ProposalGenerateRequest) -> dict[str, Any]:
        audit = self.store.get_audit(req.audit_id)
        if audit is None:
            raise NotFoundError(f"Audit report {req.audit_id} not found")

        # Hard prerequisite: audit must be approved by A09 or Founder (MP §20 & WF04)
        if audit.get("status") != "approved":
            raise StateConflictError(
                f"Audit {req.audit_id} has status='{audit.get('status')}'; must be 'approved' by A09 or Founder before generating a proposal"
            )

        idem = f"wf04:{req.audit_id}:v{req.version}"
        digest = hashlib.sha256(idem.encode("utf-8")).hexdigest()[:12]
        proposal_id = f"PROP-{digest}"

        existing = self.store.get_proposal(proposal_id)
        if existing is not None:
            return {"deduplicated": True, "proposal": existing.model_dump()}

        lead = self.store.get_lead(req.lead_id) if req.lead_id else None
        if lead is None:
            # Attempt lookup by latest_audit_id
            for cand in self.store.all_leads():
                if cand.latest_audit_id == req.audit_id:
                    lead = cand
                    break

        domain = lead.domain if lead else str(audit.get("final_url") or audit.get("url") or "unknown").replace("https://", "").replace("http://", "").split("/")[0]
        company_name = lead.company_name if lead else domain
        prospect_contact = lead.primary_contact if lead else ""

        pkg_code = req.package_code or recommend_package_from_audit(audit)
        line_items, total_vnd = calculate_pricing(
            package_code=pkg_code,
            extra_templates=req.extra_templates,
            extra_migrated_posts=req.extra_migrated_posts,
        )
        prop_md = render_proposal_markdown(
            company_name=company_name,
            domain=domain,
            audit=audit,
            package_code=pkg_code,
            line_items=line_items,
            total_vnd=total_vnd,
            include_care_option=req.include_care_option,
            version=req.version,
        )
        email_md = render_email_draft_markdown(
            company_name=company_name,
            domain=domain,
            audit=audit,
            package_code=pkg_code,
            total_vnd=total_vnd,
            prospect_contact=prospect_contact,
        )

        doc_id: str | None = None
        doc_url = ""
        draft_id: str | None = None
        draft_to: str | None = None
        if req.publish_workspace:
            pub_kwargs: dict[str, Any] = {
                "title": f"PROPOSAL_{domain}_v{req.version}",
                "proposal_markdown": prop_md,
                "email_to": req.draft_recipient_email,
                "email_subject": f"[THIETKEVIP Proposal Draft] De xuat nang cap website {domain} ({pkg_code.value})",
                "email_markdown": email_md,
            }
            if self.workspace_publisher is publish_workspace_artifacts:
                with tempfile.TemporaryDirectory(prefix="tkv_prop_vis_") as tmp_dir:
                    vis_specs = build_proposal_visual_specs(
                        audit=audit,
                        package_code=pkg_code.value,
                        pkg=PACKAGE_CATALOG[pkg_code],
                        line_items=line_items,
                        total_vnd=total_vnd,
                        include_care_option=req.include_care_option,
                        output_dir=Path(tmp_dir),
                        care_monthly_vnd=CARE_BUSINESS_MONTHLY_VND,
                    )
                    pub_kwargs["doc_batch_ops"] = build_proposal_gdocs_batch(
                        company_name=company_name,
                        domain=domain,
                        audit=audit,
                        package_code=pkg_code.value,
                        pkg=PACKAGE_CATALOG[pkg_code],
                        line_items=line_items,
                        total_vnd=total_vnd,
                        include_care_option=req.include_care_option,
                        version=req.version,
                        proposal_id=proposal_id,
                        status="needs_review",
                        care_monthly_vnd=CARE_BUSINESS_MONTHLY_VND,
                    )
                    if vis_specs:
                        pub_kwargs["doc_images_after"] = vis_specs
                    ws = self.workspace_publisher(**pub_kwargs)
            else:
                ws = self.workspace_publisher(**pub_kwargs)
            doc_id = ws.get("doc_id")
            doc_url = ws.get("doc_url", "")
            draft_id = ws.get("draft_id")
            draft_to = ws.get("draft_to")

        # Hard Founder Approval Gate (MP §9: final_quote requires Founder approval)
        task, _ = self.orchestrator.create_task(
            TaskCreateRequest(
                project_id=lead.id if lead else None,
                from_agent=AgentId.A04,
                to_agent=AgentId.A10,
                task_type="send_sales_proposal",
                priority=Priority.HIGH,
                input_reference=doc_url or f"firestore://proposals/{proposal_id}",
                expected_output="founder_approved_proposal_sent",
                acceptance_criteria=["founder_approved_pricing", "all_10_service_boundaries_present"],
                idempotency_key=idem,
                requires_approval_action="final_quote",
                approval_impact=f"Approve & send {pkg_code.value} proposal ({fmt_vnd(total_vnd)}) for {company_name} ({domain})",
            )
        )
        assert task.approval_id is not None

        proposal = ProposalRecord(
            id=proposal_id,
            lead_id=lead.id if lead else None,
            company_id=lead.company_id if lead else None,
            company_name=company_name,
            domain=domain,
            audit_id=req.audit_id,
            package_code=pkg_code,
            package_name=PACKAGE_CATALOG[pkg_code]["name"],
            line_items=line_items,
            total_vnd=total_vnd,
            optional_care_monthly_vnd=CARE_BUSINESS_MONTHLY_VND if req.include_care_option else None,
            recommended_entry_offer="AUD-2 (3.000.000 ₫ – trừ 100% khi ký Redesign trong 30 ngày)",
            top_findings_referenced=[str(f.get("id")) for f in audit.get("findings", [])[:6]],
            doc_id=doc_id,
            doc_url=doc_url,
            email_draft_id=draft_id,
            email_draft_to=draft_to,
            approval_id=task.approval_id,
            task_id=task.task_id,
            proposal_markdown=prop_md,
            email_markdown=email_md.replace("{{PROPOSAL_DOC_URL}}", doc_url or f"firestore://proposals/{proposal_id}"),
            version=req.version,
        )
        self.store.put_proposal(proposal)
        self.store.append_event({
            "timestamp": proposal.created_at,
            "type": "proposal.created",
            "severity": "high",
            "actor": "A04",
            "target_ref": proposal_id,
            "details": f"domain={domain}, pkg={pkg_code.value}, total_vnd={total_vnd}, approval={task.approval_id}",
        })
        return {"deduplicated": False, "proposal": proposal.model_dump(), "task": task.model_dump()}
