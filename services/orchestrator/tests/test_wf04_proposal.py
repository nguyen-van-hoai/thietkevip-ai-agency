"""Test suite for WF04 Sales Proposal Generator (A04), Audit QA Gate, Pricing & Idempotency."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.store import StateStore


def _seed_lead_and_audit(client: TestClient) -> tuple[str, str]:
    res = client.post("/workflows/wf01/discover", json={
        "legal_name": "Công ty TNHH Cơ khí Mẫu",
        "website": "https://cokhimau.vn",
        "niche": "san_xuat_b2b",
        "province": "TP.HCM",
        "source_url": "https://cokhimau.vn/",
        "run_audit": True,
    })
    assert res.status_code == 200
    body = res.json()
    return body["lead"]["id"], body["audit_summary"]["audit_id"]


def _fake_audit(**kwargs):
    return {
        "audit_id": "aud-wf04-test",
        "final_url": "https://cokhimau.vn/",
        "http_status": 200,
        "scope": "single_page",
        "opportunity_score": 20,
        "psi": {
            "strategy": "mobile",
            "scores": {"performance": 63, "accessibility": 72, "best-practices": 85, "seo": 91},
            "metricsText": "LCP 2.6 s, CLS 0.798, TBT 0 ms, FCP 1.8 s",
        },
        "extracted": {"mailtoLinks": ["sales@cokhimau.vn"], "telLinks": ["02812345678"]},
        "findings": [
            {"id": "MOB-VIEWPORT", "severity": "high", "issue": "Thiếu meta viewport", "evidence": "Không có viewport", "recommendation": "Thêm viewport"},
            {"id": "CWV-CLS-POOR", "severity": "high", "issue": "CLS cao", "evidence": "CLS = 0.798", "recommendation": "Khai báo width/height"},
        ],
        "status": "needs_review",
    }


def test_wf04_01_blocks_unapproved_audit_and_blocks_self_approval():
    client = TestClient(create_app(store=StateStore(), audit_runner=_fake_audit))
    lead_id, audit_id = _seed_lead_and_audit(client)

    # Proposal BEFORE audit approval -> 409 Conflict
    r = client.post("/workflows/wf04/proposal", json={"audit_id": audit_id, "lead_id": lead_id})
    assert r.status_code == 409

    # A03 / A04 cannot self-approve audit -> 403 Forbidden
    assert client.post(f"/audits/{audit_id}/approve", json={"actor": "A03"}).status_code == 403
    assert client.post(f"/audits/{audit_id}/approve", json={"actor": "A04"}).status_code == 403

    # Independent A09 QA approves -> 200 OK
    ok = client.post(f"/audits/{audit_id}/approve", json={"actor": "A09", "note": "Verified PSI & evidence"})
    assert ok.status_code == 200 and ok.json()["status"] == "approved"


def test_wf04_02_pricing_boundaries_approval_gate_and_idempotency():
    publish_calls = 0

    def fake_publish(**kwargs):
        nonlocal publish_calls
        publish_calls += 1
        return {
            "doc_id": "doc-fake-1",
            "doc_url": "https://docs.google.com/document/d/doc-fake-1/edit",
            "draft_id": "draft-fake-1",
            "draft_to": kwargs["email_to"],
        }

    client = TestClient(create_app(store=StateStore(), audit_runner=_fake_audit, workspace_publisher=fake_publish))
    lead_id, audit_id = _seed_lead_and_audit(client)
    assert client.post(f"/audits/{audit_id}/approve", json={"actor": "A09"}).status_code == 200

    # 2 High findings -> auto-recommends RDS-1 (15M) + 2 extra templates (2.4M) + 10 extra posts (500k) = 17.9M
    res = client.post("/workflows/wf04/proposal", json={
        "audit_id": audit_id,
        "lead_id": lead_id,
        "extra_templates": 2,
        "extra_migrated_posts": 10,
        "publish_workspace": True,
        "draft_recipient_email": "vanhoai@gmail.com",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["deduplicated"] is False
    prop = body["proposal"]
    assert prop["package_code"] == "RDS-1"
    assert prop["total_vnd"] == 17_900_000
    assert prop["doc_url"].startswith("https://docs.google.com/document/d/")
    assert prop["email_draft_id"] == "draft-fake-1"
    # Verify all 10 mandatory boundaries & non-guarantee disclaimer exist in proposal text
    md = prop["proposal_markdown"]
    assert "301 Redirect" in md
    assert "không đưa ra cam kết vô căn cứ" in md
    assert "500.000 ₫/giờ" in md
    assert "MOB-VIEWPORT" in md and "CWV-CLS-POOR" in md

    # Verify hard Approval Gate ('final_quote') blocks task until Founder approves
    task = body["task"]
    assert task["status"] == "blocked"
    aid = prop["approval_id"]
    assert client.post(f"/approvals/{aid}/decide", json={"actor": "A04", "decision": "approved"}).status_code == 403
    assert client.post(f"/approvals/{aid}/decide", json={"actor": "founder", "decision": "approved"}).status_code == 200
    assert client.get(f"/tasks/{task['task_id']}").json()["status"] == "assigned"
    # Founder decision auto-propagates to proposal + lead (fix for live APR-34bc41225e04 gap)
    assert client.get(f"/proposals/{prop['id']}").json()["status"] == "approved"
    leads = {x["id"]: x for x in client.get("/leads").json()["leads"]}
    assert leads[lead_id]["status"] == "proposal"

    # Idempotency: second call returns cached proposal without re-creating Doc/Draft
    res2 = client.post("/workflows/wf04/proposal", json={
        "audit_id": audit_id,
        "lead_id": lead_id,
        "extra_templates": 2,
        "extra_migrated_posts": 10,
        "publish_workspace": True,
    })
    assert res2.status_code == 200 and res2.json()["deduplicated"] is True
    assert publish_calls == 1
    assert client.get("/proposals").json()["count"] == 1
    assert client.get("/dashboard/summary").json()["proposals_total"] == 1


def test_wf04_03_workspace_failure_returns_502_without_saving_partial_proposal():
    def failing_publish(**kwargs):
        raise RuntimeError("Drive rate limit")

    client = TestClient(create_app(store=StateStore(), audit_runner=_fake_audit, workspace_publisher=failing_publish))
    lead_id, audit_id = _seed_lead_and_audit(client)
    client.post(f"/audits/{audit_id}/approve", json={"actor": "founder"})

    res = client.post("/workflows/wf04/proposal", json={
        "audit_id": audit_id,
        "lead_id": lead_id,
        "publish_workspace": True,
    })
    assert res.status_code == 502
    assert client.get("/proposals").json()["count"] == 0


def test_wf04_04_visual_proposal_builders_and_gdocs_batch_structure():
    from app.doc_visuals import (
        build_proposal_audit_health_html,
        build_proposal_boundaries_roadmap_html,
        build_proposal_solution_options_html,
    )
    from app.proposal_service import PACKAGE_CATALOG, PackageCode, calculate_pricing
    from app.proposal_templates import (
        PROP_ANCHOR_AUDIT,
        PROP_ANCHOR_BOUNDARIES,
        PROP_ANCHOR_OPTIONS,
        build_proposal_gdocs_batch,
    )

    audit = _fake_audit()
    audit["psi"]["metrics"] = {"lcpMs": 2600, "cls": 0.798, "fcpMs": 1800, "tbtMs": 0}
    items, total = calculate_pricing(PackageCode.RDS_1, extra_templates=1, extra_migrated_posts=10)
    pkg = PACKAGE_CATALOG[PackageCode.RDS_1]

    # 1) Pure HTML visual builders (with PSI & without PSI honesty fallback)
    html_health = build_proposal_audit_health_html(audit, "RDS-1")
    assert "63/100" in html_health and "0.798" in html_health and "20/30" in html_health

    audit_no_psi = {**audit, "psi": {"skipped": True}}
    html_no_psi = build_proposal_audit_health_html(audit_no_psi, "RDS-1")
    assert "không ước đoán" in html_no_psi.lower()

    html_opts = build_proposal_solution_options_html(
        package_code="RDS-1",
        package_name=pkg["name"],
        total_vnd=total,
        included_templates=11,
        included_posts=30,
        timeline_days=pkg["timeline_days"],
        include_care_option=True,
    )
    assert "16.700.000 ₫" in html_opts and "AUD-2" in html_opts and "Trừ 100% phí" in html_opts

    html_bounds = build_proposal_boundaries_roadmap_html(
        included_templates=11,
        included_posts=30,
        timeline_days=pkg["timeline_days"],
        package_code="RDS-1",
    )
    assert "10 Cam kết Minh bạch" in html_bounds and "301 Redirect" in html_bounds and "500.000 ₫/giờ" in html_bounds

    # 2) Styled Google Docs batch payload (non-tech plain Vietnamese + compliance preserved)
    batch = build_proposal_gdocs_batch(
        company_name="Công ty TNHH Cơ khí Mẫu",
        domain="cokhimau.vn",
        audit=audit,
        package_code="RDS-1",
        pkg=pkg,
        line_items=items,
        total_vnd=total,
        include_care_option=True,
        version=1,
        proposal_id="PROP-TEST123",
        status="approved",
    )
    assert batch[0]["op"] == "set-default-style"
    assert batch[1]["op"] == "delete-bullets"
    tables = [op for op in batch if op.get("op") == "insert-table"]
    assert len(tables) == 3  # Findings table + Pricing table + Confirmation table
    find_tbl_flat = " ".join(" ".join(r) for r in tables[0]["table_data"])
    assert "MOB-VIEWPORT" not in find_tbl_flat and "CWV-CLS-POOR" not in find_tbl_flat
    assert "Không tự co giãn trên điện thoại" in find_tbl_flat
    texts = " ".join(
        str(op.get("text", ""))
        + " ".join(str(r.get("text", "")) for r in op.get("runs", []))
        for op in batch
    )
    assert PROP_ANCHOR_AUDIT in texts
    assert PROP_ANCHOR_OPTIONS in texts
    assert PROP_ANCHOR_BOUNDARIES in texts
    assert "301 Redirect" in texts
    assert "không đưa ra cam kết vô căn cứ" in texts
    assert "500.000 ₫/giờ" in texts
