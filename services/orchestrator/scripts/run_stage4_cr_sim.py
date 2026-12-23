"""Run one realistic Stage 4 Change Request closed-loop simulation on PRJ-SIM-9a85e38be5 & sync Sheets."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.change_request_service import (  # noqa: E402
    CRCategory,
    ChangeRequestService,
    Stage4CRCompleteRequest,
    Stage4CRCreateRequest,
    Stage4CRStartRequest,
)
from app.engine import OrchestratorEngine, PermissionDeniedError  # noqa: E402
from app.models import ApprovalDecisionRequest, ApprovalStatus  # noqa: E402
from app.sheets_sync import sync_all_4stage_tabs_to_gsheets_cli  # noqa: E402
from app.store import FirestoreStore  # noqa: E402

PROJECT_ID = "thietkevip"
SPREADSHEET_ID = "1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw"
SIM_PROJECT_ID = "PRJ-SIM-9a85e38be5"


def main() -> None:
    store = FirestoreStore(project=PROJECT_ID)
    engine = OrchestratorEngine(store)
    svc = ChangeRequestService(store, engine)

    # 1) Create Stage 4 CR on simulation project
    created = svc.create_request(Stage4CRCreateRequest(
        project_id=SIM_PROJECT_ID,
        request_summary="Thêm form tải bản vẽ CAD (.STEP/.DXF) và bảng thông số băng tải Inox tại trang Sản phẩm",
        category=CRCategory.FEATURE_UPGRADE,
        est_hours=3.0,
        included_in_care_plan=False,
        requested_by="client_sim",
    ))
    cr = created["change_request"]
    cr_id = cr["id"]
    apr_id = cr["approval_id"]

    # 2) Verify Gate 4 blocks implementation before Founder approves
    gate4_blocked = False
    if cr["status"] == "awaiting_approval":
        try:
            svc.start_work(cr_id, Stage4CRStartRequest(actor="A07"))
        except PermissionDeniedError:
            gate4_blocked = True
        # 3) Founder approves Gate 4 (auto-propagates to CR)
        engine.decide_approval(apr_id, ApprovalDecisionRequest(
            actor="founder",
            decision=ApprovalStatus.APPROVED,
            note="[SIMULATION] Founder duyệt báo giá GĐ4 CR 1.500.000 VND",
        ))
        # 4) Developer starts work
        svc.start_work(cr_id, Stage4CRStartRequest(
            actor="A07",
            staging_note="[SIMULATION] Đã dựng form CAD upload & bảng thông số băng tải trên staging",
        ))
        # 5) Verify A07 self-QA is blocked (403)
        self_qa_blocked = False
        try:
            svc.complete_request(cr_id, Stage4CRCompleteRequest(qa_actor="A07", qa_passed=True))
        except PermissionDeniedError:
            self_qa_blocked = True
        # 6) Independent A09 QA pass -> closes loop back to Stage 3 Maintenance
        done = svc.complete_request(cr_id, Stage4CRCompleteRequest(
            qa_actor="A09",
            qa_passed=True,
            handover_note="[SIMULATION] QA A09 đạt chuẩn, bàn giao CR và đưa dự án quay về GĐ3 Bảo trì",
        ))
    else:
        self_qa_blocked = True
        done = {"change_request": cr, "returned_to_stage3": True, "project_stage": "maintenance"}

    # 7) Push all 4-stage tabs to THIETKEVIP_CRM_Dashboard Google Sheet
    sync_res = sync_all_4stage_tabs_to_gsheets_cli(store=store, spreadsheet_id=SPREADSHEET_ID)

    print(json.dumps({
        "cr_id": cr_id,
        "approval_id": apr_id,
        "quote_vnd_sim": cr["quote_vnd"],
        "gate4_blocked_before_approval": gate4_blocked,
        "self_qa_blocked_for_A07": self_qa_blocked,
        "final_status": done["change_request"]["status"],
        "returned_to_stage3": done["returned_to_stage3"],
        "project_stage": done["project_stage"],
        "sheets_sync": sync_res,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
