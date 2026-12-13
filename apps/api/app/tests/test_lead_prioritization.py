"""Phase 7.4 M2 — Lead Prioritization & Score Sorting API Tests."""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.models.business import BusinessModel
from app.models.lead import LeadModel
from app.models.intelligence import LeadScoreSnapshot, DetectedOpportunity
from app.services.scoring import ScoringService

client = TestClient(app)
BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _make_lead(db_session, osm_id, name="Cafe", status="new"):
    biz = BusinessModel(source="openstreetmap", osm_id=osm_id, name=name,
                        category="cafe", city="Test City", website="http://example.com")
    db_session.add(biz)
    db_session.commit()
    db_session.refresh(biz)
    lead = LeadModel(business_id=biz.id, user_id="test-user", status=status)
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)
    return lead


def _make_snapshot(db_session, lead, score, created_at, algorithm_version="1.0.0", status="complete"):
    snap = LeadScoreSnapshot(
        lead_id=lead.id, audit_id=None, score=score, status=status,
        algorithm_version=algorithm_version,
        breakdown={"signals_considered": [], "category_totals": {},
                   "calculation": {"raw_total": score or 0, "cap": 100, "final_score": score or 0}},
        config_snapshot={}, created_at=created_at,
    )
    db_session.add(snap)
    db_session.commit()
    db_session.refresh(snap)
    return snap


def _ids(data):
    return [row["id"] for row in data]


def test_score_sorting_descending(db_session):
    a = _make_lead(db_session, "node/s1")
    b = _make_lead(db_session, "node/s2")
    c = _make_lead(db_session, "node/s3")
    _make_snapshot(db_session, a, 10, BASE)
    snap_b = _make_snapshot(db_session, b, 50, BASE)
    _make_snapshot(db_session, c, 30, BASE)

    resp = client.get("/api/v1/leads?sort_by=score&order=desc")
    assert resp.status_code == 200
    data = resp.json()
    assert _ids(data) == [b.id, c.id, a.id]
    assert [r["opportunity_score"] for r in data] == [50, 30, 10]
    assert data[0]["score_snapshot_id"] == snap_b.id
    assert data[0]["score_algorithm_version"] == "1.0.0"


def test_score_sorting_ascending(db_session):
    a = _make_lead(db_session, "node/s4")
    b = _make_lead(db_session, "node/s5")
    c = _make_lead(db_session, "node/s6")
    _make_snapshot(db_session, a, 10, BASE)
    _make_snapshot(db_session, b, 50, BASE)
    _make_snapshot(db_session, c, 30, BASE)

    resp = client.get("/api/v1/leads?sort_by=score&order=asc")
    assert resp.status_code == 200
    data = resp.json()
    assert _ids(data) == [a.id, c.id, b.id]
    assert [r["opportunity_score"] for r in data] == [10, 30, 50]


def test_unscored_leads_last_both_directions(db_session):
    scored1 = _make_lead(db_session, "node/u1")
    scored2 = _make_lead(db_session, "node/u2")
    unscored = _make_lead(db_session, "node/u3")
    _make_snapshot(db_session, scored1, 40, BASE)
    _make_snapshot(db_session, scored2, 20, BASE)

    for order, expected in [("desc", [scored1.id, scored2.id, unscored.id]),
                            ("asc", [scored2.id, scored1.id, unscored.id])]:
        resp = client.get(f"/api/v1/leads?sort_by=score&order={order}")
        assert resp.status_code == 200
        data = resp.json()
        assert _ids(data) == expected
        assert data[-1]["opportunity_score"] is None
        assert data[-1]["score_snapshot_id"] is None


def test_latest_snapshot_selection(db_session):
    lead = _make_lead(db_session, "node/l1")
    other = _make_lead(db_session, "node/l2")
    _make_snapshot(db_session, lead, 90, BASE)  # old high score must not win
    latest = _make_snapshot(db_session, lead, 10, BASE + timedelta(days=5))
    _make_snapshot(db_session, other, 50, BASE)

    resp = client.get("/api/v1/leads?sort_by=score&order=desc")
    data = resp.json()
    assert _ids(data) == [other.id, lead.id]
    lead_row = data[1]
    assert lead_row["opportunity_score"] == 10
    assert lead_row["score_snapshot_id"] == latest.id


def test_historical_snapshots_no_duplicate_leads(db_session):
    lead = _make_lead(db_session, "node/d1")
    for i, score in enumerate([10, 20, 30, 40]):
        _make_snapshot(db_session, lead, score, BASE + timedelta(days=i))

    resp = client.get("/api/v1/leads?sort_by=score&order=desc")
    data = resp.json()
    assert _ids(data).count(lead.id) == 1
    assert len(data) == len(set(_ids(data)))


def test_multiple_algorithm_versions_not_mixed(db_session):
    lead = _make_lead(db_session, "node/v1")
    _make_snapshot(db_session, lead, 80, BASE, algorithm_version="1.0.0")
    latest = _make_snapshot(db_session, lead, 25, BASE + timedelta(days=1),
                             algorithm_version="2.0.0")

    resp = client.get(f"/api/v1/leads?sort_by=score&order=desc")
    data = resp.json()
    row = next(r for r in data if r["id"] == lead.id)
    assert row["opportunity_score"] == 25
    assert row["score_snapshot_id"] == latest.id
    assert row["score_algorithm_version"] == "2.0.0"


def test_deterministic_order_for_tied_scores(db_session):
    first = _make_lead(db_session, "node/t1")
    second = _make_lead(db_session, "node/t2")
    third = _make_lead(db_session, "node/t3")
    for lead in (first, second, third):
        _make_snapshot(db_session, lead, 30, BASE)

    for order in ("asc", "desc"):
        resp = client.get(f"/api/v1/leads?sort_by=score&order={order}")
        assert _ids(resp.json()) == [first.id, second.id, third.id]


def test_pagination_after_score_sorting(db_session):
    leads = []
    for i, score in enumerate([50, 10, 40, 20, 30]):
        lead = _make_lead(db_session, f"node/p{i}")
        _make_snapshot(db_session, lead, score, BASE)
        leads.append((lead, score))
    # desc order: 50,40,30,20,10
    expected_desc = [lead.id for lead, _ in sorted(leads, key=lambda x: -x[1])]

    page1 = client.get("/api/v1/leads?sort_by=score&order=desc&skip=0&limit=2").json()
    page2 = client.get("/api/v1/leads?sort_by=score&order=desc&skip=2&limit=2").json()
    page3 = client.get("/api/v1/leads?sort_by=score&order=desc&skip=4&limit=2").json()
    assert _ids(page1) == expected_desc[0:2]
    assert _ids(page2) == expected_desc[2:4]
    assert _ids(page3) == expected_desc[4:5]
    assert not (set(_ids(page1)) & set(_ids(page2)))


def test_status_filter_with_score_sorting(db_session):
    n1 = _make_lead(db_session, "node/f1", status="new")
    n2 = _make_lead(db_session, "node/f2", status="new")
    c1 = _make_lead(db_session, "node/f3", status="contacted")
    _make_snapshot(db_session, n1, 90, BASE)
    _make_snapshot(db_session, n2, 10, BASE)
    _make_snapshot(db_session, c1, 70, BASE)

    resp = client.get("/api/v1/leads?status=new&sort_by=score&order=desc")
    assert resp.status_code == 200
    data = resp.json()
    assert _ids(data) == [n1.id, n2.id]
    assert all(r["status"] == "new" for r in data)


def test_default_sorting_unchanged(db_session):
    a = _make_lead(db_session, "node/def1")
    b = _make_lead(db_session, "node/def2")
    c = _make_lead(db_session, "node/def3")
    _make_snapshot(db_session, a, 10, BASE)
    _make_snapshot(db_session, b, 99, BASE)

    resp = client.get("/api/v1/leads")
    assert resp.status_code == 200
    data = resp.json()
    # Existing behaviour: no score ordering applied (creation order)
    assert _ids(data) == [a.id, b.id, c.id]
    # Scores are still exposed, unscored lead present with null
    scores = {r["id"]: r["opportunity_score"] for r in data}
    assert scores == {a.id: 10, b.id: 99, c.id: None}


def test_invalid_sort_parameters(db_session):
    assert client.get("/api/v1/leads?sort_by=name").status_code == 422
    assert client.get("/api/v1/leads?sort_by=score&order=sideways").status_code == 422


def test_lead_listing_does_not_recalculate_scores(db_session):
    lead = _make_lead(db_session, "node/ro1")
    _make_snapshot(db_session, lead, 30, BASE)
    before_snaps = db_session.query(LeadScoreSnapshot).count()
    before_opps = db_session.query(DetectedOpportunity).count()

    with patch.object(ScoringService, "score_lead") as m_score, \
         patch.object(ScoringService, "calculate_score") as m_calc, \
         patch.object(ScoringService, "persist_snapshot") as m_persist:
        resp = client.get("/api/v1/leads?sort_by=score&order=desc")
        assert resp.status_code == 200
        m_score.assert_not_called()
        m_calc.assert_not_called()
        m_persist.assert_not_called()

    assert db_session.query(LeadScoreSnapshot).count() == before_snaps
    assert db_session.query(DetectedOpportunity).count() == before_opps
