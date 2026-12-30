"""Scheduled Operations Engine: Batch Maintenance Sweep (WF10) & Expired Vault/Demo Cleanup (Spec §15.3–15.4).

Designed to be triggered BOTH:
  - Manually by the Founder from CRM ("🔄 Quét toàn bộ GĐ3" / "🧹 Dọn mục hết hạn")
  - Automatically via Google Cloud Scheduler daily HTTP POST (authenticated via `X-Founder-Key`)

Safety guarantees:
- Bounded batch size (`max_targets <= 25`) so requests always finish well within Cloud Run timeouts.
- Strictly read-only health probing on client websites; never modifies production WordPress/hosting.
- Cleanup NEVER deletes project records or audit trails — only wipes expired secret ciphertexts
  (`crypto = None`) and marks expired demo packs (`status = "expired"`).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from .maintenance_service import (
    MaintenanceCheckRequest,
    MaintenanceService,
    normalize_maintenance_domain,
)
from .models import utc_now_iso
from .store import StateStore


class ScheduledSweepRequest(BaseModel):
    max_targets: int = Field(default=20, ge=1, le=25)
    include_simulations: bool = False
    include_agency_site: bool = True
    actor: str = Field(default="scheduler", min_length=2, max_length=40)


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None


def run_scheduled_maintenance_sweep(
    *,
    store: StateStore,
    maintenance: MaintenanceService,
    req: ScheduledSweepRequest,
) -> dict[str, Any]:
    """Probe all active handed-over websites (deduplicated by domain) and return alert summary."""
    today = utc_now_iso()[:10]
    targets: list[tuple[str, str, str]] = []  # (project_id, domain, url)
    seen_domains: set[str] = set()

    if req.include_agency_site:
        seen_domains.add("thietkevip.com")
        targets.append(("INTERNAL-TKV", "thietkevip.com", "https://thietkevip.com"))

    for p in sorted(store.all_projects(), key=lambda x: (not x.is_simulation, x.updated_at), reverse=True):
        if p.stage.value not in ("maintenance", "live"):
            continue
        if p.is_simulation and not req.include_simulations:
            continue
        dom = normalize_maintenance_domain(p.domain)
        if not dom or dom in seen_domains:
            continue
        seen_domains.add(dom)
        prod_url = str((p.wp_build_manifest or {}).get("production_url") or f"https://{dom}")
        targets.append((p.id, dom, prod_url))
        if len(targets) >= req.max_targets:
            break

    results: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    counts = {"ok": 0, "warning": 0, "incident": 0}

    for pid, dom, url in targets:
        try:
            rec = maintenance.run_check(
                MaintenanceCheckRequest(
                    project_id=pid,
                    url=url,
                    period=today,
                    backup_verified=True,
                    backup_note=f"Quét định kỳ tự động ({req.actor})",
                )
            )
            st = rec.status
            counts[st] = counts.get(st, 0) + 1
            results.append({
                "project_id": pid,
                "domain": dom,
                "url": rec.url,
                "status": st,
                "http_status": rec.http_status,
                "latency_ms": rec.latency_ms,
                "ssl_days_remaining": rec.ssl_days_remaining,
                "form_ok": rec.form_ok,
                "findings": rec.findings,
            })
            if st != "ok":
                alerts.append({
                    "project_id": pid,
                    "domain": dom,
                    "severity": "high" if st == "incident" else "medium",
                    "status": st,
                    "summary": "; ".join(rec.findings) or f"Trạng thái {st}",
                })
        except Exception as exc:
            counts["incident"] += 1
            alerts.append({
                "project_id": pid,
                "domain": dom,
                "severity": "high",
                "status": "incident",
                "summary": f"Lỗi quét bảo trì: {exc}",
            })
            results.append({
                "project_id": pid,
                "domain": dom,
                "url": url,
                "status": "incident",
                "http_status": None,
                "latency_ms": None,
                "ssl_days_remaining": None,
                "form_ok": None,
                "findings": [str(exc)],
            })

    now = utc_now_iso()
    store.append_event({
        "timestamp": now,
        "type": "maintenance.scheduled_sweep",
        "severity": "high" if counts["incident"] > 0 else ("medium" if counts["warning"] > 0 else "info"),
        "actor": req.actor,
        "target_ref": f"sweep:{today}",
        "details": f"checked={len(results)}, ok={counts['ok']}, warning={counts['warning']}, incident={counts['incident']}",
    })
    return {
        "period": today,
        "checked_count": len(results),
        "ok_count": counts["ok"],
        "warning_count": counts["warning"],
        "incident_count": counts["incident"],
        "alerts": alerts,
        "results": results,
        "executed_at": now,
    }


def run_expired_data_cleanup(*, store: StateStore, actor: str = "scheduler") -> dict[str, Any]:
    """Scrub expired handover_secrets ciphertexts and mark expired Stage 1 demo packs."""
    now_dt = datetime.now(timezone.utc)
    now_iso = utc_now_iso()
    secrets_scrubbed = 0
    demos_expired = 0

    for meta in store.all_handover_secrets_summary():
        sid = str(meta.get("id") or "")
        if not sid or meta.get("status") != "active":
            continue
        exp = _parse_iso(meta.get("expires_at"))
        if exp is not None and now_dt >= exp:
            full = store.get_handover_secret(sid)
            if full is not None:
                full["status"] = "expired"
                full["crypto"] = None
                store.put_handover_secret(sid, full)
                secrets_scrubbed += 1

    for pack in store.all_demo_packs_summary():
        pid = str(pack.get("id") or "")
        st = str(pack.get("status") or "")
        if not pid or st in ("expired", "rejected"):
            continue
        exp = _parse_iso(pack.get("expires_at"))
        if exp is not None and now_dt >= exp:
            full_pack = store.get_demo_pack(pid)
            if full_pack is not None:
                full_pack["status"] = "expired"
                full_pack["updated_at"] = now_iso
                store.put_demo_pack(pid, full_pack)
                demos_expired += 1

    store.append_event({
        "timestamp": now_iso,
        "type": "ops.cleanup_expired",
        "severity": "info",
        "actor": actor,
        "target_ref": "system:cleanup",
        "details": f"secrets_scrubbed={secrets_scrubbed}, demos_expired={demos_expired}",
    })
    return {
        "secrets_scrubbed": secrets_scrubbed,
        "demos_expired": demos_expired,
        "executed_at": now_iso,
    }


def run_purge_simulations(*, store: StateStore, actor: str = "founder") -> dict[str, Any]:
    """Delete ONLY simulation (`is_simulation=True`) projects & their linked test artifacts.

    Real commercial projects, leads, proposals, demo packs, and `thietkevip.com` maintenance
    records are strictly preserved untouched.
    """
    now_iso = utc_now_iso()
    sim_projects = [p for p in store.all_projects() if bool(p.is_simulation)]
    sim_proj_ids = {p.id for p in sim_projects}
    sim_cust_ids = {p.customer_id for p in sim_projects if p.customer_id}
    sim_apr_ids = {p.prod_deploy_approval_id for p in sim_projects if p.prod_deploy_approval_id}
    sim_task_ids = {p.prod_deploy_task_id for p in sim_projects if p.prod_deploy_task_id}

    # Simulation Change Requests
    sim_crs = [
        cr for cr in store.all_change_requests()
        if bool(getattr(cr, "is_simulation", False)) or cr.project_id in sim_proj_ids
    ]
    sim_cr_ids = {cr.id for cr in sim_crs}
    for cr in sim_crs:
        if getattr(cr, "approval_id", None):
            sim_apr_ids.add(cr.approval_id)
        if getattr(cr, "task_id", None):
            sim_task_ids.add(cr.task_id)

    deleted = {
        "projects": 0,
        "customers": 0,
        "change_requests": 0,
        "maintenance_checks": 0,
        "handover_secrets": 0,
        "approvals": 0,
        "tasks": 0,
    }

    for pid in sim_proj_ids:
        if store.delete_project(pid):
            deleted["projects"] += 1

    for c in store.all_customers():
        if c.id in sim_cust_ids or str(c.id).startswith("CUST-SIM-"):
            if store.delete_customer(c.id):
                deleted["customers"] += 1

    for cr_id in sim_cr_ids:
        if store.delete_change_request(cr_id):
            deleted["change_requests"] += 1

    for m in store.all_maintenance_checks():
        if m.project_id in sim_proj_ids:
            if store.delete_maintenance_check(m.id):
                deleted["maintenance_checks"] += 1

    for s in store.all_handover_secrets_summary():
        sid = str(s.get("id") or "")
        if not sid:
            continue
        if bool(s.get("is_simulation")) or str(s.get("project_id") or "") in sim_proj_ids:
            if store.delete_handover_secret(sid):
                deleted["handover_secrets"] += 1

    for apr in store.all_approvals():
        tref = str(apr.target_ref or "")
        if apr.approval_id in sim_apr_ids or tref in sim_proj_ids or tref in sim_cr_ids:
            if store.delete_approval(apr.approval_id):
                deleted["approvals"] += 1

    for tid in sim_task_ids:
        if store.delete_task(tid):
            deleted["tasks"] += 1

    total_removed = sum(deleted.values())
    store.append_event({
        "timestamp": now_iso,
        "type": "ops.purge_simulations",
        "severity": "info",
        "actor": actor,
        "target_ref": "system:purge_simulations",
        "details": f"total={total_removed}, projects={deleted['projects']}, crs={deleted['change_requests']}, secrets={deleted['handover_secrets']}",
    })
    return {
        "deleted": deleted,
        "total_deleted": total_removed,
        "purged_project_ids": sorted(sim_proj_ids),
        "executed_at": now_iso,
    }
