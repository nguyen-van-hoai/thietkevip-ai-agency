"""Tests for v0.19.0: Multi-page Custom Static Builder, WP-CLI Adapter/SQL Attach, Scheduled Sweep, Cleanup & Static Split."""
from __future__ import annotations

import io
import zipfile
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.custom_builder import verify_custom_site_links
from app.delivery_service import default_qa_probe
from app.handover_secret_service import HandoverSecretCreateRequest
from app.main import create_app
from app.store import StateStore


def _fake_probe_ok(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": 200,
        "latency_ms": 115,
        "ssl_valid": True,
        "ssl_days_remaining": 65,
        "form_ok": True,
        "html": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Website Doanh Nghiệp Chuẩn B2B</title></head>"
            "<body><h1>Giải Pháp Công Nghiệp Chính Xác Cho Doanh Nghiệp</h1>"
            "<p>Chuyên thiết kế, sản xuất và bảo trì hệ thống máy móc công nghiệp chất lượng cao phục vụ nhà máy trên toàn quốc.</p>"
            "<form><input name='phone'/><button>Nhận báo giá</button></form></body></html>"
        ),
        "error": None,
    }


def _fake_probe_ssl_warn(url: str, **_kwargs):
    d = _fake_probe_ok(url)
    if "warnweb.vn" in url:
        d["ssl_days_remaining"] = 7
        d["form_ok"] = False
    return d


def test_multipage_custom_static_zip_and_link_verification():
    # Direct link-verifier catches broken internal relative links
    ok, errs = verify_custom_site_links({
        "dist/index.html": '<a href="missing-page.html">Broken</a>',
    })
    assert ok is False and any("missing-page.html" in e for e in errs)

    def hybrid_probe(url: str, **kwargs):
        if url.startswith("/projects/") or url.startswith("/stage1/"):
            return default_qa_probe(url, **kwargs)
        return _fake_probe_ok(url, **kwargs)

    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=hybrid_probe))
    store.put_demo_pack("DEMO-MULTI-1", {
        "id": "DEMO-MULTI-1",
        "version": 1,
        "domain": "datviet.vn",
        "status": "approved_to_send",
        "profile": {"site_name": "Đất Việt Corp", "phones": ["0908555666"], "emails": ["info@datviet.vn"]},
        "content": {"brand_name": "Công ty Cổ phần Đất Việt"},
        "html_content": _fake_probe_ok("https://datviet.vn")["html"],
        "created_at": "2026-12-30T01:00:00Z",
    })

    cfg = client.post("/stage1/demo-packs/DEMO-MULTI-1/approve-and-configure", json={
        "implementation_type": "custom_web",
        "contract_id": "HD-DATVIET-01",
        "customer_name": "Công ty Cổ phần Đất Việt",
        "domain": "datviet.vn",
        "contact_phone": "0908555666",
        "contact_email": "info@datviet.vn",
    }).json()
    pid = cfg["project"]["id"]

    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})
    client.post(f"/workflows/wf08/staging-build/{pid}", json={"implementation_type": "custom_web", "source_demo_pack_id": "DEMO-MULTI-1"})
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa["passed"] is True
    client.post(f"/approvals/{qa['qa_report']['prod_deploy_approval_id']}/decide", json={"actor": "founder", "decision": "approved"})

    pkg = client.post(f"/projects/{pid}/handover-package")
    assert pkg.status_code == 200, pkg.text
    meta = pkg.json()["package"]
    assert "multipage_internal_links_verified" in meta["checks_passed"]

    dl = client.get(pkg.json()["download_path"])
    assert dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        names = set(zf.namelist())
        for req_page in (
            "website-handover/dist/index.html",
            "website-handover/dist/gioi-thieu.html",
            "website-handover/dist/san-pham.html",
            "website-handover/dist/du-an.html",
            "website-handover/dist/lien-he.html",
            "website-handover/dist/assets/styles.css",
            "website-handover/dist/sitemap.xml",
            "website-handover/dist/robots.txt",
        ):
            assert req_page in names
        assert "0908555666" in zf.read("website-handover/dist/lien-he.html").decode("utf-8")


def test_wp_env_check_and_sql_attach_into_handover_zip():
    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=_fake_probe_ok))

    # Rejects outdated PHP / disallowed plugins
    bad_env = client.post("/workflows/wf08/wp-env-check", json={
        "php_version": "7.4",
        "db_engine": "mysql",
        "db_version": "5.7",
        "plugins": ["litespeed-cache", "nulled-sketchy-plugin"],
    }).json()
    assert bad_env["compatible"] is False
    assert len(bad_env["issues"]) == 3

    good_env = client.post("/workflows/wf08/wp-env-check", json={
        "php_version": "8.3",
        "db_engine": "mariadb",
        "db_version": "10.11",
        "plugins": ["litespeed-cache", "wpforms-lite"],
    }).json()
    assert good_env["compatible"] is True

    # Create WordPress project -> QA -> G3 Approve
    pid = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-WP-SQL-1",
        "customer_name": "Công ty TNHH WP SQL",
        "domain": "wpsql.vn",
        "implementation_type": "wordpress",
    }).json()["project"]["id"]
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})
    client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": "https://staging.wpsql.vn"})
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    client.post(f"/approvals/{qa['qa_report']['prod_deploy_approval_id']}/decide", json={"actor": "founder", "decision": "approved"})

    # Attaching SQL containing a leaked Google API key MUST fail (400)
    bad_sql = client.post(f"/projects/{pid}/wp-sql-attach", json={
        "sql_content": "CREATE TABLE wp_options (id INT); INSERT INTO wp_options VALUES ('AIzaSyLeakedTestKey1234567890123456');",
    })
    assert bad_sql.status_code == 400

    # Attaching clean SQL dump -> Handover ZIP includes `database/website.sql` & scripts & database_included=True!
    clean_sql = (
        "-- WordPress sanitized dump\n"
        "CREATE TABLE `wp_posts` (`ID` bigint NOT NULL, `post_title` text);\n"
        "INSERT INTO `wp_posts` VALUES (1, 'Trang chu WP SQL');\n"
    )
    ok_sql = client.post(f"/projects/{pid}/wp-sql-attach", json={"sql_content": clean_sql})
    assert ok_sql.status_code == 200
    assert ok_sql.json()["sql_verification"]["tables_detected"] == 1

    pkg = client.post(f"/projects/{pid}/handover-package")
    assert pkg.status_code == 200, pkg.text
    meta = pkg.json()["package"]
    assert meta["database_included"] is True
    assert "wp_cli_scripts_verified" in meta["checks_passed"]

    dl = client.get(pkg.json()["download_path"])
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        names = set(zf.namelist())
        assert "website-handover/database/website.sql" in names
        assert "website-handover/scripts/provision-wp-staging.sh" in names
        assert "website-handover/scripts/migrate-domain.sh" in names
        assert "--dry-run" in zf.read("website-handover/scripts/migrate-domain.sh").decode("utf-8")


def test_scheduled_maintenance_sweep_and_expired_cleanup():
    store = StateStore()
    app = create_app(store=store, maintenance_probe=_fake_probe_ssl_warn, qa_probe=_fake_probe_ok)
    client = TestClient(app)

    # Create 1 real handed-over project (warnweb.vn) & 1 simulation project (simweb.vn)
    for cid, dom, is_sim in [("HD-SW-REAL", "warnweb.vn", False), ("HD-SW-SIM", "simweb.vn", True)]:
        pid = client.post("/workflows/wf05/onboard", json={
            "contract_id": cid, "customer_name": dom, "domain": dom, "is_simulation": is_sim,
        }).json()["project"]["id"]
        client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
        client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
        client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})
        client.post(f"/workflows/wf08/staging-build/{pid}", json={"staging_url": f"https://staging.{dom}"})
        qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
        client.post(f"/approvals/{qa['qa_report']['prod_deploy_approval_id']}/decide", json={"actor": "founder", "decision": "approved"})
        client.post(f"/projects/{pid}/handover", json={"production_url": f"https://{dom}"})

    # Sweep with include_simulations=False checks thietkevip.com + warnweb.vn (skips simweb.vn)
    sw = client.post("/workflows/wf10/scheduled-sweep", json={"include_simulations": False})
    assert sw.status_code == 200
    body = sw.json()
    assert body["checked_count"] == 2
    assert body["ok_count"] == 1
    assert (body["warning_count"] + body["incident_count"]) == 1
    assert any(a["domain"] == "warnweb.vn" for a in body["alerts"])

    # Seed 1 expired handover secret + 1 expired demo pack -> cleanup scrubs both
    sec = app.state.handover_secrets.create_secret(
        project_id="PRJ-EXP",
        domain="exp.vn",
        customer_name="Exp",
        implementation_type="wordpress",
        is_simulation=False,
        req=HandoverSecretCreateRequest(admin_password="ExpiredPassword123!"),
    )
    sid = sec["secret_id"]
    sdoc = store.get_handover_secret(sid)
    sdoc["expires_at"] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    store.put_handover_secret(sid, sdoc)

    store.put_demo_pack("DEMO-EXPIRED-1", {
        "id": "DEMO-EXPIRED-1",
        "domain": "exp.vn",
        "status": "approved_to_send",
        "expires_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        "created_at": "2026-11-01T00:00:00Z",
    })

    cl = client.post("/ops/cleanup-expired")
    assert cl.status_code == 200
    assert cl.json()["secrets_scrubbed"] == 1
    assert cl.json()["demos_expired"] == 1
    assert store.get_handover_secret(sid)["crypto"] is None
    assert store.get_handover_secret(sid)["status"] == "expired"
    assert store.get_demo_pack("DEMO-EXPIRED-1")["status"] == "expired"


def test_modular_static_assets_locked_behind_app_auth():
    store = StateStore()
    app = create_app(
        store=store,
        maintenance_probe=_fake_probe_ok,
        qa_probe=_fake_probe_ok,
        auth_mode="app_auth",
        signing_secret="super-strong-signing-secret-v19-static-check",
        founder_api_key="founder-key-v19",
    )
    client = TestClient(app)
    # Unauthenticated cannot fetch crm.js, crm.css, or ops sweep endpoints
    assert client.get("/static/crm.js").status_code == 401
    assert client.get("/static/crm.css").status_code == 401
    assert client.post("/workflows/wf10/scheduled-sweep", json={}).status_code == 401
    assert client.post("/ops/cleanup-expired", json={}).status_code == 401

    # Authenticated Founder session fetches index.html + static CSS/JS cleanly
    assert client.post("/auth/setup-password", json={
        "email": "vanhoai@gmail.com",
        "password": "StrongFounder2026!",
        "confirm_password": "StrongFounder2026!",
    }).status_code == 200
    idx = client.get("/")
    assert idx.status_code == 200
    assert '/static/crm.css?v=0.20.0' in idx.text
    assert '/static/crm.js?v=0.20.0' in idx.text
    assert client.get("/static/crm.css").status_code == 200
    js = client.get("/static/crm.js")
    assert js.status_code == 200
    assert "runScheduledMaintenanceSweep" in js.text


def test_scheduler_oidc_strictly_scoped_to_ops_endpoints():
    def fake_oidc(token: str, audience: str):
        if token == "valid-sa-token":
            return {
                "iss": "https://accounts.google.com",
                "aud": audience,
                "email": "sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com",
                "email_verified": True,
            }
        if token == "wrong-sa-token":
            return {
                "iss": "https://accounts.google.com",
                "aud": audience,
                "email": "attacker@other-project.iam.gserviceaccount.com",
                "email_verified": True,
            }
        raise ValueError("Invalid token")

    app = create_app(
        store=StateStore(),
        maintenance_probe=_fake_probe_ok,
        qa_probe=_fake_probe_ok,
        auth_mode="app_auth",
        signing_secret="super-strong-signing-secret-v191-oidc-check",
        oidc_verifier=fake_oidc,
    )
    client = TestClient(app)

    # Wrong SA / invalid token rejected (401)
    assert client.post(
        "/workflows/wf10/scheduled-sweep",
        headers={"Authorization": "Bearer wrong-sa-token"},
        json={},
    ).status_code == 401

    # Valid scheduler SA token works ONLY on scheduled-sweep & cleanup-expired
    sw = client.post(
        "/workflows/wf10/scheduled-sweep",
        headers={"Authorization": "Bearer valid-sa-token"},
        json={"include_simulations": False},
    )
    assert sw.status_code == 200 and sw.json()["checked_count"] == 1
    cl = client.post(
        "/ops/cleanup-expired",
        headers={"Authorization": "Bearer valid-sa-token"},
    )
    assert cl.status_code == 200

    # Valid scheduler SA token CANNOT access non-scheduler CRM/admin endpoints (least privilege!)
    assert client.get(
        "/dashboard/full",
        headers={"Authorization": "Bearer valid-sa-token"},
    ).status_code == 401
    assert client.post(
        "/workflows/wf05/onboard",
        headers={"Authorization": "Bearer valid-sa-token"},
        json={"contract_id": "X", "domain": "x.vn"},
    ).status_code == 401
