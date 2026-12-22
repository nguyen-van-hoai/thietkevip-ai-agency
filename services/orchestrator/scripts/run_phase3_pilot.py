"""Live Phase 3 Pilot: Ingest + Audit (A03 + Mobile PSI) + Qualify (WF02) 3 real VN B2B leads
into Firestore Native ('thietkevip') and sync live to Google Sheets THIETKEVIP_CRM_Dashboard.

Zero outbound outreach is performed; all leads stay in internal qualified review state.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.audit_bridge import run_node_audit
from app.crm_models import DiscoverWebsiteLeadRequest, LeadNiche, LeadSignals
from app.lead_service import SalesEngineService
from app.sheets_sync import pull_edits_from_gsheets_cli, sync_leads_to_gsheets_cli
from app.store import FirestoreStore

PROJECT = "thietkevip"
SPREADSHEET_ID = "1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw"

# 3 real publicly operating Vietnamese B2B businesses across our 3 approved target niches (DEC-003)
REAL_PILOT_PROSPECTS = [
    DiscoverWebsiteLeadRequest(
        legal_name="Công ty CP Cơ Điện Liên Thành Việt (Lithaco)",
        website="https://lithaco.vn/",
        niche=LeadNiche.DIEN_MAT_TROI,
        province="TP.HCM",
        source_url="https://lithaco.vn/",
        signals=LeadSignals(
            has_verifiable_legal_entity=True,
            sme_scale_indicator=True,
            has_b2b_catalog=True,
        ),
        run_audit=True,
        strategy="mobile",
    ),
    DiscoverWebsiteLeadRequest(
        legal_name="Công ty CP KD Vật liệu Xây dựng & Công nghiệp Hà Nội (Hanoimeco)",
        website="https://sandecks.vn/",
        niche=LeadNiche.XAY_DUNG,
        province="Hà Nội",
        source_url="https://sandecks.vn/",
        signals=LeadSignals(
            has_verifiable_legal_entity=True,
            sme_scale_indicator=True,
            has_b2b_catalog=True,
        ),
        run_audit=True,
        strategy="mobile",
    ),
    DiscoverWebsiteLeadRequest(
        legal_name="Công ty TNHH SX-TM-DV Kỹ thuật Cơ khí Tấn Tài",
        website="https://cokhitantai.com/",
        niche=LeadNiche.SAN_XUAT_B2B,
        province="TP.HCM",
        source_url="https://cokhitantai.com/",
        signals=LeadSignals(
            has_verifiable_legal_entity=True,
            sme_scale_indicator=True,
            has_b2b_catalog=True,
        ),
        run_audit=True,
        strategy="mobile",
    ),
]


def main() -> None:
    store = FirestoreStore(project=PROJECT)
    sales = SalesEngineService(store=store, audit_runner=run_node_audit)

    # First respect any Founder edits already made on Sheets (reverse sync)
    reverse_res = pull_edits_from_gsheets_cli(store=store, spreadsheet_id=SPREADSHEET_ID)

    results = []
    for prospect in REAL_PILOT_PROSPECTS:
        try:
            r = sales.discover_and_qualify(prospect)
            results.append({
                "domain": r["lead"]["domain"],
                "lead_id": r["lead"]["id"],
                "deduplicated": r["deduplicated"],
                "score": r["lead"]["score"],
                "class": r["lead"]["lead_class"],
                "status": r["lead"]["status"],
                "primary_contact": r["lead"]["primary_contact"],
                "audit_summary": r["audit_summary"],
            })
        except Exception as exc:
            # Fallback: try HTTP without HTTPS or record error honestly without fabricating
            results.append({"website": prospect.website, "error": str(exc)})

    sync_res = sync_leads_to_gsheets_cli(store=store, spreadsheet_id=SPREADSHEET_ID)
    print(json.dumps({"reverse_sync": reverse_res, "pilot_leads": results, "sheets_sync": sync_res}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
