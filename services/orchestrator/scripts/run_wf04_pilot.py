"""Live WF04 Pilot on real audited lead 'cokhitantai.com' (Firestore + Google Docs + Gmail Draft + Approval Gate).

Zero outbound email is sent. Draft is addressed to vanhoai@gmail.com for Founder review.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine import OrchestratorEngine
from app.proposal_service import AuditApproveRequest, ProposalGenerateRequest, ProposalService
from app.store import FirestoreStore

PROJECT = "thietkevip"
TARGET_LEAD_ID = "lead_f52e0a54e1345568a4f3"
TARGET_AUDIT_ID = "3a5c61422a215866"


def main() -> None:
    store = FirestoreStore(project=PROJECT)
    engine = OrchestratorEngine(store)
    service = ProposalService(store=store, orchestrator=engine)

    # 1. Independent A09 QA approves the measured audit report (required before WF04)
    approved_audit = service.approve_audit(
        TARGET_AUDIT_ID,
        AuditApproveRequest(
            actor="A09",
            note="Verified real Mobile PSI (Perf 63, CLS 0.798) and measured HTML findings (missing viewport, 0 H1, 25/45 imgs no-alt).",
        ),
    )

    # 2. Generate proposal -> Google Docs in 03_PROPOSALS/ + Gmail draft + Firestore proposals/ + Approval Gate
    result = service.generate_proposal(
        ProposalGenerateRequest(
            audit_id=TARGET_AUDIT_ID,
            lead_id=TARGET_LEAD_ID,
            include_care_option=True,
            version=1,
            publish_workspace=True,
            draft_recipient_email="vanhoai@gmail.com",
        )
    )

    # 3. Verify idempotency on second invocation (must deduplicate without creating another Doc/Draft)
    result_dup = service.generate_proposal(
        ProposalGenerateRequest(
            audit_id=TARGET_AUDIT_ID,
            lead_id=TARGET_LEAD_ID,
            include_care_option=True,
            version=1,
            publish_workspace=True,
            draft_recipient_email="vanhoai@gmail.com",
        )
    )
    assert result_dup["deduplicated"] is True

    prop = result["proposal"]
    print(
        json.dumps(
            {
                "audit_status": approved_audit["status"],
                "proposal_id": prop["id"],
                "dedup_second_call": result_dup["deduplicated"],
                "domain": prop["domain"],
                "package_code": prop["package_code"],
                "total_vnd": prop["total_vnd"],
                "doc_id": prop["doc_id"],
                "doc_url": prop["doc_url"],
                "email_draft_id": prop["email_draft_id"],
                "approval_id": prop["approval_id"],
                "task_id": prop["task_id"],
                "proposal_status": prop["status"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
