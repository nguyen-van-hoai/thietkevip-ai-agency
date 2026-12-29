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


# ---------------------------------------------------------------------------
# 4-Stage Full Tabs Sync (Leads_CRM, Demo_Packs, Maintenance, Change_Requests, Approval_Inbox)
# ---------------------------------------------------------------------------
DEMO_PACKS_HEADERS = [
    "demo_id", "company_name", "domain", "niche", "psi_mobile_old_to_new",
    "cwv_improvement", "findings_resolved", "demo_url", "report_doc_url",
    "expires_at", "status", "approval_id", "gmail_draft_id",
]

MAINTENANCE_HEADERS = [
    "check_id", "domain", "project_id", "http_status", "latency_ms",
    "ssl_days_left", "ssl_expires_at", "form_ok", "status", "checked_at", "note",
]

CHANGE_REQUESTS_HEADERS = [
    "cr_id", "project_id", "domain", "request_summary", "category",
    "est_hours", "quote_vnd", "status", "approval_id", "completed_at",
]


def build_demo_packs_sheet_matrix(demo_packs: list[dict[str, Any]]) -> list[list[Any]]:
    ordered = sorted(demo_packs, key=lambda d: str(d.get("created_at", "")), reverse=True)
    rows: list[list[Any]] = [DEMO_PACKS_HEADERS]
    for d in ordered:
        comp = d.get("comparison") or {}
        old_m = comp.get("old") or {}
        new_m = comp.get("new") or {}
        old_p = (old_m.get("scores") or {}).get("performance")
        new_p = (new_m.get("scores") or {}).get("performance")
        if isinstance(old_p, int) and isinstance(new_p, int):
            delta = new_p - old_p
            psi_str = f"{old_p} → {new_p} ({delta:+d})"
        else:
            psi_str = "n/a"
        lcp_o, lcp_n = old_m.get("lcp_s"), new_m.get("lcp_s")
        cls_o, cls_n = old_m.get("cls"), new_m.get("cls")
        cwv_parts = []
        if lcp_o is not None and lcp_n is not None:
            cwv_parts.append(f"LCP {lcp_o}s→{lcp_n}s")
        if cls_o is not None and cls_n is not None:
            cwv_parts.append(f"CLS {cls_o}→{cls_n}")
        cwv_str = " · ".join(cwv_parts) or "n/a"
        resolved = len(comp.get("resolved_finding_ids") or [])
        old_total = old_m.get("findings_total") or 0
        fnd_str = f"{resolved}/{old_total} nhóm lỗi" if old_total else f"{resolved} nhóm lỗi"
        prof = d.get("profile") or {}
        name = (d.get("content") or {}).get("brand_name") or prof.get("site_name") or d.get("domain", "")
        rows.append([
            d.get("id", ""),
            name,
            d.get("domain", ""),
            d.get("niche") or "",
            psi_str,
            cwv_str,
            fnd_str,
            d.get("demo_url", ""),
            d.get("report_doc_url", ""),
            str(d.get("expires_at") or "")[:10],
            d.get("status", ""),
            d.get("approval_id") or "",
            d.get("email_draft_id") or "",
        ])
    return rows


def build_maintenance_sheet_matrix(checks: list[Any]) -> list[list[Any]]:
    ordered = sorted(checks, key=lambda m: str(m.checked_at), reverse=True)
    # Keep latest check per canonical domain so CRM_Dashboard counts stay deduplicated
    rows: list[list[Any]] = [MAINTENANCE_HEADERS]
    seen_domains: set[str] = set()
    for m in ordered:
        domain = str(m.url).replace("https://", "").replace("http://", "").split("/")[0].lower().removeprefix("www.")
        if not domain or domain in seen_domains:
            continue
        seen_domains.add(domain)
        note = "; ".join(m.findings) if m.findings else (
            "Hoạt động ổn định (nội bộ)" if m.project_id in ("PRJ-000-INTERNAL", "INTERNAL-TKV") else "Hoạt động ổn định"
        )
        rows.append([
            m.id,
            domain,
            m.project_id,
            m.http_status if m.http_status is not None else "ERR",
            m.latency_ms if m.latency_ms is not None else "",
            m.ssl_days_remaining if m.ssl_days_remaining is not None else "",
            str(m.ssl_expires_at or "")[:10],
            "OK" if m.form_ok else "MISSING",
            m.status,
            str(m.checked_at)[:10],
            note,
        ])
        if len(rows) >= 51:
            break
    return rows


def build_change_requests_sheet_matrix(crs: list[Any]) -> list[list[Any]]:
    ordered = sorted(crs, key=lambda x: str(x.created_at), reverse=True)
    rows: list[list[Any]] = [CHANGE_REQUESTS_HEADERS]
    for c in ordered:
        summary = f"[SIM] {c.request_summary}" if c.is_simulation and not c.request_summary.startswith("[SIM]") else c.request_summary
        quote = f"{c.quote_vnd} (SIM)" if c.is_simulation else (0 if c.included_in_care_plan else c.quote_vnd)
        rows.append([
            c.id,
            c.project_id,
            c.domain,
            summary,
            c.category.value if hasattr(c.category, "value") else str(c.category),
            c.est_hours,
            quote,
            c.status.value if hasattr(c.status, "value") else str(c.status),
            c.approval_id or "",
            str(c.completed_at or "")[:10],
        ])
    return rows


def merge_approval_inbox_rows(existing_rows: list[list[str]], approvals: list[Any]) -> list[list[str]]:
    """Preserve non-APR milestone rows (BLK-*, DEC-*) while syncing Firestore APR-* status & appending new APR-*."""
    header = existing_rows[0] if existing_rows else [
        "approval_id", "action_type", "target_ref", "impact", "requested_by", "created_at", "status"
    ]
    by_id = {a.approval_id: a for a in approvals}
    merged: list[list[str]] = [header]
    seen_ids: set[str] = set()
    for row in existing_rows[1:]:
        if not row or not str(row[0]).strip():
            continue
        aid = str(row[0]).strip()
        seen_ids.add(aid)
        padded = list(row) + [""] * max(0, 7 - len(row))
        if aid in by_id:
            a = by_id[aid]
            padded[6] = a.status.value if hasattr(a.status, "value") else str(a.status)
        merged.append(padded[:7])
    for a in sorted(approvals, key=lambda x: str(x.created_at)):
        if a.approval_id in seen_ids:
            continue
        merged.append([
            a.approval_id,
            a.action_type,
            a.target_ref,
            a.impact,
            a.requested_by,
            str(a.created_at)[:10],
            a.status.value if hasattr(a.status, "value") else str(a.status),
        ])
    return merged


def sync_all_4stage_tabs_to_gsheets_cli(
    store: StateStore,
    spreadsheet_id: str,
    gsheets_bin: str = "gsheets",
    include_self_audit: bool = True,
) -> dict[str, Any]:
    """Push Leads_CRM, Demo_Packs, Maintenance, Change_Requests & Approval_Inbox in one atomic batch."""
    resolved_bin = shutil.which(gsheets_bin)
    if not resolved_bin:
        raise RuntimeError("gsheets CLI is not available in this runtime (run scripts/sync_crm.py locally)")

    leads_rows = build_leads_sheet_matrix(store.all_leads(), include_self_audit=include_self_audit)
    demo_rows = build_demo_packs_sheet_matrix(store.all_demo_packs())
    maint_rows = build_maintenance_sheet_matrix(store.all_maintenance_checks())
    cr_rows = build_change_requests_sheet_matrix(store.all_change_requests())

    # Read current Approval_Inbox so BLK-* / DEC-* rows are preserved non-destructively
    ap_read = subprocess.run(
        [resolved_bin, "readonly", "read", spreadsheet_id, "Approval_Inbox!A1:G200", "--json"],
        capture_output=True, text=True, timeout=60, check=False,
    )
    existing_ap = json.loads(ap_read.stdout) if ap_read.returncode == 0 and ap_read.stdout.strip().startswith("[") else []
    ap_rows = merge_approval_inbox_rows(existing_ap, store.all_approvals())

    ops = [
        {"op": "write", "range": f"Leads_CRM!A1:M{len(leads_rows)}", "data": leads_rows},
        {"op": "write", "range": f"Demo_Packs!A1:M{len(demo_rows)}", "data": demo_rows},
        {"op": "write", "range": f"Maintenance!A1:K{len(maint_rows)}", "data": maint_rows},
        {"op": "write", "range": f"Change_Requests!A1:J{len(cr_rows)}", "data": cr_rows},
        {"op": "write", "range": f"Approval_Inbox!A1:G{len(ap_rows)}", "data": ap_rows},
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(ops, tmp, ensure_ascii=False)
        tmp_path = Path(tmp.name)
    try:
        proc = subprocess.run(
            [resolved_bin, "mutate", "batch", spreadsheet_id, "-f", str(tmp_path)],
            capture_output=True, text=True, timeout=90, check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"gsheets batch failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    finally:
        tmp_path.unlink(missing_ok=True)

    return {
        "spreadsheet_id": spreadsheet_id,
        "tabs_synced": {
            "Leads_CRM": len(leads_rows) - 1,
            "Demo_Packs": len(demo_rows) - 1,
            "Maintenance": len(maint_rows) - 1,
            "Change_Requests": len(cr_rows) - 1,
            "Approval_Inbox": len(ap_rows) - 1,
        },
        "synced_at": utc_now_iso(),
    }

