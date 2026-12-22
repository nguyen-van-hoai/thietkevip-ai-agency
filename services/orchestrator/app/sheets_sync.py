"""Bidirectional controlled sync between Firestore (Source of Truth) and Google Sheets CRM view.

Rules (05_DATA_AND_CRM/CRM_FIELDS.md):
- Forward (Firestore -> Sheets): full deterministic projection of Leads_CRM sorted by score DESC.
- Reverse (Sheets -> Firestore): ONLY Founder-editable columns (status, next_action, niche, province)
  are accepted; attempts to alter read-only provenance/scoring columns are ignored & logged.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .crm_models import LeadNiche, LeadRecord, LeadStatus
from .models import utc_now_iso
from .store import StateStore

LEADS_HEADERS = [
    "lead_id",
    "company_name",
    "domain",
    "niche",
    "province",
    "business_contact",
    "score",
    "class",
    "status",
    "latest_audit_url",
    "source_url",
    "collected_at",
    "next_action",
]

INTERNAL_SELF_AUDIT_ROW = [
    "lead_internal_self",
    "[INTERNAL/SELF-AUDIT] ThietKeVIP",
    "thietkevip.com",
    "digital_agency_self",
    "VN",
    "'0908253547",
    "N/A (internal)",
    "INTERNAL",
    "audit_complete",
    "https://docs.google.com/document/d/1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA/edit",
    "https://thietkevip.com/",
    "2026-12-22",
    "Optimize Mobile LCP (12/13 pages 4.8-5.2s) & add Audit/Redesign pages",
]

READ_ONLY_COLUMNS = frozenset({"lead_id", "domain", "score", "class", "source_url", "collected_at", "latest_audit_url"})


def _sheet_text(val: str) -> str:
    s = val.strip()
    if s and s.isdigit() and s.startswith("0"):
        return f"'{s}"
    return s


def lead_to_sheet_row(lead: LeadRecord) -> list[str]:
    audit_ref = lead.latest_audit_url or (f"firestore://audit_reports/{lead.latest_audit_id}" if lead.latest_audit_id else "")
    return [
        lead.id,
        lead.company_name,
        lead.domain,
        lead.niche.value,
        lead.province,
        _sheet_text(lead.primary_contact) if lead.primary_contact else "—",
        str(lead.score) if lead.score is not None else "",
        lead.lead_class.value if lead.lead_class else "",
        lead.status.value,
        audit_ref,
        lead.source_url,
        lead.collected_at[:10],
        lead.next_action,
    ]


def build_leads_sheet_matrix(leads: list[LeadRecord], include_self_audit: bool = True) -> list[list[str]]:
    sorted_leads = sorted(
        leads,
        key=lambda x: (x.score if x.score is not None else -1, x.updated_at),
        reverse=True,
    )
    rows: list[list[str]] = [LEADS_HEADERS]
    for lead in sorted_leads:
        rows.append(lead_to_sheet_row(lead))
    if include_self_audit:
        rows.append(INTERNAL_SELF_AUDIT_ROW)
    return rows


def apply_reverse_sheet_edits(store: StateStore, sheet_rows: list[list[str]]) -> dict[str, Any]:
    """Pull ONLY Founder-editable columns from Google Sheets back into Firestore/Store."""
    if not sheet_rows:
        return {"updated": 0, "ignored_rows": 0, "warnings": []}
    headers = [h.strip() for h in sheet_rows[0]]
    idx = {name: i for i, name in enumerate(headers)}
    if "lead_id" not in idx:
        raise ValueError("Sheet missing required 'lead_id' header")

    updated = 0
    ignored = 0
    warnings: list[str] = []

    for row in sheet_rows[1:]:
        if not row or idx["lead_id"] >= len(row):
            ignored += 1
            continue
        lead_id = row[idx["lead_id"]].strip()
        if not lead_id or lead_id == "lead_internal_self":
            ignored += 1
            continue
        lead = store.get_lead(lead_id)
        if lead is None:
            warnings.append(f"Unknown lead_id in sheet (ignored, Firestore is source of truth): {lead_id}")
            ignored += 1
            continue

        # Detect unauthorized edits to read-only domain/score/source_url columns
        def cell(col: str) -> str:
            i = idx.get(col)
            return row[i].strip() if i is not None and i < len(row) else ""

        if cell("domain") and cell("domain") != lead.domain:
            warnings.append(f"{lead_id}: ignored sheet edit to read-only column 'domain'")
        if cell("score") and lead.score is not None and cell("score") != str(lead.score):
            warnings.append(f"{lead_id}: ignored sheet edit to read-only column 'score'")

        changed = False
        new_status = cell("status")
        if new_status and new_status != lead.status.value:
            try:
                lead.status = LeadStatus(new_status)
                changed = True
            except ValueError:
                warnings.append(f"{lead_id}: invalid status '{new_status}' ignored")

        new_niche = cell("niche")
        if new_niche and new_niche != lead.niche.value:
            try:
                lead.niche = LeadNiche(new_niche)
                changed = True
            except ValueError:
                warnings.append(f"{lead_id}: invalid niche '{new_niche}' ignored")

        new_next = cell("next_action")
        if new_next and new_next != lead.next_action:
            lead.next_action = new_next[:300]
            changed = True

        new_prov = cell("province")
        if new_prov and new_prov != lead.province:
            lead.province = new_prov[:80]
            changed = True

        if changed:
            lead.updated_at = utc_now_iso()
            lead.version += 1
            store.put_lead(lead)
            updated += 1

    return {"updated": updated, "ignored_rows": ignored, "warnings": warnings}


def sync_leads_to_gsheets_cli(
    store: StateStore,
    spreadsheet_id: str,
    gsheets_bin: str = "gsheets",
    include_self_audit: bool = True,
) -> dict[str, Any]:
    """Write Firestore Leads_CRM projection to Google Sheets via gsheets CLI."""
    rows = build_leads_sheet_matrix(store.all_leads(), include_self_audit=include_self_audit)
    end_row = len(rows)
    ops = [
        {"op": "write", "range": f"Leads_CRM!A1:M{end_row}", "data": rows},
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(ops, tmp, ensure_ascii=False)
        tmp_path = Path(tmp.name)
    resolved_bin = shutil.which(gsheets_bin) or gsheets_bin
    try:
        proc = subprocess.run(
            [resolved_bin, "mutate", "batch", spreadsheet_id, "-f", str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"gsheets batch failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        # Auto-size columns cleanly after sync
        subprocess.run(
            [resolved_bin, "mutate", "autosize", spreadsheet_id, "--sheet-id", "0", "--start-col", "0", "--end-col", "13"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    finally:
        tmp_path.unlink(missing_ok=True)

    return {
        "spreadsheet_id": spreadsheet_id,
        "rows_written": len(rows),
        "leads_synced": len(store.all_leads()),
        "synced_at": utc_now_iso(),
    }


def pull_edits_from_gsheets_cli(
    store: StateStore,
    spreadsheet_id: str,
    gsheets_bin: str = "gsheets",
) -> dict[str, Any]:
    """Read Leads_CRM from Google Sheets and apply allowed Founder edits back to Firestore."""
    resolved_bin = shutil.which(gsheets_bin) or gsheets_bin
    proc = subprocess.run(
        [resolved_bin, "readonly", "read", spreadsheet_id, "Leads_CRM!A1:M200", "--json"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gsheets read failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    parsed = json.loads(proc.stdout)
    rows = parsed if isinstance(parsed, list) else parsed.get("values", [])
    return apply_reverse_sheet_edits(store, rows)
