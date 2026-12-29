"""Security test suite for fail-closed Founder Authentication (`TKV_AUTH_MODE=app_auth`)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth import SESSION_COOKIE_NAME
from app.main import create_app
from app.store import StateStore

SECRET = "unit-test-signing-secret-32-bytes-ok!"
API_KEY = "unit-test-founder-api-key-999"


def _make_auth_app(store: StateStore | None = None):
    return create_app(
        store=store or StateStore(),
        auth_mode="app_auth",
        signing_secret=SECRET,
        founder_api_key=API_KEY,
        allowed_emails="vanhoai@gmail.com",
    )


def test_auth_01_fail_closed_when_signing_secret_missing():
    with pytest.raises(RuntimeError, match="TKV_SIGNING_SECRET"):
        create_app(store=StateStore(), auth_mode="app_auth", signing_secret="too-short")


def test_auth_02_blocks_all_crm_routes_and_swagger_when_unauthenticated():
    client = TestClient(_make_auth_app())

    # Health stays minimal & public
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["auth_mode"] == "app_auth"
    assert "storage_backend" not in h.json()

    # OpenAPI / Swagger blocked by fail-closed middleware (401) AND disabled (404 even when authenticated)
    assert client.get("/docs").status_code == 401
    assert client.get("/openapi.json").status_code == 401
    assert client.get("/docs", headers={"X-Founder-Key": API_KEY}).status_code == 404
    assert client.get("/openapi.json", headers={"X-Founder-Key": API_KEY}).status_code == 404

    # Root serves Login HTML, NEVER CRM HTML
    root = client.get("/")
    assert root.status_code == 200
    assert "Đăng nhập tài khoản Giám đốc" in root.text
    assert "/dashboard/full" not in root.text

    # Every protected endpoint returns 401
    for method, path in [
        ("GET", "/dashboard/full"),
        ("GET", "/dashboard/summary"),
        ("GET", "/leads"),
        ("GET", "/approvals"),
        ("GET", "/projects"),
        ("GET", "/auth/me"),
        ("POST", "/leads"),
        ("POST", "/approvals/APR-123/decide"),
        ("POST", "/stage4/change-requests"),
    ]:
        res = client.request(method, path, json={} if method == "POST" else None)
        assert res.status_code == 401, f"Expected 401 on {method} {path}, got {res.status_code}"

    # Browser navigation to preview redirects cleanly to /login
    prev = client.get("/stage1/demo-packs/DEMO-1/preview", headers={"Accept": "text/html"}, follow_redirects=False)
    assert prev.status_code == 302
    assert prev.headers["location"].startswith("/login?next=")


def test_auth_03_first_setup_permanent_lock_login_csrf_rotation_and_ratelimit():
    store = StateStore()
    app = _make_auth_app(store)
    client = TestClient(app)

    # Status before setup shows setup_required=True
    st0 = client.get("/auth/status").json()
    assert st0["auth_enabled"] is True
    assert st0["authenticated"] is False
    assert st0["setup_required"] is True

    # Non-founder email rejected on setup -> 403
    assert client.post("/auth/setup-password", json={
        "email": "attacker@evil.com",
        "password": "StrongPassword123",
        "confirm_password": "StrongPassword123",
    }).status_code == 403

    # Weak password (no digit) rejected -> 400
    assert client.post("/auth/setup-password", json={
        "email": "vanhoai@gmail.com",
        "password": "OnlyLettersHere",
        "confirm_password": "OnlyLettersHere",
    }).status_code == 400

    # Valid one-time setup succeeds & issues HttpOnly session cookie
    setup = client.post("/auth/setup-password", json={
        "email": "vanhoai@gmail.com",
        "password": "FounderPass2026!",
        "confirm_password": "FounderPass2026!",
    })
    assert setup.status_code == 200
    assert SESSION_COOKIE_NAME in setup.cookies
    old_cookie = setup.cookies[SESSION_COOKIE_NAME]

    # Immediately authenticated: `/` serves full CRM & `/dashboard/full` returns 200
    assert "Trung tâm Điều hành CRM" in client.get("/").text
    dash = client.get("/dashboard/full")
    assert dash.status_code == 200 and dash.json()["auth_enabled"] is True

    # Setup endpoint is now PERMANENTLY locked (403)
    assert client.post("/auth/setup-password", json={
        "email": "vanhoai@gmail.com",
        "password": "AnotherPass2026!",
        "confirm_password": "AnotherPass2026!",
    }).status_code == 403

    # CSRF check: cross-origin Origin header on cookie-authenticated POST is blocked (403)
    csrf_bad = client.post(
        "/tasks",
        headers={"Origin": "https://evil.example.com", "Host": "testserver"},
        json={"to_agent": "A10", "task_type": "x", "input_reference": "y", "expected_output": "z", "idempotency_key": "k1"},
    )
    assert csrf_bad.status_code == 403

    # Password rotation rotates session_epoch -> invalidates old session token immediately!
    chg = client.post("/auth/change-password", json={
        "current_password": "FounderPass2026!",
        "new_password": "NewStrongPass2027!",
        "confirm_password": "NewStrongPass2027!",
    })
    assert chg.status_code == 200
    assert client.get("/dashboard/full").status_code == 200  # new cookie valid

    stale_client = TestClient(app)
    stale_client.cookies.set(SESSION_COOKIE_NAME, old_cookie)
    assert stale_client.get("/dashboard/full").status_code == 401  # old device revoked!

    # Logout clears session
    assert client.post("/auth/logout").status_code == 200
    assert client.get("/dashboard/full").status_code == 401

    # Unauthenticated /auth/status no longer hints Founder email once configured
    st1 = client.get("/auth/status").json()
    assert st1["setup_required"] is False
    assert st1["setup_email_hint"] is None

    # Rate-limiting: 5 failed logins -> 6th returns 429
    attacker = TestClient(app)
    for _ in range(5):
        r = attacker.post("/auth/login", headers={"X-Forwarded-For": "203.0.113.55"}, json={
            "email": "vanhoai@gmail.com",
            "password": "WrongPassword99",
        })
        assert r.status_code == 401
    r6 = attacker.post("/auth/login", headers={"X-Forwarded-For": "203.0.113.55"}, json={
        "email": "vanhoai@gmail.com",
        "password": "NewStrongPass2027!",
    })
    assert r6.status_code == 429

    # Valid login from normal IP works with new password
    ok_login = client.post("/auth/login", headers={"X-Forwarded-For": "198.51.100.10"}, json={
        "email": "vanhoai@gmail.com",
        "password": "NewStrongPass2027!",
        "remember_me": False,
    })
    assert ok_login.status_code == 200
    assert client.get("/auth/me").json()["email"] == "vanhoai@gmail.com"

    # Trusted automation X-Founder-Key works without browser cookie; wrong key blocked
    bot = TestClient(app)
    assert bot.get("/dashboard/summary", headers={"X-Founder-Key": "wrong"}).status_code == 401
    assert bot.get("/dashboard/summary", headers={"X-Founder-Key": API_KEY}).status_code == 200


def test_auth_04_local_gcloud_proxy_origin_allowed_while_external_csrf_blocked():
    app = _make_auth_app()
    client = TestClient(app)

    # External cross-origin setup blocked -> 403
    bad = client.post(
        "/auth/setup-password",
        headers={
            "Origin": "https://evil.example.com",
            "Host": "tkv-orchestrator-c275f7xuxa-as.a.run.app",
            "X-Forwarded-Proto": "https",
        },
        json={
            "email": "vanhoai@gmail.com",
            "password": "FounderPass2026!",
            "confirm_password": "FounderPass2026!",
        },
    )
    assert bad.status_code == 403

    # Local `gcloud run services proxy` (Origin=http://127.0.0.1:8080, Host=*.run.app) succeeds cleanly
    ok = client.post(
        "/auth/setup-password",
        headers={
            "Origin": "http://127.0.0.1:8080",
            "Host": "tkv-orchestrator-c275f7xuxa-as.a.run.app",
            "X-Forwarded-Proto": "https",
        },
        json={
            "email": "vanhoai@gmail.com",
            "password": "FounderPass2026!",
            "confirm_password": "FounderPass2026!",
        },
    )
    assert ok.status_code == 200
    assert SESSION_COOKIE_NAME in ok.cookies
    assert "; Secure" not in ok.headers.get("set-cookie", "")

