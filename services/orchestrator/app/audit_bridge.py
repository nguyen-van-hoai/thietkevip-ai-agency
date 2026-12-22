"""Safe bridge from Python Orchestrator (A00/A03) to local Node audit-engine with SSRF protection."""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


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
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise AuditInputError(f"Blocked non-public IP address: {host}")
    except ValueError:
        # Hostname, not literal IP; reject if it resolves to private/loopback when DNS is available
        try:
            for info in socket.getaddrinfo(host, None):
                resolved = ipaddress.ip_address(info[4][0])
                if resolved.is_private or resolved.is_loopback or resolved.is_link_local or resolved.is_reserved:
                    raise AuditInputError(f"Host resolves to non-public IP: {host}")
        except socket.gaierror:
            pass
    return parsed.geturl()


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
