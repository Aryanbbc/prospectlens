"""Phase 10.4.2.3 — Two-user ownership isolation tests.

Identities are injected via dependency override (the established pattern);
the real cryptographic verifier is covered separately in
test_auth_security.py (marked real_auth). External website fetching is
mocked deterministically; detection and scoring run for real.
"""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import get_current_user_id
from app.main import app
from app.models.business import BusinessModel
from app.models.intelligence import DetectedOpportunity, LeadScoreSnapshot
from app.models.lead import LeadModel
from app.models.website_audit import WebsiteAuditModel

client = TestClient(app, raise_server_exceptions=False)

USER_A = "user_A"
USER_B = "user_B"


@pytest.fixture
def as_user():
    """Switch the overridden authenticated identity mid-test."""

    def _set(user_id: str) -> None:
        app.dependency_overrides[get_current_user_id] = lambda uid=user_id: uid

    _set(USER_A)
    yield _set
    app.dependency_overrides.pop(get_current_user_id, None)


def _business_payload(osm_id: str, name: str, website: str | None = None) -> dict:
    return {
        "osm_id": osm_id,
        "name": name,
        "category": "cafe",
        "city": "Vijayawada, India",
        "address": "MG Road",
        "phone": None,
        "website": website,
        "website_status": "Website listed" if website else "No website listed",
        "latitude": 16.5,
        "longitude": 80.6,
        "source": "openstreetmap",
    }


def create_lead(osm_id: str, name: str, website: str | None = None):
    res = client.post("/api/v1/leads", json={"business": _business_payload(osm_id, name, website)})
    assert res.status_code == 201, res.text
    return res.json()


def audit_payload(response_time_ms: float, is_https: bool = True) -> dict:
    return {
        "status": "completed",
        "error_category": None,
        "http_status": 200,
        "is_reachable": True,
        "response_time_ms": response_time_ms,
        "response_size_bytes": 12000,
        "content_type": "text/html",
        "is_https": is_https,
        "tls_verification_status": is_https,
        "page_title": "Home",
        "meta_description": "Welcome",
        "has_viewport_tag": True,
        "tel_link_count": 1,
        "mailto_link_count": 0,
        "image_count": 2,
        "images_with_alt_count": 2,
    }


def run_audit(lead_id: int, response_time_ms: float, is_https: bool = True):
    with patch(
        "app.services.website_audit.fetch_and_audit_url",
        new=AsyncMock(return_value=audit_payload(response_time_ms, is_https=is_https)),
    ):
        res = client.post(f"/api/v1/leads/{lead_id}/website-audits")
    assert res.status_code == 201, res.text
    return res.json()


# ---------------------------------------------------------------------------
# Lead isolation
# ---------------------------------------------------------------------------

def test_lead_isolation_crud(as_user, db_session):
    as_user(USER_A)
    lead_a = create_lead("node/1001", "Alpha Cafe")
    as_user(USER_B)
    lead_b = create_lead("node/1002", "Beta Bistro")

    # Lists are owner-scoped
    as_user(USER_A)
    names_a = [l["business"]["name"] for l in client.get("/api/v1/leads").json()]
    assert names_a == ["Alpha Cafe"]
    as_user(USER_B)
    names_b = [l["business"]["name"] for l in client.get("/api/v1/leads").json()]
    assert names_b == ["Beta Bistro"]

    # Own reads work
    assert client.get(f"/api/v1/leads/{lead_b['id']}").status_code == 200
    as_user(USER_A)
    assert client.get(f"/api/v1/leads/{lead_a['id']}").status_code == 200
    # Cross reads are indistinguishable from missing records
    cross = client.get(f"/api/v1/leads/{lead_b['id']}")
    assert cross.status_code == 404
    missing = client.get("/api/v1/leads/99999")
    assert missing.status_code == 404
    assert cross.json()["detail"].startswith("Lead with id")
    assert missing.json()["detail"].startswith("Lead with id")

    # Cross-user PATCH/DELETE -> 404, records untouched
    assert client.patch(f"/api/v1/leads/{lead_b['id']}", json={"status": "converted"}).status_code == 404
    assert client.delete(f"/api/v1/leads/{lead_b['id']}").status_code == 404
    as_user(USER_B)
    assert client.get(f"/api/v1/leads/{lead_b['id']}").status_code == 200
    assert client.get(f"/api/v1/leads/{lead_b['id']}").json()["status"] == "new"
    assert client.get(f"/api/v1/leads/{lead_a['id']}").status_code == 404


def test_shared_business_independent_saves(as_user, db_session):
    payload = _business_payload("node/2001", "Shared Cafe", website="https://shared.example.com")
    as_user(USER_A)
    lead_a = create_lead("node/2001", "Shared Cafe", website="https://shared.example.com")
    # Duplicate by same user -> 409
    dup_a = client.post("/api/v1/leads", json={"business": payload})
    assert dup_a.status_code == 409

    as_user(USER_B)
    lead_b = create_lead("node/2001", "Shared Cafe", website="https://shared.example.com")
    dup_b = client.post("/api/v1/leads", json={"business": payload})
    assert dup_b.status_code == 409

    # Separate lead rows, same shared business row
    assert lead_a["id"] != lead_b["id"]
    assert lead_a["business"]["id"] == lead_b["business"]["id"]
    db_session.expire_all()
    assert db_session.query(BusinessModel).filter_by(osm_id="node/2001").count() == 1
    assert db_session.query(LeadModel).filter_by(business_id=lead_a["business"]["id"]).count() == 2


def test_legacy_null_owner_lead_is_inaccessible(as_user, db_session):
    biz = BusinessModel(
        source="openstreetmap", osm_id="node/legacy1", name="Legacy Cafe",
        category="cafe", city="Vijayawada, India",
    )
    db_session.add(biz)
    db_session.commit()
    db_session.refresh(biz)
    legacy = LeadModel(business_id=biz.id, user_id=None, status="new")
    db_session.add(legacy)
    db_session.commit()
    db_session.refresh(legacy)

    as_user(USER_A)
    assert all(l["id"] != legacy.id for l in client.get("/api/v1/leads").json())
    assert client.get(f"/api/v1/leads/{legacy.id}").status_code == 404
    # Record itself is preserved in the database (founder migration later)
    assert db_session.query(LeadModel).filter_by(id=legacy.id).one().user_id is None


# ---------------------------------------------------------------------------
# Audit + scoring isolation
# ---------------------------------------------------------------------------

def test_audit_and_scoring_isolation(as_user, db_session):
    as_user(USER_A)
    lead_a = create_lead("node/3001", "Slow Alpha", website="https://slow.example.com")
    audit_a = run_audit(lead_a["id"], response_time_ms=4500.0)

    as_user(USER_B)
    lead_b = create_lead("node/3002", "Fast Beta", website="https://fast.example.com")
    audit_b = run_audit(lead_b["id"], response_time_ms=100.0)

    # Audit history is owner-scoped
    hist_a = client.get(f"/api/v1/leads/{lead_a['id']}/website-audits")
    assert hist_a.status_code == 404  # B cannot list A's audits
    as_user(USER_A)
    assert [a["id"] for a in client.get(f"/api/v1/leads/{lead_a['id']}/website-audits").json()] == [audit_a["id"]]
    assert client.get(f"/api/v1/website-audits/{audit_b['id']}").status_code == 404

    as_user(USER_B)
    assert [a["id"] for a in client.get(f"/api/v1/leads/{lead_b['id']}/website-audits").json()] == [audit_b["id"]]
    assert client.get(f"/api/v1/website-audits/{audit_a['id']}").status_code == 404

    # Cross-user audit trigger is 404 both ways
    assert client.post(f"/api/v1/leads/{lead_a['id']}/website-audits").status_code == 404
    as_user(USER_A)
    assert client.post(f"/api/v1/leads/{lead_b['id']}/website-audits").status_code == 404

    # Scores: own retrievable, cross-user 404, A (slow) outscores B (fast)
    as_user(USER_A)
    score_a = client.get(f"/api/v1/leads/{lead_a['id']}/score")
    assert score_a.status_code == 200
    assert client.get(f"/api/v1/leads/{lead_b['id']}/score").status_code == 404
    as_user(USER_B)
    score_b = client.get(f"/api/v1/leads/{lead_b['id']}/score")
    assert score_b.status_code == 200
    assert client.get(f"/api/v1/leads/{lead_a['id']}/score").status_code == 404
    assert score_a.json()["score"] > score_b.json()["score"]


def test_intelligence_isolation(as_user, db_session):
    as_user(USER_A)
    lead_a = create_lead("node/4001", "Intel Alpha", website="https://a.example.com")
    run_audit(lead_a["id"], response_time_ms=4500.0)

    as_user(USER_B)
    lead_b = create_lead("node/4002", "Intel Beta", website="http://b.example.com")
    # Distinct profile: fast but no HTTPS -> still scores above zero.
    run_audit(lead_b["id"], response_time_ms=120.0, is_https=False)

    as_user(USER_A)
    ins_a = client.get("/api/v1/intelligence/insights").json()
    as_user(USER_B)
    ins_b = client.get("/api/v1/intelligence/insights").json()

    assert ins_a["summary"]["total_leads"] == 1
    assert ins_b["summary"]["total_leads"] == 1
    assert ins_a["summary"]["scored_leads"] == 1
    assert ins_b["summary"]["scored_leads"] == 1
    names_a = {r["business_name"] for r in ins_a["high_priority_leads"]}
    names_b = {r["business_name"] for r in ins_b["high_priority_leads"]}
    assert names_a == {"Intel Alpha"}
    assert names_b == {"Intel Beta"}
    scores_a = [r["opportunity_score"] for r in ins_a["high_priority_leads"]]
    scores_b = [r["opportunity_score"] for r in ins_b["high_priority_leads"]]
    assert scores_a and scores_a[0] > 0
    assert scores_b and scores_b[0] > 0
    # No cross-user leakage in findings sections
    finding_names_a = {f["business_name"] for f in ins_a["critical_findings"]}
    finding_names_b = {f["business_name"] for f in ins_b["critical_findings"]}
    assert "Intel Beta" not in finding_names_a
    assert "Intel Alpha" not in finding_names_b


# ---------------------------------------------------------------------------
# Cascade behaviour
# ---------------------------------------------------------------------------

def test_lead_delete_cascades_children_but_not_business_or_other_user(as_user, db_session):
    as_user(USER_A)
    lead_a = create_lead("node/5001", "Cascade Alpha", website="https://ca.example.com")
    audit_a = run_audit(lead_a["id"], response_time_ms=4500.0)

    as_user(USER_B)
    lead_b = create_lead("node/5001", "Cascade Alpha", website="https://ca.example.com")
    audit_b = run_audit(lead_b["id"], response_time_ms=100.0)
    business_id = lead_a["business"]["id"]
    assert lead_b["business"]["id"] == business_id  # shared catalog row

    as_user(USER_A)
    res = client.delete(f"/api/v1/leads/{lead_a['id']}")
    assert res.status_code == 200

    db_session.expire_all()
    # A's children gone
    assert db_session.query(WebsiteAuditModel).filter_by(lead_id=lead_a["id"]).count() == 0
    assert db_session.query(LeadScoreSnapshot).filter_by(lead_id=lead_a["id"]).count() == 0
    assert db_session.query(DetectedOpportunity).filter_by(lead_id=lead_a["id"]).count() == 0
    # Shared business survives; B's records untouched
    assert db_session.query(BusinessModel).filter_by(id=business_id).count() == 1
    assert db_session.query(LeadModel).filter_by(id=lead_b["id"]).count() == 1
    assert db_session.query(WebsiteAuditModel).filter_by(id=audit_b["id"]).count() == 1
    # Referential integrity holds globally
    violations = db_session.execute(text("PRAGMA foreign_key_check")).fetchall()
    assert violations == []

    as_user(USER_B)
    assert client.get(f"/api/v1/leads/{lead_b['id']}").status_code == 200
