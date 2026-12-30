"""Tests for v0.20.0: Live WordPress Staging VPS Adapter (CyberPanel + lsphp83 + WP-CLI + Secret Vault)."""
from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.store import StateStore
from app.wp_vps_service import (
    VpsConfig,
    VpsExecResult,
    VpsGuardError,
    compute_staging_domain,
    derive_db_identifier,
    validate_staging_subdomain,
)

HEALTHY_VPS_STDOUT = """===DISK===
/dev/vda1 19456 10240 8192 56% /
===INODES===
/dev/vda1 1245184 350000 895184 29% /
===RAM===
1536 620
===PHP===
PHP 8.3.36 (cli) (built: Nov 19 2026) (NTS)
===DB===
mysql Ver 15.1 Distrib 10.5.16-MariaDB, for Linux (x86_64)
===WPCLI===
WP-CLI 2.12.0
===CYBERPANEL===
{"version":"2.3","build":1}
===SITES===
"[{\\"domain\\":\\"thietkevip.com\\"},{\\"domain\\":\\"demo.thietkevip.com\\"},{\\"domain\\":\\"stg-existing.thietkevip.com\\"}]"
"""

INODE_EXHAUSTED_VPS_STDOUT = """===DISK===
/dev/vda1 19456 17408 1536 92% /
===INODES===
/dev/vda1 1245184 1240284 4900 100% /
===RAM===
1536 602
===PHP===
PHP 8.3.36 (cli)
===DB===
mysql Ver 15.1 Distrib 10.5.16-MariaDB
===WPCLI===
WP-CLI 2.12.0
===CYBERPANEL===
{"version":"2.3","build":1}
===SITES===
"[{\\"domain\\":\\"thietkevip.com\\"}]"
"""

SAMPLE_WP_SQL = """-- MariaDB dump 10.5.16
CREATE TABLE `wp_options` (`option_id` bigint unsigned NOT NULL, `option_name` varchar(191));
INSERT INTO `wp_options` VALUES (1, 'siteurl');
CREATE TABLE `wp_posts` (`ID` bigint unsigned NOT NULL, `post_title` text);
INSERT INTO `wp_posts` VALUES (1, 'Trang chủ Công ty Cơ khí An Phát');
"""


def _fake_probe_ok(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": 200,
        "latency_ms": 95,
        "ssl_valid": True,
        "ssl_days_remaining": 82,
        "form_ok": True,
        "html": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Công ty Cơ khí An Phát — WordPress Staging</title></head>"
            "<body><h1>Giải Pháp Cơ Khí Chính Xác Chuẩn Công Nghiệp</h1>"
            "<p>Chuyên gia công cơ khí chính xác CNC, chế tạo máy công nghiệp và kết cấu thép cho nhà máy toàn quốc.</p>"
            "<form><input name='phone'/><button>Gửi yêu cầu</button></form></body></html>"
        ),
        "error": None,
    }


class FakeVpsRunner:
    def __init__(self, health_stdout: str = HEALTHY_VPS_STDOUT, sql_stdout: str = SAMPLE_WP_SQL) -> None:
        self.health_stdout = health_stdout
        self.sql_stdout = sql_stdout
        self.commands: list[tuple[str, str | None]] = []
        self.uploaded_files: dict[str, bytes] = {}

    def exec_command(self, command: str, *, timeout: int = 90, stdin_text: str | None = None) -> VpsExecResult:
        self.commands.append((command, stdin_text))
        if "===DISK===" in command:
            return VpsExecResult(0, self.health_stdout, "")
        if "WP_PROVISION_CORE_OK" in command:
            return VpsExecResult(0, "WP_PROVISION_CORE_OK\n", "")
        if "WP_THEME_ACTIVATED_OK" in command:
            return VpsExecResult(0, "WP_THEME_ACTIVATED_OK\n", "")
        if "db export -" in command:
            return VpsExecResult(0, self.sql_stdout, "")
        if "WP_VPS_CLEANUP_OK" in command:
            return VpsExecResult(0, "WP_VPS_CLEANUP_OK\n", "")
        return VpsExecResult(1, "", f"Unexpected command: {command[:80]}")

    def upload_files(self, remote_files: dict[str, bytes]) -> None:
        self.uploaded_files.update(remote_files)


def _test_vps_config() -> VpsConfig:
    return VpsConfig(
        host="45.251.114.211",
        port=22,
        user="root",
        ssh_key_pem="---FAKE-TEST-KEY---",
        host_key_sha256="a" * 64,
        staging_domain_suffix="thietkevip.com",
        staging_prefix="stg-",
    )


def test_staging_subdomain_strict_allowlist_protects_all_production_sites():
    assert validate_staging_subdomain("stg-cokhitantai.thietkevip.com") == "stg-cokhitantai.thietkevip.com"
    assert compute_staging_domain("cokhitantai.com") == "stg-cokhitantai.thietkevip.com"
    assert derive_db_identifier("stg-cokhitantai.thietkevip.com").startswith("stg_")

    # Production sites & injection attempts MUST all be blocked
    forbidden = [
        "thietkevip.com",
        "www.thietkevip.com",
        "demo.thietkevip.com",
        "solar.thietkevip.com",
        "8sfood.thietkevip.com",
        "linhkiensieure.com",
        "amadigiads.com",
        "stg-evil.otherdomain.com",
        "a.stg-nested.thietkevip.com",
        "stg-foo;rm -rf /.thietkevip.com",
        "stg-../etc.thietkevip.com",
        "stg-.thietkevip.com",
    ]
    for dom in forbidden:
        with pytest.raises(VpsGuardError):
            validate_staging_subdomain(dom)


def test_vps_health_guard_blocks_exhausted_inodes_before_any_mutation():
    runner = FakeVpsRunner(health_stdout=INODE_EXHAUSTED_VPS_STDOUT)
    store = StateStore()
    client = TestClient(create_app(
        store=store,
        qa_probe=_fake_probe_ok,
        vps_config=_test_vps_config(),
        vps_runner=runner,
    ))

    st = client.get("/vps/status")
    assert st.status_code == 200
    health = st.json()
    assert health["configured"] is True
    assert health["safe_to_provision"] is False
    assert health["inodes_free"] == 4900
    assert health["inodes_use_pct"] == 100
    assert any("Inodes" in b for b in health["blockers"])

    # Create WordPress project through Step 3 -> attempt VPS provision -> MUST BE BLOCKED 409!
    pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-GUARD-1",
        "customer_name": "Công ty TNHH An Toàn",
        "domain": "antoan.vn",
        "implementation_type": "wordpress",
    }).json()["project"]["id"]
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})

    before_cmds = len(runner.commands)
    prov = client.post(f"/workflows/wf08/wp-provision/{pid}", json={})
    assert prov.status_code == 409
    assert "Inodes" in prov.json()["detail"]
    # Only the read-only health check ran; zero mutating commands or SFTP uploads!
    assert len(runner.commands) == before_cmds + 1
    assert len(runner.uploaded_files) == 0


def test_wp_vps_e2e_provision_secret_vault_export_zip_and_cleanup():
    runner = FakeVpsRunner(health_stdout=HEALTHY_VPS_STDOUT)
    store = StateStore()
    client = TestClient(create_app(
        store=store,
        qa_probe=_fake_probe_ok,
        vps_config=_test_vps_config(),
        vps_runner=runner,
    ))

    # Verify health shows ONLY stg-* sites in managed_staging_sites (hides production sites from mutation list)
    health = client.get("/vps/status").json()
    assert health["safe_to_provision"] is True
    assert health["total_websites_count"] == 3
    assert health["managed_staging_sites"] == ["stg-existing.thietkevip.com"]

    # MariaDB 10.5.16 + PHP 8.3.36 compatibility passes wp-env-check
    env_ok = client.post("/workflows/wf08/wp-env-check", json={
        "php_version": "8.3.36",
        "db_engine": "mariadb",
        "db_version": "10.5.16",
        "plugins": ["litespeed-cache", "wpforms-lite"],
    }).json()
    assert env_ok["compatible"] is True

    # Onboard WordPress project -> Brief -> UX/UI -> Design Freeze
    pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-ANPHAT-WP",
        "customer_name": "Công ty TNHH Cơ khí An Phát",
        "domain": "cokhianphat.vn",
        "implementation_type": "wordpress",
    }).json()["project"]["id"]
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})

    # 1. Provision WordPress Staging on VPS
    prov = client.post(f"/workflows/wf08/wp-provision/{pid}", json={})
    assert prov.status_code == 200, prov.text
    pdata = prov.json()
    assert pdata["staging_domain"] == "stg-cokhianphat.thietkevip.com"
    assert pdata["staging_url"] == "https://stg-cokhianphat.thietkevip.com"
    assert any(p.endswith("/front-page.php") for p in runner.uploaded_files)
    assert any(p.endswith("/theme.json") for p in runner.uploaded_files)

    # Verify generated password was passed ONLY via stdin JSON (never in command argv or stored plaintext in project)
    prov_cmd, prov_stdin = next((c, s) for c, s in runner.commands if "WP_PROVISION_CORE_OK" in c)
    assert prov_stdin is not None
    stdin_cfg = json.loads(prov_stdin)
    wp_pass = stdin_cfg["wp_admin_pass"]
    assert len(wp_pass) >= 16
    assert wp_pass not in prov_cmd
    proj_dump_str = json.dumps(pdata["project"])
    assert wp_pass not in proj_dump_str

    # Verify One-Time Secret Link reveals exact wp_admin_pass once and then self-destructs!
    share_path = pdata["one_time_secret"]["share_path"]
    sec_id, unlock_key = share_path.split("/handover-secret/")[1].split("#k=")
    rev1 = client.post(f"/handover-secret/{sec_id}/reveal", json={"unlock_key": unlock_key})
    assert rev1.status_code == 200
    assert rev1.json()["credentials"]["admin_password"] == wp_pass
    assert rev1.json()["credentials"]["admin_username"] == "quantri_tkv"
    rev2 = client.post(f"/handover-secret/{sec_id}/reveal", json={"unlock_key": unlock_key})
    assert rev2.status_code == 410  # burned forever!

    # 2. QA Pass + Founder G3 Approve
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa["passed"] is True
    client.post(
        f"/approvals/{qa['qa_report']['prod_deploy_approval_id']}/decide",
        json={"actor": "founder", "decision": "approved"},
    )

    # 3. Export real WP DB from VPS & Package Handover ZIP -> database_included=True!
    exp = client.post(f"/projects/{pid}/wp-export-db")
    assert exp.status_code == 200, exp.text
    assert exp.json()["sql_verification"]["tables_detected"] == 2

    pkg = client.post(f"/projects/{pid}/handover-package")
    assert pkg.status_code == 200, pkg.text
    assert pkg.json()["package"]["database_included"] is True
    dl = client.get(pkg.json()["download_path"])
    assert dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        assert "website-handover/database/website.sql" in zf.namelist()
        assert "Cơ khí An Phát" in zf.read("website-handover/database/website.sql").decode("utf-8")

    # 4. Cleanup safety checks: blocks production domain (403) and mismatched staging domain (409), allows exact stg-* (200)
    assert client.post(f"/projects/{pid}/wp-cleanup-staging", json={"confirm_domain": "demo.thietkevip.com"}).status_code == 403
    assert client.post(f"/projects/{pid}/wp-cleanup-staging", json={"confirm_domain": "stg-other.thietkevip.com"}).status_code == 409

    clean = client.post(f"/projects/{pid}/wp-cleanup-staging", json={"confirm_domain": "stg-cokhianphat.thietkevip.com"})
    assert clean.status_code == 200, clean.text
    assert clean.json()["deleted_domain"] == "stg-cokhianphat.thietkevip.com"
    assert clean.json()["dropped_db"].startswith("stg_")


def test_vps_endpoints_locked_behind_founder_auth_and_deny_scheduler_oidc():
    def fake_oidc(token: str, audience: str) -> dict[str, Any]:
        return {
            "iss": "https://accounts.google.com",
            "aud": audience,
            "email": "sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com",
            "email_verified": True,
        }

    app = create_app(
        store=StateStore(),
        qa_probe=_fake_probe_ok,
        auth_mode="app_auth",
        signing_secret="super-strong-signing-secret-v20-vps-auth",
        oidc_verifier=fake_oidc,
        vps_config=_test_vps_config(),
        vps_runner=FakeVpsRunner(),
    )
    client = TestClient(app)

    # Unauthenticated -> 401
    assert client.get("/vps/status").status_code == 401
    assert client.post("/workflows/wf08/wp-provision/PRJ-1", json={}).status_code == 401
    assert client.post("/projects/PRJ-1/wp-export-db", json={}).status_code == 401
    assert client.post("/projects/PRJ-1/wp-cleanup-staging", json={"confirm_domain": "stg-a.thietkevip.com"}).status_code == 401

    # Scheduler OIDC token CANNOT access VPS routes either (strict least privilege!)
    hdrs = {"Authorization": "Bearer any-scheduler-token"}
    assert client.get("/vps/status", headers=hdrs).status_code == 401
    assert client.post("/workflows/wf08/wp-provision/PRJ-1", headers=hdrs, json={}).status_code == 401


def test_signed_https_vps_agent_ed25519_verification_replay_and_e2e():
    import importlib.util
    from pathlib import Path
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from app.wp_vps_service import HttpsAgentVpsClient, sign_agent_request

    # Load actual VPS Agent module to verify exact cryptographic compatibility!
    agent_path = Path(__file__).resolve().parents[1] / "scripts" / "tkv_vps_agent.py"
    spec = importlib.util.spec_from_file_location("tkv_vps_agent", agent_path)
    agent_mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(agent_mod)

    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.OpenSSH,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    agent_mod._PUBKEY = priv.public_key()
    agent_mod._SEEN_NONCES.clear()

    # 1. Valid Ed25519 signature passes agent verification; replay & tampered body are rejected!
    body = b'{"staging_domain":"stg-demo.thietkevip.com"}'
    hdrs = sign_agent_request("POST", "/v1/export-db", body, priv_pem)
    ok, reason = agent_mod.verify_signed_request("POST", "/v1/export-db", hdrs, body)
    assert ok is True, reason

    # Same nonce replayed -> MUST fail
    ok_rep, reason_rep = agent_mod.verify_signed_request("POST", "/v1/export-db", hdrs, body)
    assert ok_rep is False and "Replay" in reason_rep

    # Tampered body with fresh nonce -> MUST fail
    hdrs2 = sign_agent_request("POST", "/v1/export-db", body, priv_pem)
    ok_tamp, reason_tamp = agent_mod.verify_signed_request("POST", "/v1/export-db", hdrs2, body + b" ")
    assert ok_tamp is False and "signature" in reason_tamp.lower()

    # 2. Full orchestrator flow via HttpsAgentVpsClient
    seen_calls: list[tuple[str, str]] = []

    def fake_https_transport(method: str, url: str, headers: dict[str, str], req_body: bytes, timeout: int):
        path = "/" + url.split("://", 1)[1].split("/", 1)[1]
        v_ok, v_reason = agent_mod.verify_signed_request(method, path, headers, req_body)
        assert v_ok is True, f"Agent rejected signature: {v_reason}"
        seen_calls.append((method, path))
        if path == "/v1/health":
            return 200, {
                "configured": True,
                "reachable": True,
                "transport": "signed_https_agent",
                "disk_total_mb": 19456,
                "disk_used_mb": 14000,
                "disk_avail_mb": 4096,
                "disk_use_pct": 78,
                "inodes_total": 1200000,
                "inodes_used": 342000,
                "inodes_free": 875000,
                "inodes_use_pct": 29,
                "ram_total_mb": 1536,
                "ram_avail_mb": 620,
                "php_version": "8.3.36",
                "db_engine": "mariadb",
                "db_version": "10.5.16",
                "wp_cli_version": "2.12.0",
                "cyberpanel_version": "2.3 (build 1)",
                "total_websites_count": 18,
                "managed_staging_sites": [],
                "safe_to_provision": True,
                "blockers": [],
                "warnings": [],
            }
        if path == "/v1/provision":
            data = json.loads(req_body.decode("utf-8"))
            assert data["staging_domain"] == "stg-agentdemo.thietkevip.com"
            assert "front-page.php" in data["theme_files"]
            return 200, {"ok": True, "staging_domain": data["staging_domain"]}
        if path == "/v1/export-db":
            return 200, {"ok": True, "sql_content": SAMPLE_WP_SQL}
        if path == "/v1/cleanup":
            return 200, {"ok": True}
        return 404, {"error": "not found"}

    cfg = VpsConfig(
        host="45.251.114.211",
        agent_url="https://vps-agent.thietkevip.com",
        ssh_key_pem=priv_pem,
        staging_domain_suffix="thietkevip.com",
        staging_prefix="stg-",
    )
    agent_client = HttpsAgentVpsClient(cfg, transport_fn=fake_https_transport)
    client = TestClient(create_app(
        store=StateStore(),
        qa_probe=_fake_probe_ok,
        vps_config=cfg,
        vps_agent_client=agent_client,
    ))

    st = client.get("/vps/status")
    assert st.status_code == 200
    assert st.json()["transport"] == "signed_https_agent"
    assert st.json()["safe_to_provision"] is True

    pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-AGENT-1",
        "customer_name": "Công ty TNHH Agent Demo",
        "domain": "agentdemo.vn",
        "implementation_type": "wordpress",
    }).json()["project"]["id"]
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})

    assert client.post(f"/workflows/wf08/wp-provision/{pid}", json={}).status_code == 200
    assert client.post(f"/projects/{pid}/wp-export-db").status_code == 200
    assert client.post(f"/projects/{pid}/wp-cleanup-staging", json={"confirm_domain": "stg-agentdemo.thietkevip.com"}).status_code == 200
    assert [p for _, p in seen_calls] == ["/v1/health", "/v1/health", "/v1/provision", "/v1/export-db", "/v1/cleanup"]


def test_v21_doc_formatting_and_purge_simulations_preserves_real_data():
    from app.crm_doc_viewer import _inline_md

    # 1. Bold URLs must NEVER leak literal `**`, and relative /projects/.../docs/... paths become clickable links
    bold_url_html = _inline_md("Mở trang quản trị **https://demo.vn/wp-admin** ngay.")
    assert "**" not in bold_url_html
    assert '<strong><a href="https://demo.vn/wp-admin"' in bold_url_html

    rel_doc_html = _inline_md("Kế hoạch: /projects/PRJ-123/docs/brief · Giao diện: /projects/PRJ-123/docs/ux-ui")
    assert 'href="/projects/PRJ-123/docs/brief"' in rel_doc_html
    assert 'href="/projects/PRJ-123/docs/ux-ui"' in rel_doc_html

    # 2. Purge simulations deletes ONLY is_simulation records, preserving real projects & thietkevip.com checks!
    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=_fake_probe_ok))

    real_pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-REAL-KEEP",
        "customer_name": "Công ty Thật B2B",
        "domain": "realclient.vn",
        "is_simulation": False,
    }).json()["project"]["id"]
    sim_pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-SIM-PURGE",
        "customer_name": "Công ty Mô Phỏng Xóa",
        "domain": "simpurge.vn",
        "is_simulation": True,
    }).json()["project"]["id"]

    # Check UX/UI doc includes MÔ PHỎNG banner & zero CSS jargon (WOFF2 / font-display)
    client.post(f"/projects/{sim_pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{sim_pid}", json={})
    ux_html = client.get(f"/projects/{sim_pid}/docs/ux-ui").text
    assert "HỒ SƠ MÔ PHỎNG" in ux_html
    assert "WOFF2" not in ux_html
    assert "font-display" not in ux_html

    # Seed agency maintenance + simulation maintenance + simulation CR + simulation secret
    client.post("/workflows/wf10/maintenance-check", json={"project_id": "INTERNAL-TKV", "url": "https://thietkevip.com"})
    client.post("/workflows/wf10/maintenance-check", json={"project_id": sim_pid, "url": "https://simpurge.vn"})
    client.post("/stage4/change-requests", json={"project_id": sim_pid, "request_summary": "CR mô phỏng cần xóa", "est_hours": 1})
    client.post(f"/projects/{sim_pid}/handover-secret", json={"admin_password": "SimSecretPassword123!"})

    res = client.post("/ops/purge-simulations")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["deleted"]["projects"] == 1
    assert body["deleted"]["change_requests"] == 1
    assert body["deleted"]["handover_secrets"] == 1
    assert body["deleted"]["maintenance_checks"] == 1
    assert sim_pid in body["purged_project_ids"]

    # Real project & agency thietkevip.com check remain 100% intact!
    assert client.get(f"/projects/{real_pid}").status_code == 200
    assert client.get(f"/projects/{sim_pid}").status_code == 404
    maint_items = client.get("/maintenance").json()["checks"]
    assert len(maint_items) == 1 and maint_items[0]["project_id"] == "INTERNAL-TKV"


