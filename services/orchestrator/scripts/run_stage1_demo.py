"""Stage 1 live pilot: domain -> audit -> redesign demo -> Firebase preview channel -> re-audit -> comparison -> Gate 1.

Usage (from services/orchestrator):
  .venv/Scripts/python.exe scripts/run_stage1_demo.py https://cokhitantai.com --niche manufacturing [--lead-id ...] [--firestore]

Nothing is sent to the prospect. The Founder approves `send_redesign_demo` in the Control Center, then sends manually.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.audit_bridge import run_audit_auto  # noqa: E402
from app.demo_service import DemoService, extract_site_profile  # noqa: E402
from app.engine import OrchestratorEngine  # noqa: E402
from app.store import FirestoreStore, StateStore  # noqa: E402
from app.workspace_bridge import publish_workspace_artifacts  # noqa: E402

FIREBASE_PROJECT = "thietkevip"
HOSTING_DIR = ROOT / "demo_build"


def deploy_preview_channel(pack: dict, ttl: str = "30d") -> str:
    """Deploy ONE pack to its own Firebase Hosting preview channel (isolated, auto-expiring, unguessable hash)."""
    public = HOSTING_DIR / "public"
    if public.exists():
        shutil.rmtree(public)
    public.mkdir(parents=True)
    if pack.get("html_content"):
        (public / "index.html").write_text(pack["html_content"], encoding="utf-8")
    else:
        shutil.copy(pack["local_path"], public / "index.html")
    # No robots.txt Disallow: it would also block our own re-audit + PSI. Non-indexing is enforced by
    # <meta name="robots" content="noindex"> + X-Robots-Tag header + unguessable expiring channel URL.
    cfg = {
        "hosting": {
            "public": "public",
            "headers": [{"source": "**", "headers": [
                {"key": "X-Robots-Tag", "value": "noindex, nofollow, noarchive"},
                {"key": "Referrer-Policy", "value": "no-referrer"},
                {"key": "Cache-Control", "value": "public, max-age=300"},
            ]}],
        }
    }
    (HOSTING_DIR / "firebase.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    proc = subprocess.run(
        [npx, "-y", "firebase-tools@latest", "hosting:channel:deploy", pack["channel_id"],
         "--expires", ttl, "--project", FIREBASE_PROJECT, "--json", "--non-interactive"],
        cwd=HOSTING_DIR, capture_output=True, text=True, timeout=600,
    )
    out = proc.stdout or ""
    m = re.search(r"\{[\s\S]*\}\s*$", out)
    if proc.returncode != 0 or not m:
        raise RuntimeError(f"firebase deploy failed ({proc.returncode}): {(proc.stderr or out)[-1500:]}")
    data = json.loads(m.group(0))
    result = data.get("result") or {}
    for site in result.values():
        if isinstance(site, dict) and site.get("url"):
            return site["url"].rstrip("/") + "/"
    raise RuntimeError(f"No channel URL in firebase output: {out[-800:]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?", default="")
    ap.add_argument("--publish-pack", default="", help="Publish an existing Firestore demo pack (e.g. v2 redesigned from Control Center) to Firebase + PSI + Docs")
    ap.add_argument("--niche", default="manufacturing")
    ap.add_argument("--lead-id", default=None)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--firestore", action="store_true")
    ap.add_argument("--publish-workspace", action="store_true")
    ap.add_argument("--draft-to", default="vanhoai@gmail.com")
    a = ap.parse_args()

    store = FirestoreStore(project=FIREBASE_PROJECT) if a.firestore else StateStore(ROOT / "demo_build" / "local_state.json")
    engine = OrchestratorEngine(store)
    svc = DemoService(store, engine)

    if a.publish_pack:
        pack = store.get_demo_pack(a.publish_pack)
        if pack is None:
            raise SystemExit(f"Demo pack {a.publish_pack} not found")
        target_url = pack["source_url"]
        print(f"[1/4] Audit lại website gốc {target_url} ...", flush=True)
        old = run_audit_auto(target_url)
        if old.get("audit_id"):
            store.put_audit(old["audit_id"], old)
        print(f"[2/4] Deploy bản {pack['id']} (v{pack.get('version', 1)}) lên Firebase preview channel ...", flush=True)
        demo_url = deploy_preview_channel(pack)
        print(f"      {demo_url}", flush=True)
        time.sleep(5)
        print("[3/4] Audit bản demo mới bằng cùng công cụ ...", flush=True)
        new = run_audit_auto(demo_url)
        if new.get("audit_id"):
            store.put_audit(new["audit_id"], new)
        print("[4/4] Báo cáo so sánh + Workspace + Gate 1 ...", flush=True)
        final = svc.finalize(
            pack["id"], demo_url, old, new,
            workspace_publisher=publish_workspace_artifacts if a.publish_workspace else None,
            draft_recipient_email=a.draft_to,
        )
        print(json.dumps({
            "pack_id": final["id"],
            "version": final.get("version"),
            "demo_url": demo_url,
            "report_doc_url": final.get("report_doc_url", ""),
            "email_draft_id": final.get("email_draft_id", ""),
            "approval_id": final["approval_id"],
            "score_rows": final["comparison"]["score_rows"],
        }, ensure_ascii=False, indent=2))
        return

    if not a.url:
        raise SystemExit("Provide a target URL or --publish-pack <pack_id>")

    print("[1/6] Audit website hiện tại ...", flush=True)
    old = run_audit_auto(a.url)
    if old.get("audit_id"):
        store.put_audit(old["audit_id"], old)
    print("[2/6] Trích xuất nội dung công khai ...", flush=True)
    profile = extract_site_profile(a.url)
    print("[3/6] Dựng redesign demo (Gemini grounded) ...", flush=True)
    pack = svc.build(a.url, niche=a.niche, lead_id=a.lead_id, version=a.version, old_audit=old, profile=profile)["pack"]
    print(f"      content_source={pack.get('content_source')} -> {pack['local_path']}", flush=True)
    print("[4/6] Deploy Firebase Hosting preview channel (noindex, 30d) ...", flush=True)
    demo_url = deploy_preview_channel(pack)
    print(f"      {demo_url}", flush=True)
    time.sleep(5)
    print("[5/6] Audit bản demo bằng cùng công cụ ...", flush=True)
    new = run_audit_auto(demo_url)
    if new.get("audit_id"):
        store.put_audit(new["audit_id"], new)
    print("[6/6] Báo cáo so sánh + Workspace (Docs & Draft) + Gate 1 ...", flush=True)
    final = svc.finalize(
        pack["id"],
        demo_url,
        old,
        new,
        workspace_publisher=publish_workspace_artifacts if a.publish_workspace else None,
        draft_recipient_email=a.draft_to,
    )
    report_path = Path(pack["local_path"]).with_name("COMPARISON_REPORT.md")
    report_path.write_text(final["report_markdown"], encoding="utf-8")
    print(json.dumps({
        "pack_id": final["id"],
        "channel_id": final["channel_id"],
        "demo_url": demo_url,
        "report_doc_url": final.get("report_doc_url", ""),
        "email_draft_id": final.get("email_draft_id", ""),
        "email_draft_to": final.get("email_draft_to", ""),
        "approval_id": final["approval_id"],
        "status": final["status"],
        "report": str(report_path),
        "ungrounded_removed": (final.get("content") or {}).get("ungrounded_removed", []),
        "score_rows": final["comparison"]["score_rows"],
        "resolved": final["comparison"]["resolved_finding_ids"],
        "remaining": final["comparison"]["remaining_finding_ids"],
        "new_findings": final["comparison"]["new_finding_ids"],
        "intentional_demo_findings": final["comparison"].get("intentional_demo_findings", []),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
