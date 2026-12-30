"""Tests for v0.18.0: SSRF redirect guard, persistent rate-limit, N+1 fix, Blueprint/Form, Dual Scoring & ZIP Packager."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from app.audit_bridge import AuditInputError, safe_http_get
from app.auth import FounderAuthManager
from app.crm_models import LeadIngestRequest, LeadNiche
from app.delivery_service import default_qa_probe
from app.handover_secret_service import HandoverSecretCreateRequest, HandoverSecretService
from app.main import create_app
from app.store import StateStore


def _fake_probe_ok(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": 200,
        "latency_ms": 110,
        "ssl_valid": True,
        "ssl_days_remaining": 90,
        "form_ok": True,
        "html": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Website Doanh Nghiệp B2B</title></head>"
            "<body><h1>Giải Pháp Công Nghiệp Chính Xác B2B Toàn Quốc</h1>"
            "<p>Chuyên gia công, lắp đặt và bảo trì hệ thống dây chuyền công nghiệp đạt chuẩn chất lượng cho nhà máy và doanh nghiệp sản xuất.</p>"
            "<form><input name='phone'/><button>Nhận báo giá</button></form></body></html>"
        ),
        "error": None,
    }


def test_ssrf_redirect_guard_blocks_metadata_and_loopback(monkeypatch):
    def fake_get(url, **_kwargs):
        if "public-redir.example" in url:
            return httpx.Response(
                302,
                headers={"Location": "http://169.254.169.254/latest/meta-data/"},
                request=httpx.Request("GET", url),
            )
        if "loop-redir.example" in url:
            return httpx.Response(
                302,
                headers={"Location": "https://loop-redir.example/next"},
                request=httpx.Request("GET", url),
            )
        return httpx.Response(200, text="ok", request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    with pytest.raises(AuditInputError, match="Blocked non-public IP"):
        safe_http_get("https://public-redir.example/")

    with pytest.raises(AuditInputError, match="Too many HTTP redirects"):
        safe_http_get("https://loop-redir.example/", max_redirects=3)


def test_persistent_rate_limit_survives_cold_start():
    store = StateStore()
    mgr1 = FounderAuthManager(
        store=store,
        auth_mode="app_auth",
        signing_secret="test-signing-secret-at-least-32-chars",
    )
    mgr1.setup_initial_password("vanhoai@gmail.com", "StrongPass2026!", "StrongPass2026!")

    for _ in range(5):
        ok, _, status = mgr1.authenticate_credentials("vanhoai@gmail.com", "WrongPass999!", "203.0.113.55")
        assert ok is False and status == 401

    # Simulate Cloud Run cold start -> brand-new manager with empty in-memory dict sharing same store
    mgr2 = FounderAuthManager(
        store=store,
        auth_mode="app_auth",
        signing_secret="test-signing-secret-at-least-32-chars",
    )
    ok2, msg2, status2 = mgr2.authenticate_credentials("vanhoai@gmail.com", "StrongPass2026!", "203.0.113.55")
    assert ok2 is False and status2 == 429 and "quá 5 lần" in msg2

    # Same cold-start persistence check for HandoverSecretService
    svc1 = HandoverSecretService(store=store, server_pepper="pepper-secret-32-chars-minimum-ok")
    sec = svc1.create_secret(
        project_id="PRJ-RL-1",
        domain="example.vn",
        customer_name="Test",
        implementation_type="wordpress",
        is_simulation=False,
        req=HandoverSecretCreateRequest(admin_password="TempPassword123!"),
    )
    sid = sec["secret_id"]
    for _ in range(8):
        with pytest.raises(Exception):
            svc1.reveal_once(sid, "bad-key-0123456789abcdef", client_ip="203.0.113.99")

    svc2 = HandoverSecretService(store=store, server_pepper="pepper-secret-32-chars-minimum-ok")
    with pytest.raises(Exception, match="quá nhiều lần"):
        svc2.reveal_once(sid, sec["share_path"].split("#k=")[1], client_ip="203.0.113.99")


def test_dashboard_eliminates_n_plus_1_and_supports_gzip():
    class CountingStore(StateStore):
        def __init__(self):
            super().__init__()
            self.per_project_secret_calls = 0
            self.batch_secret_calls = 0
            self.demo_summary_calls = 0

        def list_handover_secrets_for_project(self, project_id: str):
            self.per_project_secret_calls += 1
            return super().list_handover_secrets_for_project(project_id)

        def all_handover_secrets_summary(self):
            self.batch_secret_calls += 1
            return super().all_handover_secrets_summary()

        def all_demo_packs_summary(self):
            self.demo_summary_calls += 1
            return super().all_demo_packs_summary()

    store = CountingStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=_fake_probe_ok))
    for i in range(4):
        client.post("/workflows/wf05/onboard", json={
            "contract_id": f"HD-N1-{i}",
            "customer_name": f"Company {i}",
            "domain": f"co{i}.vn",
        })

    resp = client.get("/dashboard/full", headers={"Accept-Encoding": "gzip"})
    assert resp.status_code == 200
    assert resp.json()["version"] == "0.21.0"
    assert store.per_project_secret_calls == 0
    assert store.batch_secret_calls == 1
    assert store.demo_summary_calls == 1


def test_dual_scoring_and_lead_dismiss():
    store = StateStore()
    app = create_app(store=store, audit_runner=lambda url, strategy="mobile": {
        "audit_id": "AUD-SCORE-1",
        "url": url,
        "final_url": url,
        "http_status": 200,
        "opportunity_score": 18,
        "findings": [{"id": "TECH-STALE-COPYRIGHT", "severity": "low", "title": "Old copyright"}],
        "psi": {"skipped": True, "reason": "test"},
        "extracted": {"mailtoLinks": ["info@scoreco.vn"], "telLinks": ["0908111222"]},
    })
    client = TestClient(app)
    ing = client.post("/leads", json={
        "legal_name": "Công ty TNHH ScoreCo",
        "website": "https://scoreco.vn",
        "niche": "san_xuat_b2b",
        "province": "TP.HCM",
        "source_url": "https://scoreco.vn",
    }).json()
    lid = ing["lead"]["id"]

    qual = client.post(f"/leads/{lid}/qualify", json={"run_audit": True}).json()
    lead = qual["lead"]
    assert lead["website_quality_score"] == 40  # 100 - (18/30)*100
    assert lead["score"] > 0
    assert len(lead["score_breakdown"]["opportunity_reasons"]) >= 2

    dis = client.post(f"/leads/{lid}/dismiss", json={
        "reason": "Website khách mới nâng cấp tháng trước",
        "revisit_date": "2027-06-01",
    })
    assert dis.status_code == 200
    dis_lead = dis.json()
    assert dis_lead["status"] == "disqualified"
    assert dis_lead["dismiss_reason"] == "Website khách mới nâng cấp tháng trước"
    assert dis_lead["follow_up_date"] == "2027-06-01"


def test_blueprint_smart_form_and_verified_zip_handover_custom_and_wp():
    def hybrid_probe(url: str, **kwargs):
        if url.startswith("/projects/") or url.startswith("/stage1/"):
            return default_qa_probe(url, **kwargs)
        return _fake_probe_ok(url, **kwargs)

    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=hybrid_probe))

    # Seed an approved Stage 1 Demo Pack for Custom Web
    store.put_demo_pack("DEMO-BP-CUSTOM", {
        "id": "DEMO-BP-CUSTOM",
        "version": 2,
        "domain": "kimloai.vn",
        "niche": "san_xuat_b2b",
        "status": "approved_to_send",
        "layout_style": "industrial_bold",
        "color_override": "navy",
        "profile": {"site_name": "Kim Loại Việt", "phones": ["0908123456"], "emails": ["sales@kimloai.vn"], "address": "Bình Dương"},
        "content": {"brand_name": "Công ty TNHH Kim Loại Việt", "hero_title": "Gia công CNC chuẩn xác"},
        "html_content": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='robots' content='noindex, nofollow'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Kim Loại Việt — Gia công CNC</title></head>"
            "<body><h1>Gia công cơ khí CNC chính xác Kim Loại Việt</h1>"
            "<p>Chuyên sản xuất linh kiện cơ khí chính xác, đạt chuẩn ISO 9001 phục vụ nhà máy FDI tại Bình Dương và toàn quốc.</p>"
            "<form><input name='phone'/><button>Nhận báo giá</button></form></body></html>"
        ),
        "created_at": "2026-12-30T01:00:00Z",
    })

    # 1. Fetch 3-group Smart Implementation Form
    form = client.get("/stage1/demo-packs/DEMO-BP-CUSTOM/implementation-form?implementation_type=custom_web")
    assert form.status_code == 200
    fdata = form.json()
    assert fdata["blueprint"]["company"]["phone"] == "0908123456"
    assert len(fdata["groups"]["auto_filled"]) >= 5
    assert len(fdata["groups"]["needs_confirmation"]) >= 3
    assert len(fdata["groups"]["needs_input"]) >= 3

    # 2. Approve & Configure (Idempotent!)
    cfg_payload = {
        "implementation_type": "custom_web",
        "contract_id": "HD-KIMLOAI-01",
        "customer_name": "Công ty TNHH Kim Loại Việt",
        "domain": "kimloai.vn",
        "contact_phone": "0908123456",
        "contact_email": "sales@kimloai.vn",
        "hosting_provider": "Firebase Hosting",
        "domain_registrar": "Mắt Bão",
    }
    res1 = client.post("/stage1/demo-packs/DEMO-BP-CUSTOM/approve-and-configure", json=cfg_payload)
    assert res1.status_code == 200, res1.text
    assert res1.json()["deduplicated"] is False
    pid = res1.json()["project"]["id"]
    bp_id = res1.json()["blueprint"]["id"]
    assert store.get_blueprint(bp_id) is not None

    # Double-click returns same project without duplicating
    res2 = client.post("/stage1/demo-packs/DEMO-BP-CUSTOM/approve-and-configure", json=cfg_payload)
    assert res2.status_code == 200
    assert res2.json()["deduplicated"] is True
    assert res2.json()["project"]["id"] == pid

    # 3. Attempting to package BEFORE QA + G3 approval MUST FAIL
    assert client.post(f"/projects/{pid}/handover-package").status_code == 409

    # Advance through M1..M6
    client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{pid}", json={})
    client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"})
    client.post(f"/workflows/wf08/staging-build/{pid}", json={"implementation_type": "custom_web", "source_demo_pack_id": "DEMO-BP-CUSTOM"})
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa["passed"] is True
    apr_id = qa["qa_report"]["prod_deploy_approval_id"]

    # Still blocked BEFORE Founder approves Gate 3 (403)
    assert client.post(f"/projects/{pid}/handover-package").status_code == 403

    # Approve Gate 3 -> Packaging succeeds with verified checksums & secret scan!
    client.post(f"/approvals/{apr_id}/decide", json={"actor": "founder", "decision": "approved"})
    pkg_res = client.post(f"/projects/{pid}/handover-package")
    assert pkg_res.status_code == 200, pkg_res.text
    pkg = pkg_res.json()["package"]
    assert pkg["verification_status"] == "package_ready"
    assert pkg["database_included"] is False and pkg["database_required"] is False
    assert "checksums_sha256_verified" in pkg["checks_passed"]
    assert "secret_leak_scan_clean" in pkg["checks_passed"]
    assert "custom_html_smoke_verified" in pkg["checks_passed"]

    # Download ZIP and verify real contents & SHA-256 checksum
    dl = client.get(pkg_res.json()["download_path"])
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/zip"
    assert hashlib.sha256(dl.content).hexdigest() == pkg["sha256"]
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        names = set(zf.namelist())
        assert "website-handover/dist/index.html" in names
        assert "website-handover/source/blueprint.json" in names
        assert "website-handover/docs/DEPLOY.md" in names
        assert "website-handover/manifest.json" in names
        assert "website-handover/checksums.txt" in names
        assert "noindex" not in zf.read("website-handover/dist/index.html").decode("utf-8").lower()

    # Download counter incremented
    assert store.get_project(pid).handover_packages[-1]["download_count"] == 1

    # Secret-leak guard MUST BLOCK packaging if an API key slips into custom HTML!
    proj_obj = store.get_project(pid)
    proj_obj.custom_staging_html = (
        "<!doctype html><html><head><title>Leak</title></head>"
        "<body><h1>Leak</h1><p>AIzaSyDummyLeakedSecretKey12345678901234</p></body></html>"
    )
    store.put_project(proj_obj)
    blocked_leak = client.post(f"/projects/{pid}/handover-package")
    assert blocked_leak.status_code == 409
    assert "rò rỉ bí mật" in blocked_leak.json()["detail"]

    # 4. WordPress Handover Package includes customized child theme + honest database_included=False
    ob_wp = client.post("/workflows/wf05/onboard", json={
        "contract_id": "HD-WP-PKG-1",
        "customer_name": "Công ty TNHH WP Steel",
        "domain": "wpsteel.vn",
        "implementation_type": "wordpress",
    }).json()["project"]["id"]
    client.post(f"/projects/{ob_wp}/brief-approve", json={"actor": "founder"})
    client.post(f"/workflows/wf07/ux-ui/{ob_wp}", json={})
    client.post(f"/projects/{ob_wp}/design-freeze", json={"actor": "founder"})
    client.post(f"/workflows/wf08/staging-build/{ob_wp}", json={"staging_url": "https://staging.wpsteel.vn"})
    qa_wp = client.post(f"/workflows/wf09/qa/{ob_wp}", json={"actor": "A09"}).json()
    assert qa_wp["passed"] is True
    client.post(f"/approvals/{qa_wp['qa_report']['prod_deploy_approval_id']}/decide", json={"actor": "founder", "decision": "approved"})

    wp_pkg = client.post(f"/projects/{ob_wp}/handover-package")
    assert wp_pkg.status_code == 200, wp_pkg.text
    wp_meta = wp_pkg.json()["package"]
    assert wp_meta["database_required"] is True and wp_meta["database_included"] is False
    assert "wp_child_theme_smoke_verified" in wp_meta["checks_passed"]
    wp_dl = client.get(wp_pkg.json()["download_path"])
    assert wp_dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(wp_dl.content), "r") as zf:
        names = set(zf.namelist())
        assert "website-handover/source/wp-content/themes/tkv-wpsteel-child/theme.json" in names
        assert "website-handover/config/wp-config.example.php" in names
        assert "website-handover/docs/MIGRATION.md" in names
        assert "website-handover/docs/ADMIN-GUIDE.md" in names
