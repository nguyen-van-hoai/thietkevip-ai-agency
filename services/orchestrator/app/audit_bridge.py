"""Safe bridge from Python Orchestrator (A00/A03) to local Node audit-engine with SSRF protection."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx


class AuditInputError(ValueError):
    pass


class AuditExecutionError(RuntimeError):
    pass


def validate_public_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise AuditInputError("URL must be a valid http(s) address")
    host = parsed.hostname.lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise AuditInputError(f"Blocked internal/local host: {host}")
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address | None = None
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is not None:
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise AuditInputError(f"Blocked non-public IP address: {host}")
    else:
        # Hostname, not literal IP; reject if it resolves to private/loopback when DNS is available
        try:
            for info in socket.getaddrinfo(host, None):
                resolved = ipaddress.ip_address(info[4][0])
                if resolved.is_private or resolved.is_loopback or resolved.is_link_local or resolved.is_reserved:
                    raise AuditInputError(f"Host resolves to non-public IP: {host}")
        except socket.gaierror:
            pass
    return parsed.geturl()


def safe_http_get(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
    max_redirects: int = 5,
) -> httpx.Response:
    """SSRF-safe HTTP GET validating the initial URL AND every redirect hop against private/internal IPs."""
    current = validate_public_url(url)
    for _ in range(max_redirects + 1):
        resp = httpx.get(
            current,
            headers=headers,
            timeout=timeout,
            follow_redirects=False,
        )
        if resp.status_code in (301, 302, 303, 307, 308):
            location = (resp.headers.get("location") or "").strip()
            if not location:
                return resp
            next_url = urljoin(current, location)
            current = validate_public_url(next_url)
            continue
        return resp
    raise AuditInputError(f"Too many HTTP redirects (> {max_redirects}) from {url}")


def run_node_audit(
    url: str,
    strategy: str = "mobile",
    out_dir: Path | None = None,
    timeout_sec: int = 150,
    audit_cli_path: Path | None = None,
) -> dict[str, Any]:
    clean_url = validate_public_url(url)
    repo_root = Path(__file__).resolve().parents[3]
    cli = audit_cli_path or (repo_root / "services" / "audit-engine" / "src" / "cli.js")
    if not cli.exists():
        raise AuditExecutionError(f"Audit engine CLI not found at {cli}")

    target_out = out_dir or (repo_root / "10_REPORTS" / "evidence" / "audits")
    target_out.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    cmd = ["node", str(cli), clean_url, "--strategy", strategy, "--out", str(target_out)]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise AuditExecutionError(f"Audit timed out after {timeout_sec}s") from exc

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise AuditExecutionError(f"Audit CLI exited {proc.returncode}: {err}")

    last_line = proc.stdout.strip().splitlines()[-1]
    meta = json.loads(last_line)
    json_path = Path(f"{meta['out']}.json")
    if not json_path.exists():
        raise AuditExecutionError(f"Expected audit JSON not found at {json_path}")
    report = json.loads(json_path.read_text(encoding="utf-8"))
    report["_files"] = {"json": str(json_path), "markdown": f"{meta['out']}.md"}
    return report


_AUDIT_UA = "ThietKeVIP-AuditBot/0.1 (+https://thietkevip.com)"


def _robots_allows(url: str, timeout: float = 5.0) -> tuple[bool, str]:
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    path = parsed.path or "/"
    try:
        r = safe_http_get(f"{origin}/robots.txt", headers={"user-agent": _AUDIT_UA}, timeout=timeout)
        if r.status_code >= 400:
            return True, f"robots.txt HTTP {r.status_code}"
        applies = False
        disallows: list[str] = []
        for raw in r.text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            k, v = line.split(":", 1)
            k, v = k.strip().lower(), v.strip()
            if k == "user-agent":
                applies = v == "*" or "thietkevip" in v.lower()
            elif applies and k == "disallow" and v:
                disallows.append(v)
        for d in disallows:
            if path.startswith(d):
                return False, f"Disallow {d}"
        return True, "allowed"
    except Exception as exc:
        return True, f"robots.txt unreachable: {exc}"


def _run_psi_python(url: str, strategy: str = "mobile") -> dict[str, Any]:
    key = (os.getenv("PSI_API_KEY") or "").strip()
    if not key:
        return {"skipped": True, "reason": "PSI_API_KEY not set"}
    params: list[tuple[str, str]] = [("url", url), ("strategy", strategy), ("key", key)]
    for cat in ("performance", "seo", "accessibility", "best-practices"):
        params.append(("category", cat))
    try:
        r = httpx.get(
            "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
            params=params,
            timeout=120.0,
        )
        if r.status_code != 200:
            return {"skipped": True, "reason": f"PSI HTTP {r.status_code}"}
        data = r.json()
        lr = data.get("lighthouseResult") or {}
        cats = lr.get("categories") or {}
        audits = lr.get("audits") or {}
        scores = {k: round((v.get("score") or 0) * 100) for k, v in cats.items() if isinstance(v, dict)}
        m = lambda aid: (audits.get(aid) or {}).get("displayValue") or "n/a"
        return {
            "strategy": strategy,
            "scores": scores,
            "metricsText": (
                f"LCP {m('largest-contentful-paint')}, "
                f"CLS {m('cumulative-layout-shift')}, "
                f"TBT {m('total-blocking-time')}, "
                f"FCP {m('first-contentful-paint')}"
            ),
            "fetchedAt": lr.get("fetchTime", ""),
        }
    except Exception as exc:
        return {"skipped": True, "reason": str(exc)}


def run_python_audit(url: str, strategy: str = "mobile") -> dict[str, Any]:
    """Pure-Python single-page audit fallback (for Cloud Run containers without Node CLI)."""
    clean_url = validate_public_url(url)
    allowed, robots_note = _robots_allows(clean_url)
    if not allowed:
        raise AuditExecutionError(f"Blocked by robots.txt: {robots_note}")

    try:
        resp = safe_http_get(clean_url, headers={"user-agent": _AUDIT_UA}, timeout=20.0)
    except Exception as exc:
        raise AuditExecutionError(f"Fetch failed: {exc}") from exc

    final_url = validate_public_url(str(resp.url))
    html = resp.text
    psi = _run_psi_python(final_url, strategy=strategy)

    findings: list[dict[str, Any]] = []
    if not final_url.startswith("https://"):
        findings.append({"id": "SEC-NO-HTTPS", "severity": "high", "title": "Site does not redirect to HTTPS"})
    if not re.search(r"<meta[^>]+name=[\"']viewport[\"']", html, re.I):
        findings.append({"id": "MOB-NO-VIEWPORT", "severity": "high", "title": "Missing mobile viewport meta tag"})
    title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if not title_m or not title_m.group(1).strip():
        findings.append({"id": "SEO-NO-TITLE", "severity": "high", "title": "Missing <title> tag"})
    if not re.search(r"<meta[^>]+name=[\"']description[\"']", html, re.I):
        findings.append({"id": "SEO-NO-META-DESC", "severity": "medium", "title": "Missing meta description"})
    if not re.search(r"<h1[\s>]", html, re.I):
        findings.append({"id": "SEO-NO-H1", "severity": "medium", "title": "Missing H1 heading"})
    if not re.search(r"(tel:|zalo\.me|mailto:|<form)", html, re.I):
        findings.append({"id": "CONV-NO-CTA", "severity": "medium", "title": "No clear contact CTA (tel/Zalo/form)"})

    if not psi.get("skipped") and isinstance(psi.get("scores"), dict):
        perf = psi["scores"].get("performance")
        if isinstance(perf, (int, float)) and perf < 60:
            findings.append({"id": "PERF-LOW-PSI", "severity": "high", "title": f"Low PageSpeed performance score ({perf}/100)"})
        elif isinstance(perf, (int, float)) and perf < 85:
            findings.append({"id": "PERF-MED-PSI", "severity": "medium", "title": f"Moderate PageSpeed performance score ({perf}/100)"})

    weights = {"high": 3, "medium": 2, "low": 1}
    opp_score = min(100, sum(weights.get(f["severity"], 1) * 5 for f in findings))
    audited_at = datetime.now(timezone.utc).isoformat()
    audit_id = hashlib.sha256(f"{final_url}{audited_at[:10]}".encode("utf-8")).hexdigest()[:16]
    return {
        "schema": "audit_report/v1",
        "audit_id": audit_id,
        "url": clean_url,
        "final_url": final_url,
        "http_status": resp.status_code,
        "server": resp.headers.get("server"),
        "audited_at": audited_at,
        "scope": "single_page",
        "robots": robots_note,
        "psi": psi,
        "findings": findings,
        "opportunity_score": opp_score,
        "created_by": "A03",
        "status": "needs_review",
        "_files": {"json": "", "markdown": ""},
    }


def run_audit_auto(url: str, strategy: str = "mobile") -> dict[str, Any]:
    """Use Node audit-engine when available locally; fall back to pure-Python audit in Cloud Run."""
    parents = Path(__file__).resolve().parents
    if len(parents) > 3:
        cli = parents[3] / "services" / "audit-engine" / "src" / "cli.js"
        if cli.exists() and shutil.which("node"):
            return run_node_audit(url=url, strategy=strategy)
    return run_python_audit(url=url, strategy=strategy)
