"""Full End-to-End Customer Project Simulation (Master Plan §1, §4, §23, §25).

Executes WF05 -> WF06 -> WF07 -> WF08 -> WF09 (fail + retest pass + Approval Gate) -> Handover -> WF10
against LIVE Firestore Native ('thietkevip'), Google Drive/Docs, Gmail (draft-only), and real HTTP/SSL probes.
Clearly marked is_simulation=True ('[SIMULATION]') so live commercial revenue remains honestly 0 VND (MP §28).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.delivery_service import (
    ApproveGateRequest,
    ChangeRequestInput,
    DeliveryService,
    HandoverRequest,
    OnboardRequest,
    QADefect,
    QARunRequest,
    StagingBuildRequest,
    UXUIProduceRequest,
)
from app.engine import OrchestratorEngine
from app.maintenance_service import MaintenanceCheckRequest, MaintenanceService
from app.models import ApprovalDecisionRequest, ApprovalStatus
from app.store import FirestoreStore

PROJECT = "thietkevip"
PROPOSAL_ID = "PROP-34bc41225e04"
CONTRACT_ID = "CTR-SIM-COKHITANTAI-2026-12-22"


def main() -> None:
    store = FirestoreStore(project=PROJECT)
    engine = OrchestratorEngine(store)
    delivery = DeliveryService(store=store, orchestrator=engine)
    maintenance = MaintenanceService(store=store)

    # 1. WF05: Onboard [SIMULATION] project with real 5-folder Drive workspace + Brief Doc + Onboarding Gmail Draft
    onb = delivery.onboard_customer(
        OnboardRequest(
            contract_id=CONTRACT_ID,
            proposal_id=PROPOSAL_ID,
            is_simulation=True,
            provision_workspace=True,
            draft_recipient_email="vanhoai@gmail.com",
        )
    )
    proj_id = onb["project"]["id"]

    # 2. WF06: Approve Brief (M1) + test Scope Change Request Approval Gate
    delivery.approve_brief(proj_id, ApproveGateRequest(actor="founder", note="[SIMULATION] Approved Customer Brief"))
    cr = delivery.create_change_request(
        proj_id,
        ChangeRequestInput(
            title="[SIMULATION] Bổ sung bộ lọc thông số máy theo công suất",
            description="Kiểm thử quy trình Change Request (WF06) tạo Approval Gate scope_change",
            estimated_hours=3,
        ),
    )
    # Founder decides CR in simulation (reject so base scope stays intact, proving immutable decision trail)
    engine.decide_approval(
        cr["change_request"]["approval_id"],
        ApprovalDecisionRequest(actor="founder", decision=ApprovalStatus.REJECTED, note="[SIMULATION] Defer to Phase 2 to keep base RDS-1 timeline"),
    )

    # 3. WF07: UX/UI Production (publishes real UX/UI Spec Doc to 03_UX_UI_Design/) + Design Freeze (M2, M3)
    ux_proj = delivery.produce_ux_ui(proj_id, UXUIProduceRequest(publish_doc=True))
    delivery.freeze_design(proj_id, ApproveGateRequest(actor="founder", note="[SIMULATION] Customer & Founder froze UI design v1"))

    # 4. WF08: WordPress Staging Build v1.0-staging (M4)
    delivery.record_staging_build(
        proj_id,
        StagingBuildRequest(
            staging_url="https://staging-sim.cokhitantai.thietkevip.com",
            build_version="v1.0-staging",
            theme="astra-child-tkv",
            plugins=["litespeed-cache", "wpforms-lite", "seo-schema-lite"],
            redirect_301_count=18,
            notes="Applied 06_WEBSITE_PRODUCTION/wp-starter-theme hardening (viewport, hero fetchpriority, explicit img dimensions).",
        ),
    )

    # 5. WF09 Round 1: Independent A09 QA catches a High defect -> FAIL -> bounces back to dev
    qa1 = delivery.run_qa(
        proj_id,
        QARunRequest(
            actor="A09",
            build_version="v1.0-staging",
            defects=[
                QADefect(
                    id="DEF-SIM-001",
                    severity="high",
                    title="Banner máy công nghiệp trang sản phẩm thiếu width/height gây CLS 0.28 trên 375px",
                    steps_to_reproduce="Mở trang danh mục trên viewport 375px và đo PSI Mobile",
                    evidence="Simulated QA catch matching original CLS root cause",
                    status="open",
                )
            ],
        ),
    )
    assert qa1["qa_report"]["release_recommendation"] == "fail"

    # A07 fixes -> pushes v1.1-staging -> A09 retests independently -> PASS -> auto-creates hard 'prod_deploy' Approval Gate
    delivery.record_staging_build(
        proj_id,
        StagingBuildRequest(
            staging_url="https://staging-sim.cokhitantai.thietkevip.com",
            build_version="v1.1-staging",
            theme="astra-child-tkv",
            plugins=["litespeed-cache", "wpforms-lite", "seo-schema-lite"],
            redirect_301_count=18,
            notes="Fixed DEF-SIM-001: added explicit width/height and aspect-ratio on product banner.",
        ),
    )
    qa2 = delivery.run_qa(
        proj_id,
        QARunRequest(
            actor="A09",
            build_version="v1.1-staging",
            defects=[
                QADefect(
                    id="DEF-SIM-001",
                    severity="high",
                    title="Banner máy công nghiệp trang sản phẩm thiếu width/height gây CLS 0.28 trên 375px",
                    steps_to_reproduce="Retest trên viewport 375px",
                    evidence="Verified fix: explicit dimensions present, CLS <= 0.05",
                    status="verified",
                )
            ],
        ),
    )
    assert qa2["qa_report"]["release_recommendation"] == "pass"
    prod_apr_id = qa2["qa_report"]["prod_deploy_approval_id"]

    # 6. Founder authorizes [SIMULATION] production deployment gate -> Handover (M6, M7) + Handover Doc in 05_QA_and_Handover/
    engine.decide_approval(
        prod_apr_id,
        ApprovalDecisionRequest(actor="founder", decision=ApprovalStatus.APPROVED, note="[SIMULATION] Approved for E2E handover test"),
    )
    final_proj = delivery.complete_handover(
        proj_id,
        HandoverRequest(
            actor="A10",
            production_url="https://cokhitantai.com/",
            publish_doc=True,
        ),
    )

    # 7. WF10: Run REAL LIVE Maintenance Health Checks (HTTP + real TLS SSL expiry + form) on thietkevip.com & cokhitantai.com
    m_tkv = maintenance.run_check(MaintenanceCheckRequest(project_id="PRJ-000-INTERNAL", url="https://thietkevip.com/"))
    m_sim = maintenance.run_check(MaintenanceCheckRequest(project_id=proj_id, url="https://cokhitantai.com/"))

    print(
        json.dumps(
            {
                "project_id": final_proj.id,
                "customer_name": final_proj.customer_name,
                "is_simulation": final_proj.is_simulation,
                "stage": final_proj.stage.value,
                "milestones_done": f"{sum(1 for m in final_proj.milestones if m.status.value == 'done')}/{len(final_proj.milestones)}",
                "drive_folder_url": final_proj.drive_folder_url,
                "brief_doc_url": final_proj.brief_doc_url,
                "ux_ui_doc_url": final_proj.ux_ui_doc_url,
                "handover_doc_url": final_proj.handover_doc_url,
                "onboarding_draft_id": final_proj.onboarding_draft_id,
                "qa_rounds": [
                    {"id": q.id, "build": q.build_version, "rec": q.release_recommendation}
                    for q in final_proj.qa_reports
                ],
                "prod_deploy_approval_id": prod_apr_id,
                "wf10_live_checks": [
                    {
                        "id": m_tkv.id,
                        "url": m_tkv.url,
                        "http": m_tkv.http_status,
                        "latency_ms": m_tkv.latency_ms,
                        "ssl_days": m_tkv.ssl_days_remaining,
                        "form_ok": m_tkv.form_ok,
                        "status": m_tkv.status,
                    },
                    {
                        "id": m_sim.id,
                        "url": m_sim.url,
                        "http": m_sim.http_status,
                        "latency_ms": m_sim.latency_ms,
                        "ssl_days": m_sim.ssl_days_remaining,
                        "form_ok": m_sim.form_ok,
                        "status": m_sim.status,
                    },
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
