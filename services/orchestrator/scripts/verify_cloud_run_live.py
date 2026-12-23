"""Live verification for Cloud Run service 'tkv-orchestrator' + Founder Control Center (never prints tokens)."""
from __future__ import annotations

import json
import shutil
import subprocess
import httpx

SERVICE_URL = "https://tkv-orchestrator-493249363486.asia-southeast1.run.app"


def get_id_token() -> str:
    gcloud = shutil.which("gcloud.cmd") or shutil.which("gcloud") or "gcloud.cmd"
    proc = subprocess.run(
        [gcloud, "auth", "print-identity-token"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    tok = proc.stdout.strip()
    if not tok:
        raise RuntimeError("Empty identity token")
    return tok


def main() -> None:
    # 1. Unauthenticated requests MUST be blocked (403 Forbidden) on both / and /health
    unauth_root = httpx.get(f"{SERVICE_URL}/", timeout=30)
    unauth_health = httpx.get(f"{SERVICE_URL}/health", timeout=30)
    assert unauth_root.status_code in (401, 403), f"Expected 401/403 on /, got {unauth_root.status_code}"
    assert unauth_health.status_code in (401, 403), f"Expected 401/403 on /health, got {unauth_health.status_code}"

    # 2. Authenticated requests against live Cloud Run + live Firestore Native
    headers = {"Authorization": f"Bearer {get_id_token()}"}

    ui = httpx.get(f"{SERVICE_URL}/", headers=headers, timeout=60)
    assert ui.status_code == 200 and "Founder Control Center" in ui.text, f"UI check failed: {ui.status_code}"

    h = httpx.get(f"{SERVICE_URL}/health", headers=headers, timeout=60)
    assert h.status_code == 200, f"/health failed: {h.status_code} {h.text}"
    health = h.json()
    assert health["storage_backend"] == "firestore", health

    full_r = httpx.get(f"{SERVICE_URL}/dashboard/full", headers=headers, timeout=60)
    assert full_r.status_code == 200, f"/dashboard/full failed: {full_r.status_code} {full_r.text}"
    full = full_r.json()
    assert full["business"]["leads_total"] >= 3
    assert full["business"]["proposals_total"] >= 1
    assert full["business"].get("demo_packs_total", 0) >= 1
    assert full["business"]["revenue_vnd"] == 0
    assert full["business"]["active_projects"] == 0
    assert full["business"]["simulation_projects"] >= 1
    assert full["production"]["audits_recorded"] >= 4
    assert len(full["production"]["projects"]) >= 1
    assert len(full["production"]["maintenance_checks"]) >= 2

    demos_r = httpx.get(f"{SERVICE_URL}/stage1/demo-packs", headers=headers, timeout=60)
    assert demos_r.status_code == 200 and demos_r.json()["count"] >= 1, f"/stage1/demo-packs failed: {demos_r.status_code}"

    crs_r = httpx.get(f"{SERVICE_URL}/stage4/change-requests", headers=headers, timeout=60)
    assert crs_r.status_code == 200 and crs_r.json()["count"] >= 1, f"/stage4/change-requests failed: {crs_r.status_code}"
    assert "4 Giai đoạn khép kín" in ui.text, "Expected v0.7.0 4-column Kanban UI"

    print(
        json.dumps(
            {
                "service_url": SERVICE_URL,
                "unauth_root_status": unauth_root.status_code,
                "unauth_health_status": unauth_health.status_code,
                "auth_ui_status": ui.status_code,
                "ui_bytes": len(ui.text),
                "health": health,
                "dashboard_full_summary": {
                    "leads_total": full["business"]["leads_total"],
                    "demo_packs_total": full["business"].get("demo_packs_total", 0),
                    "proposals_total": full["business"]["proposals_total"],
                    "live_projects": full["business"]["active_projects"],
                    "simulation_projects": full["business"]["simulation_projects"],
                    "pending_approvals_count": full["ai_operations"]["pending_approvals_count"],
                    "pending_approval_ids": [a["approval_id"] for a in full["ai_operations"]["pending_approvals"]],
                    "audits_recorded": full["production"]["audits_recorded"],
                    "maintenance_checks_count": len(full["production"]["maintenance_checks"]),
                    "change_requests_count": len(full["production"].get("change_requests", [])),
                    "agents_registered": [a.get("agent_id") for a in full["ai_operations"]["agents_registered"]],
                    "recent_events_count": len(full["ai_operations"]["recent_events"]),
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
