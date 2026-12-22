"""Live verification for Cloud Run service 'tkv-orchestrator' (never prints auth tokens)."""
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
    # 1. Verify unauthenticated request is blocked (403 Forbidden)
    unauth = httpx.get(f"{SERVICE_URL}/health", timeout=30)
    assert unauth.status_code in (401, 403), f"Expected 401/403 without auth, got {unauth.status_code}"

    # 2. Verify authenticated requests against live Cloud Run + live Firestore Native
    headers = {"Authorization": f"Bearer {get_id_token()}"}

    h = httpx.get(f"{SERVICE_URL}/health", headers=headers, timeout=60)
    assert h.status_code == 200, f"/health failed: {h.status_code} {h.text}"
    health = h.json()
    assert health["storage_backend"] == "firestore", health

    leads_r = httpx.get(f"{SERVICE_URL}/leads", headers=headers, timeout=60)
    assert leads_r.status_code == 200, f"/leads failed: {leads_r.status_code} {leads_r.text}"
    leads_body = leads_r.json()
    assert leads_body["count"] >= 3, leads_body

    dash_r = httpx.get(f"{SERVICE_URL}/dashboard/summary", headers=headers, timeout=60)
    assert dash_r.status_code == 200, f"/dashboard/summary failed: {dash_r.status_code} {dash_r.text}"
    dash = dash_r.json()

    props_r = httpx.get(f"{SERVICE_URL}/proposals", headers=headers, timeout=60)
    assert props_r.status_code == 200, f"/proposals failed: {props_r.status_code} {props_r.text}"
    props = props_r.json()
    assert props["count"] >= 1, props

    aprs_r = httpx.get(f"{SERVICE_URL}/approvals?status=pending", headers=headers, timeout=60)
    assert aprs_r.status_code == 200, f"/approvals failed: {aprs_r.status_code} {aprs_r.text}"
    aprs = aprs_r.json()
    assert aprs["count"] >= 1, aprs

    print(
        json.dumps(
            {
                "service_url": SERVICE_URL,
                "unauth_status_code": unauth.status_code,
                "health": health,
                "leads_count": leads_body["count"],
                "lead_domains": [x["domain"] for x in leads_body["leads"]],
                "proposals_count": props["count"],
                "pending_approvals_count": aprs["count"],
                "dashboard": dash,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
