"""WF10 – Website Maintenance & Health Monitoring Service (real HTTP + SSL + form checks).

Strictly read-only health inspection; NEVER auto-applies risky WordPress updates to production.
"""
from __future__ import annotations

import hashlib
import re
import socket
import ssl
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx
from pydantic import BaseModel, Field

from .audit_bridge import validate_public_url
from .models import utc_now_iso
from .store import StateStore


class MaintenanceCheckRequest(BaseModel):
    project_id: str = Field(min_length=2, max_length=100)
    url: str = Field(min_length=8, max_length=500)
    period: str | None = None
    backup_verified: bool = True
    backup_note: str = "Manual/scheduled backup check recorded"


class MaintenanceCheckRecord(BaseModel):
    id: str
    project_id: str
    url: str
    period: str
    http_status: int | None = None
    latency_ms: int | None = None
    ssl_valid: bool | None = None
    ssl_expires_at: str | None = None
    ssl_days_remaining: int | None = None
    form_ok: bool | None = None
    backup_ok: bool = True
    backup_note: str = ""
    findings: list[str] = Field(default_factory=list)
    status: str  # ok | warning | incident
    checked_at: str = Field(default_factory=utc_now_iso)
    created_by: str = "A10"


def inspect_ssl_expiry(hostname: str, port: int = 443, timeout: float = 10.0) -> dict[str, Any]:
    ctx = ssl.create_default_context()
    with socket.create_connection((hostname, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
            cert = ssock.getpeercert()
            not_after = cert.get("notAfter") if cert else None
            if not not_after:
                return {"ssl_valid": False, "ssl_expires_at": None, "ssl_days_remaining": None}
            exp = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
            days = (exp - datetime.now(timezone.utc)).days
            return {
                "ssl_valid": days > 0,
                "ssl_expires_at": exp.isoformat().replace("+00:00", "Z"),
                "ssl_days_remaining": days,
            }


def default_live_probe(url: str) -> dict[str, Any]:
    clean = validate_public_url(url)
    parsed = urlparse(clean)
    t0 = time.perf_counter()
    http_status: int | None = None
    form_ok: bool | None = None
    error: str | None = None
    try:
        r = httpx.get(
            clean,
            follow_redirects=True,
            timeout=20.0,
            headers={"User-Agent": "ThietKeVIP-MaintBot/0.1 (+https://thietkevip.com)"},
        )
        http_status = r.status_code
        form_ok = bool(re.search(r"<form\b", r.text, flags=re.IGNORECASE))
    except Exception as exc:
        error = str(exc)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    ssl_info: dict[str, Any] = {"ssl_valid": None, "ssl_expires_at": None, "ssl_days_remaining": None}
    if parsed.scheme == "https" and parsed.hostname:
        try:
            ssl_info = inspect_ssl_expiry(parsed.hostname, parsed.port or 443)
        except Exception as exc:
            ssl_info = {"ssl_valid": False, "ssl_expires_at": None, "ssl_days_remaining": None, "ssl_error": str(exc)}

    return {
        "url": clean,
        "http_status": http_status,
        "latency_ms": latency_ms,
        "form_ok": form_ok,
        "error": error,
        **ssl_info,
    }


def normalize_maintenance_url(url: str) -> str:
    """Canonicalize public URL for maintenance checks (strips trailing slash on root & default ports)."""
    clean = validate_public_url(url)
    parsed = urlparse(clean)
    scheme = (parsed.scheme or "https").lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    netloc = host if (not port or (scheme == "https" and port == 443) or (scheme == "http" and port == 80)) else f"{host}:{port}"
    path = parsed.path or ""
    if path == "/":
        path = ""
    elif path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def normalize_maintenance_domain(url: str) -> str:
    parsed = urlparse(url if "://" in (url or "") else f"https://{url or ''}")
    return (parsed.hostname or "").lower().removeprefix("www.")


class MaintenanceService:
    def __init__(self, store: StateStore, probe_fn=None) -> None:
        self.store = store
        self.probe_fn = probe_fn or default_live_probe

    def run_check(self, req: MaintenanceCheckRequest) -> MaintenanceCheckRecord:
        clean_url = normalize_maintenance_url(req.url)
        period = req.period or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        cid = "MNT-" + hashlib.sha256(f"{req.project_id}|{clean_url}|{period}".encode("utf-8")).hexdigest()[:12]

        probe = self.probe_fn(clean_url)
        findings: list[str] = []
        severity = "ok"

        http_status = probe.get("http_status")
        if probe.get("error") or http_status is None or http_status >= 400:
            severity = "incident"
            findings.append(f"HTTP/connectivity incident: status={http_status}, error={probe.get('error')}")

        ssl_valid = probe.get("ssl_valid")
        ssl_days = probe.get("ssl_days_remaining")
        if clean_url.startswith("https://"):
            if ssl_valid is False or (isinstance(ssl_days, int) and ssl_days < 14):
                severity = "incident"
                findings.append(f"SSL critical: valid={ssl_valid}, days_remaining={ssl_days}")
            elif isinstance(ssl_days, int) and ssl_days < 30:
                if severity == "ok":
                    severity = "warning"
                findings.append(f"SSL renewal soon: {ssl_days} days remaining")
        else:
            severity = "incident"
            findings.append("Site is not using HTTPS")

        if probe.get("form_ok") is False:
            if severity == "ok":
                severity = "warning"
            findings.append("No <form> detected on checked URL")

        if not req.backup_verified:
            if severity == "ok":
                severity = "warning"
            findings.append("Backup verification not confirmed")

        if isinstance(probe.get("latency_ms"), int) and probe["latency_ms"] > 3000:
            if severity == "ok":
                severity = "warning"
            findings.append(f"High HTTP response latency: {probe['latency_ms']}ms")

        rec = MaintenanceCheckRecord(
            id=cid,
            project_id=req.project_id,
            url=clean_url,
            period=period,
            http_status=http_status,
            latency_ms=probe.get("latency_ms"),
            ssl_valid=ssl_valid,
            ssl_expires_at=probe.get("ssl_expires_at"),
            ssl_days_remaining=ssl_days,
            form_ok=probe.get("form_ok"),
            backup_ok=req.backup_verified,
            backup_note=req.backup_note,
            findings=findings,
            status=severity,
        )
        self.store.put_maintenance_check(rec)
        self.store.append_event({
            "timestamp": rec.checked_at,
            "type": "maintenance.checked",
            "severity": "critical" if severity == "incident" else ("warning" if severity == "warning" else "info"),
            "actor": "A10",
            "target_ref": rec.id,
            "details": f"project={req.project_id}, url={clean_url}, status={severity}, http={http_status}, ssl_days={ssl_days}",
        })
        return rec
