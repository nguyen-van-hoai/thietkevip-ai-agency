"""Standalone CLI for Founder/Scheduler to run bidirectional Firestore <-> Google Sheets CRM sync.

Usage:
  python scripts/sync_crm.py --mode bidirectional
  python scripts/sync_crm.py --mode push   # Firestore -> Sheets
  python scripts/sync_crm.py --mode pull   # Sheets -> Firestore (Founder-editable fields only)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.sheets_sync import (
    pull_edits_from_gsheets_cli,
    sync_all_4stage_tabs_to_gsheets_cli,
    sync_leads_to_gsheets_cli,
)
from app.store import FirestoreStore

DEFAULT_PROJECT = "thietkevip"
DEFAULT_SPREADSHEET_ID = "1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw"


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync THIETKEVIP Firestore CRM (4 stages) with Google Sheets")
    parser.add_argument("--project", default=DEFAULT_PROJECT)
    parser.add_argument("--spreadsheet-id", default=DEFAULT_SPREADSHEET_ID)
    parser.add_argument("--mode", choices=["bidirectional", "push", "push-leads", "pull"], default="bidirectional")
    args = parser.parse_args()

    store = FirestoreStore(project=args.project)
    out = {"project": args.project, "spreadsheet_id": args.spreadsheet_id, "mode": args.mode}
    if args.mode in ("bidirectional", "pull"):
        out["pull"] = pull_edits_from_gsheets_cli(store=store, spreadsheet_id=args.spreadsheet_id)
    if args.mode in ("bidirectional", "push"):
        out["push_all"] = sync_all_4stage_tabs_to_gsheets_cli(store=store, spreadsheet_id=args.spreadsheet_id)
    elif args.mode == "push-leads":
        out["push"] = sync_leads_to_gsheets_cli(store=store, spreadsheet_id=args.spreadsheet_id)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
