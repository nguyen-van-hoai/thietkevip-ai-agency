"""Test suite for Phase 3 Sales Engine: A02 Lead Gen, WF02 Scoring, Decree 13, and Sheets Sync."""
from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.audit_bridge import AuditExecutionError
from app.crm_models import LeadNiche, normalize_domain
from app.main import create_app
from app.sheets_sync import LEADS_HEADERS, apply_reverse_sheet_edits, build_leads_sheet_matrix
from app.store import StateStore


def make_client(tmp_path: Path | None = None, audit_runner=None) -> tuple[TestClient, StateStore]:
    store = StateStore(tmp_path / "state.json" if tmp_path else None)
    return TestClient(create_app(store=store, audit_runner=audit_runner)), store


# 1. Domain normalization & deduplication (www.ABC.vn == https://abc.vn/about)
def test_a02_01_domain_normalization_and_dedup():
    assert normalize_domain("https://WWW.ABC-Corp.VN/lien-he") == "abc-corp.vn"
    assert normalize_domain("abc-corp.vn/") == "abc-corp.vn"
    for bad in ["localhost", "127.0.0.1", "http://192.168.1.1", "not_a_domain", ""]:
        with pytest.raises(ValueError):
            normalize_domain(bad)

    client, _ = make_client()
    r1 = client.post("/leads", json={
        "legal_name": "Công ty CP Vật liệu ABC",
        "website": "https://www.ABC.vn/",
        "niche": "xay_dung",
        "province": "TP.HCM",
        "source_url": "https://abc.vn/lien-he",
        "contacts": [{"channel": "business_email", "value": "sales@abc.vn", "source_url": "https://abc.vn/lien-he"}],
    })
    assert r1.status_code == 200 and r1.json()["deduplicated"] is False

    r2 = client.post("/leads", json={
        "legal_name": "Công ty ABC (trùng)",
        "website": "http://abc.vn/gioi-thieu",
        "niche": "xay_dung",
        "province": "TP.HCM",
        "source_url": "https://directory.vn/abc",
    })
    assert r2.status_code == 200 and r2.json()["deduplicated"] is True
    assert r1.json()["lead"]["id"] == r2.json()["lead"]["id"]
    assert len(r2.json()["company"]["source_urls"]) == 2
    assert client.get("/leads").json()["count"] == 1


# 2. Missing required provenance (source_url) -> 422
def test_a02_02_missing_source_url_rejected():
    client, _ = make_client()
    res = client.post("/leads", json={
        "legal_name": "No Source Co",
        "website": "https://nosource.vn",
        "niche": "xay_dung",
    })
    assert res.status_code == 422


# 3. Decree 13/2023 compliance: personal Gmail rejected unless explicitly corporate
def test_a02_03_decree13_personal_email_filtered():
    client, store = make_client()
    res = client.post("/leads", json={
        "legal_name": "Công ty Điện Mặt Trời XYZ",
        "website": "https://xyzsolar.vn",
        "niche": "dien_mat_troi",
        "source_url": "https://xyzsolar.vn/lien-he",
        "contacts": [
            {"channel": "business_email", "value": "nguyen.van.a@gmail.com", "source_url": "https://xyzsolar.vn/lien-he"},
            {"channel": "business_email", "value": "info@xyzsolar.vn", "source_url": "https://xyzsolar.vn/lien-he"},
            {"channel": "business_phone", "value": "02838123456", "source_url": "https://xyzsolar.vn/lien-he"},
        ],
    })
    assert res.status_code == 200
    body = res.json()
    assert body["contacts_saved"] == 2
    assert len(body["contacts_skipped"]) == 1
    assert "Decree 13" in body["contacts_skipped"][0]
    saved = store.list_contacts_for_company(body["company"]["id"])
    assert all(not c.is_personal for c in saved)


# 4. WF02 Scoring boundaries: A (>=80), B (60-79), C (40-59), D (<40)
def test_wf02_04_scoring_boundaries_and_non_budget_disclaimer():
    client, _ = make_client()
    # Class A: 25 + 30 + 20 + 15 + 10 = 100
    a_id = client.post("/leads", json={
        "legal_name": "Top B2B Corp",
        "website": "https://topb2b.vn",
        "niche": "san_xuat_b2b",
        "tax_code": "0301234567",
        "source_url": "https://topb2b.vn/",
        "contacts": [
            {"channel": "business_email", "value": "sales@topb2b.vn", "source_url": "https://topb2b.vn/"},
            {"channel": "business_phone", "value": "02811112222", "source_url": "https://topb2b.vn/"},
        ],
        "signals": {
            "has_verifiable_legal_entity": True,
            "sme_scale_indicator": True,
            "has_b2b_catalog": True,
            "has_multi_location_or_factory": True,
            "stale_site_or_copyright": True,
            "active_marketing_or_hiring": True,
            "audit_opportunity_score": 30,
        },
    }).json()["lead"]["id"]
    qa = client.post(f"/leads/{a_id}/qualify", json={"run_audit": False}).json()["lead"]
    assert qa["score"] == 100 and qa["lead_class"] == "A" and qa["status"] == "qualified"
    assert "not verified budget" in qa["score_breakdown"]["signal_note"]

    # Class D (<40) -> disqualified
    d_id = client.post("/leads", json={
        "legal_name": "Low Fit Shop",
        "website": "https://lowfit.vn",
        "niche": "khac",
        "source_url": "https://lowfit.vn/",
    }).json()["lead"]["id"]
    qd = client.post(f"/leads/{d_id}/qualify", json={"run_audit": False}).json()["lead"]
    assert qd["score"] == 0 and qd["lead_class"] == "D" and qd["status"] == "disqualified"


# 5. WF01 + A03 Audit integration harvests contacts, stale copyright, and measured opportunity score
def test_wf01_05_discover_with_audit_harvests_contacts_and_scores():
    def fake_audit(**kwargs):
        return {
            "audit_id": "aud-solar-1",
            "final_url": "https://solartest.vn/",
            "http_status": 200,
            "opportunity_score": 20,
            "psi": {"strategy": "mobile", "scores": {"performance": 42}},
            "extracted": {
                "mailtoLinks": ["contact@solartest.vn", "personal.guy@gmail.com"],
                "telLinks": ["02899998888"],
            },
            "findings": [
                {"id": "CWV-LCP-POOR", "severity": "high"},
                {"id": "CRO-NO-CONTACT", "severity": "high"},
                {"id": "TECH-STALE-COPYRIGHT", "severity": "low"},
            ],
        }

    client, _ = make_client(audit_runner=fake_audit)
    res = client.post("/workflows/wf01/discover", json={
        "legal_name": "Solar Test JSC",
        "website": "https://solartest.vn",
        "niche": "dien_mat_troi",
        "province": "TP.HCM",
        "source_url": "https://solartest.vn/",
        "signals": {"has_verifiable_legal_entity": True, "has_b2b_catalog": True},
        "run_audit": True,
    })
    assert res.status_code == 200
    lead = res.json()["lead"]
    # 15 (niche) + 5 (entity) + 20 (audit) + 10 (catalog) + 15 (corp email + phone) + 5 (stale copyright) = 70 (Class B)
    assert lead["score"] == 70
    assert lead["lead_class"] == "B"
    assert "contact@solartest.vn" in lead["primary_contact"]
    assert "personal.guy@gmail.com" not in lead["primary_contact"]
    assert lead["latest_audit_id"] == "aud-solar-1"


# 6. External audit failure -> 502 cleanly, lead remains preserved in store
def test_wf01_06_audit_failure_returns_502():
    def boom(**kwargs):
        raise AuditExecutionError("Timeout")

    client, _ = make_client(audit_runner=boom)
    res = client.post("/workflows/wf01/discover", json={
        "legal_name": "Fail Co",
        "website": "https://failco.vn",
        "niche": "xay_dung",
        "source_url": "https://failco.vn/",
        "run_audit": True,
    })
    assert res.status_code == 502
    assert client.get("/leads").json()["count"] == 1


# 7. Bidirectional Sheets sync: forward projection sorted DESC + reverse protects read-only fields
def test_crm_07_sheets_projection_and_reverse_readonly_protection():
    client, store = make_client()
    lid = client.post("/leads", json={
        "legal_name": "Sync Test Co",
        "website": "https://synctest.vn",
        "niche": "xay_dung",
        "province": "Hà Nội",
        "source_url": "https://synctest.vn/",
        "signals": {"has_verifiable_legal_entity": True, "audit_opportunity_score": 30},
    }).json()["lead"]["id"]
    client.post(f"/leads/{lid}/qualify", json={"run_audit": False})

    matrix = build_leads_sheet_matrix(store.all_leads(), include_self_audit=True)
    assert matrix[0] == LEADS_HEADERS
    assert matrix[1][0] == lid
    assert matrix[-1][0] == "lead_internal_self"

    # Simulate Founder changing editable status & next_action AND accidentally altering read-only domain/score
    edited_row = list(matrix[1])
    edited_row[2] = "hacked-domain.vn"  # read-only -> must be ignored
    edited_row[6] = "999"               # read-only -> must be ignored
    edited_row[8] = "call_booked"       # editable -> must apply
    edited_row[12] = "Gọi 14h thứ 5"    # editable -> must apply

    result = apply_reverse_sheet_edits(store, [LEADS_HEADERS, edited_row])
    assert result["updated"] == 1
    assert len(result["warnings"]) == 2
    updated_lead = store.get_lead(lid)
    assert updated_lead is not None
    assert updated_lead.domain == "synctest.vn"
    assert updated_lead.score == 50
    assert updated_lead.status.value == "call_booked"
    assert updated_lead.next_action == "Gọi 14h thứ 5"
