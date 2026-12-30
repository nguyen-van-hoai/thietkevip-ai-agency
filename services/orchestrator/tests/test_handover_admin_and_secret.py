"""Tests for v0.17.0: Admin Handover Info (WP vs Custom Web) & Encrypted One-Time Secret Vault."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from fastapi.testclient import TestClient

from app.handover_templates import build_handover_gdocs_batch
from app.main import create_app
from app.store import StateStore


def _fake_probe_ok(url: str, **_kwargs):
    return {
        "url": url,
        "probe_mode": "live_http",
        "http_status": 200,
        "latency_ms": 120,
        "ssl_valid": True,
        "ssl_days_remaining": 80,
        "form_ok": True,
        "html": (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Website Doanh Nghiệp B2B Chính Thức</title></head>"
            "<body><h1>Giải Pháp Cơ Khí &amp; Công Nghiệp Chính Xác Cho Nhà Máy B2B</h1>"
            "<p>Chuyên sản xuất, lắp đặt và bảo trì hệ thống công nghiệp đạt chuẩn ISO 9001 phục vụ khách hàng doanh nghiệp toàn quốc với đội ngũ kỹ sư giàu kinh nghiệm.</p>"
            "<form><input name='phone'/><button>Nhận báo giá ngay</button></form></body></html>"
        ),
        "error": None,
    }


def _advance_to_approved_for_handover(
    client: TestClient,
    *,
    contract_id: str,
    domain: str,
    implementation_type: str = "wordpress",
    is_simulation: bool = False,
) -> str:
    ob = client.post("/workflows/wf05/onboard", json={
        "contract_id": contract_id,
        "customer_name": f"Công ty TNHH {domain}",
        "domain": domain,
        "implementation_type": implementation_type,
        "is_simulation": is_simulation,
    })
    assert ob.status_code == 200, ob.text
    pid = ob.json()["project"]["id"]
    assert client.post(f"/projects/{pid}/brief-approve", json={"actor": "founder"}).status_code == 200
    assert client.post(f"/workflows/wf07/ux-ui/{pid}", json={}).status_code == 200
    assert client.post(f"/projects/{pid}/design-freeze", json={"actor": "founder"}).status_code == 200
    assert client.post(
        f"/workflows/wf08/staging-build/{pid}",
        json={"staging_url": f"https://staging.{domain}", "implementation_type": implementation_type},
    ).status_code == 200
    qa = client.post(f"/workflows/wf09/qa/{pid}", json={"actor": "A09"}).json()
    assert qa["passed"] is True
    apr_id = qa["qa_report"]["prod_deploy_approval_id"]
    assert client.post(
        f"/approvals/{apr_id}/decide",
        json={"actor": "founder", "decision": "approved"},
    ).status_code == 200
    return pid


def test_wordpress_handover_admin_info_and_handover_doc():
    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=_fake_probe_ok))
    pid = _advance_to_approved_for_handover(
        client,
        contract_id="HD-WP-ADMIN-01",
        domain="tantaimech.vn",
        implementation_type="wordpress",
    )

    ho = client.post(f"/projects/{pid}/handover", json={
        "production_url": "https://tantaimech.vn",
        "admin_access": {
            "management_mode": "self_managed_wp",
            "admin_login_url": "https://tantaimech.vn/wp-admin",
            "admin_username": "quantri_tantai",
            "admin_email": "quantri@tantaimech.vn",
            "password_delivery_method": "one_time_link",
            "hosting_provider": "AZDIGI Business",
            "domain_registrar": "Mắt Bão",
            "notes": "Đã cài bảo mật 2 lớp cho tài khoản quản trị",
        },
    })
    assert ho.status_code == 200
    proj_data = ho.json()
    assert proj_data["admin_access"]["admin_login_url"] == "https://tantaimech.vn/wp-admin"
    assert proj_data["admin_access"]["hosting_provider"] == "AZDIGI Business"

    # Built-in Handover Doc renders clickable admin URL & clear 3-step guide
    doc = client.get(f"/projects/{pid}/docs/handover")
    assert doc.status_code == 200
    assert "Thông tin Truy cập &amp; Quản trị Website" in doc.text
    assert 'href="https://tantaimech.vn/wp-admin"' in doc.text
    assert "quantri_tantai" in doc.text
    assert "AZDIGI Business" in doc.text
    assert "Mắt Bão" in doc.text
    assert "Link bảo mật tự hủy 1 lần" in doc.text

    # Google Docs batch ops also include Section 2 Admin Access table
    proj_obj = store.get_project(pid)
    ops = build_handover_gdocs_batch(proj_obj, "https://tantaimech.vn")
    assert any(op.get("op") == "heading" and "Thông tin Truy cập" in op.get("text", "") for op in ops)


def test_custom_web_handover_care_managed_and_admin_access_update():
    store = StateStore()
    client = TestClient(create_app(store=store, maintenance_probe=_fake_probe_ok, qa_probe=_fake_probe_ok))
    pid = _advance_to_approved_for_handover(
        client,
        contract_id="HD-CW-ADMIN-01",
        domain="solarviet.vn",
        implementation_type="custom_web",
    )

    ho = client.post(f"/projects/{pid}/handover", json={
        "production_url": "https://solarviet.vn",
        "admin_access": {
            "management_mode": "agency_care_managed",
            "password_delivery_method": "agency_managed",
            "hosting_provider": "Firebase Hosting",
            "domain_registrar": "Cloudflare",
        },
    })
    assert ho.status_code == 200

    doc = client.get(f"/projects/{pid}/docs/handover")
    assert doc.status_code == 200
    assert "KHÔNG sử dụng trang đăng nhập /wp-admin" in doc.text
    assert "Firebase Hosting" in doc.text
    assert "Cloudflare" in doc.text

    # Founder switches project to self_managed_custom post-handover
    upd = client.patch(f"/projects/{pid}/admin-access", json={
        "management_mode": "self_managed_custom",
        "admin_login_url": "https://console.firebase.google.com/project/solarviet",
        "admin_username": "it@solarviet.vn",
        "admin_email": "it@solarviet.vn",
        "password_delivery_method": "client_email_reset",
        "hosting_provider": "Firebase Hosting",
        "domain_registrar": "Cloudflare",
    })
    assert upd.status_code == 200
    doc2 = client.get(f"/projects/{pid}/docs/handover")
    assert 'href="https://console.firebase.google.com/project/solarviet"' in doc2.text
    assert "it@solarviet.vn" in doc2.text


def test_one_time_secret_vault_encryption_crawler_safety_atomic_burn_and_revoke():
    store = StateStore()
    client = TestClient(
        create_app(
            store=store,
            maintenance_probe=_fake_probe_ok,
            qa_probe=_fake_probe_ok,
            signing_secret="test-signing-secret-at-least-32-chars-long",
        )
    )
    pid = _advance_to_approved_for_handover(
        client,
        contract_id="HD-SEC-01",
        domain="b2bsteel.vn",
        implementation_type="wordpress",
    )

    secret_pw = "SuperS3cret!Tkv#2026"
    cpanel_pw = "cPanel_Pass_9988!"
    created = client.post(f"/projects/{pid}/handover-secret", json={
        "admin_login_url": "https://b2bsteel.vn/wp-admin",
        "admin_username": "admin_steel",
        "admin_password": secret_pw,
        "hosting_credentials": f"cPanel: https://cpanel.b2bsteel.vn | pass: {cpanel_pw}",
        "ttl_hours": 24,
    })
    assert created.status_code == 200, created.text
    body = created.json()
    secret_id = body["secret_id"]
    share_path = body["share_path"]
    assert share_path.startswith(f"/handover-secret/{secret_id}#k=")
    unlock_key = share_path.split("#k=", 1)[1]

    # Security audit: plaintext passwords MUST NEVER exist anywhere in store, events, or dashboard
    raw_dump = json.dumps({
        "secrets": store.handover_secrets,
        "projects": store.projects,
        "events": store.system_events,
    }, ensure_ascii=False)
    assert secret_pw not in raw_dump
    assert cpanel_pw not in raw_dump
    assert unlock_key not in raw_dump

    dash = client.get("/dashboard/full").json()
    dash_dump = json.dumps(dash, ensure_ascii=False)
    assert secret_pw not in dash_dump
    assert unlock_key not in dash_dump

    # Crawler safety: repeated GET page & GET status MUST NOT reveal or burn the secret!
    for _ in range(3):
        pg = client.get(f"/handover-secret/{secret_id}")
        assert pg.status_code == 200
        assert "noindex" in pg.headers.get("x-robots-tag", "").lower()
        assert secret_pw not in pg.text
        st = client.get(f"/handover-secret/{secret_id}/status")
        assert st.status_code == 200
        assert st.json()["status"] == "active"
        assert "crypto" not in st.json()

    # Wrong unlock key -> 403 and does NOT burn the valid secret
    bad = client.post(
        f"/handover-secret/{secret_id}/reveal",
        json={"unlock_key": "wrong-key-with-enough-length-123456"},
    )
    assert bad.status_code == 403
    assert client.get(f"/handover-secret/{secret_id}/status").json()["status"] == "active"

    # First valid reveal -> returns plaintext credentials ONCE and permanently wipes ciphertext
    ok = client.post(f"/handover-secret/{secret_id}/reveal", json={"unlock_key": unlock_key})
    assert ok.status_code == 200, ok.text
    creds = ok.json()["credentials"]
    assert creds["admin_login_url"] == "https://b2bsteel.vn/wp-admin"
    assert creds["admin_username"] == "admin_steel"
    assert creds["admin_password"] == secret_pw
    assert cpanel_pw in creds["hosting_credentials"]

    # Storage ciphertext is permanently wiped
    stored = store.get_handover_secret(secret_id)
    assert stored is not None
    assert stored["status"] == "consumed"
    assert stored["crypto"] is None

    # Second reveal -> 410 Gone
    second = client.post(f"/handover-secret/{secret_id}/reveal", json={"unlock_key": unlock_key})
    assert second.status_code == 410
    assert client.get(f"/handover-secret/{secret_id}/status").json()["status"] == "consumed"

    # Revoke test on a fresh secret
    created2 = client.post(f"/projects/{pid}/handover-secret", json={
        "admin_password": "TempPassRevoke!2026",
        "ttl_hours": 24,
    }).json()
    sid2 = created2["secret_id"]
    key2 = created2["share_path"].split("#k=", 1)[1]
    rev = client.delete(f"/projects/{pid}/handover-secret/{sid2}")
    assert rev.status_code == 200
    assert rev.json()["status"] == "revoked"
    assert store.get_handover_secret(sid2)["crypto"] is None
    assert client.post(f"/handover-secret/{sid2}/reveal", json={"unlock_key": key2}).status_code == 410

    # Expiry test on a fresh secret
    created3 = client.post(f"/projects/{pid}/handover-secret", json={
        "admin_password": "TempPassExpired!2026",
        "ttl_hours": 24,
    }).json()
    sid3 = created3["secret_id"]
    key3 = created3["share_path"].split("#k=", 1)[1]
    doc3 = store.get_handover_secret(sid3)
    doc3["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    store.put_handover_secret(sid3, doc3)
    assert client.post(f"/handover-secret/{sid3}/reveal", json={"unlock_key": key3}).status_code == 410
    assert client.get(f"/handover-secret/{sid3}/status").json()["status"] == "expired"
    assert store.get_handover_secret(sid3)["crypto"] is None


def test_app_auth_protects_founder_secret_admin_routes_but_allows_public_client_reveal():
    store = StateStore()
    app = create_app(
        store=store,
        maintenance_probe=_fake_probe_ok,
        qa_probe=_fake_probe_ok,
        auth_mode="app_auth",
        signing_secret="super-strong-signing-secret-for-auth-tests-999",
        founder_api_key="founder-test-api-key-xyz",
    )
    client = TestClient(app)

    # Founder creates project & secret via authenticated header
    hdrs = {"X-Founder-Key": "founder-test-api-key-xyz"}
    ob = client.post(
        "/workflows/wf05/onboard",
        headers=hdrs,
        json={"contract_id": "HD-AUTH-SEC-1", "customer_name": "Auth Co", "domain": "authco.vn"},
    )
    assert ob.status_code == 200
    pid = ob.json()["project"]["id"]

    # Unauthenticated access to Founder routes MUST be 401
    assert client.patch(f"/projects/{pid}/admin-access", json={"hosting_provider": "X"}).status_code == 401
    assert client.post(f"/projects/{pid}/handover-secret", json={"admin_password": "Secret123!"}).status_code == 401
    assert client.get(f"/projects/{pid}/handover-secrets").status_code == 401

    # Founder creates one-time secret
    sec = client.post(
        f"/projects/{pid}/handover-secret",
        headers=hdrs,
        json={"admin_username": "boss@authco.vn", "admin_password": "AuthCo#2026Pass"},
    )
    assert sec.status_code == 200
    sid = sec.json()["secret_id"]
    key = sec.json()["share_path"].split("#k=", 1)[1]

    # Public client (no cookies, no founder key) can view page, check status, and reveal ONCE
    assert client.get(f"/handover-secret/{sid}").status_code == 200
    assert client.get(f"/handover-secret/{sid}/status").json()["status"] == "active"

    # Cross-origin CSRF attempt on public reveal MUST be 403
    csrf_bad = client.post(
        f"/handover-secret/{sid}/reveal",
        headers={"Origin": "https://evil.example.com"},
        json={"unlock_key": key},
    )
    assert csrf_bad.status_code == 403

    # Legitimate same-origin client reveal succeeds ONCE
    rev = client.post(
        f"/handover-secret/{sid}/reveal",
        headers={"Origin": "http://testserver"},
        json={"unlock_key": key},
    )
    assert rev.status_code == 200
    assert rev.json()["credentials"]["admin_password"] == "AuthCo#2026Pass"
    assert client.post(
        f"/handover-secret/{sid}/reveal",
        headers={"Origin": "http://testserver"},
        json={"unlock_key": key},
    ).status_code == 410
