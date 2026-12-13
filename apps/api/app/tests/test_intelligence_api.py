"""Phase 7.4 — Milestone 1: Scoring Explainability API Tests."""

import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from unittest.mock import patch

from app.main import app
from app.models.business import BusinessModel
from app.models.lead import LeadModel
from app.models.website_audit import WebsiteAuditModel, WebsiteAuditStatusEnum
from app.models.intelligence import LeadScoreSnapshot, DetectedOpportunity, SignalDefinition
from app.services.scoring import ScoringService
from app.services.intelligence import intelligence_service

client = TestClient(app)


def _make_lead(db_session, osm_id):
    biz = BusinessModel(
        source="openstreetmap", osm_id=osm_id, name="Second Cafe",
        category="cafe", city="Test City", website="http://example.com",
    )
    db_session.add(biz)
    db_session.commit()
    db_session.refresh(biz)
    lead = LeadModel(business_id=biz.id, user_id="test-user")
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)
    return lead


def _make_snapshot(db_session, lead, breakdown, score=30, status="complete",
                   algorithm_version="1.0.0", audit_id=None, created_at=None):
    snap = LeadScoreSnapshot(
        lead_id=lead.id, audit_id=audit_id, score=score, status=status,
        algorithm_version=algorithm_version, breakdown=breakdown,
        config_snapshot={}, created_at=created_at or datetime.now(timezone.utc),
    )
    db_session.add(snap)
    db_session.commit()
    db_session.refresh(snap)
    return snap


def _make_audit(db_session, lead, **overrides):
    fields = dict(
        lead_id=lead.id, requested_url="http://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True,
        is_https=False, has_viewport_tag=True, page_title="Home",
        created_at=datetime.now(timezone.utc),
    )
    fields.update(overrides)
    audit = WebsiteAuditModel(**fields)
    db_session.add(audit)
    db_session.commit()
    db_session.refresh(audit)
    return audit


def test_get_lead_score_success(db_session, sample_business_db):
    """Successfully retrieve score explainability for a lead with a valid snapshot."""
    lead = sample_business_db

    # Create audit
    audit = WebsiteAuditModel(
        lead_id=lead.id,
        requested_url="http://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        is_https=False,
        has_viewport_tag=True,
        page_title="Home",
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(audit)
    db_session.commit()

    # Detect opportunities and score lead (which persists snapshot)
    intelligence_service.detect_opportunities_for_audit(audit.id)
    score_result = ScoringService.score_lead(lead.id)

    # Call API endpoint
    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()

    assert data["lead_id"] == lead.id
    assert data["score"] == score_result["score"]
    assert data["status"] == score_result["status"]
    assert data["algorithm_version"] == "1.0.0"
    assert data["source_audit_id"] == audit.id
    assert len(data["signals_considered"]) > 0
    # Check signal metadata captured in the snapshot
    for sig in data["signals_considered"]:
        assert "title" in sig
        assert "explanation" in sig
        assert sig["metadata_source"] == "snapshot"
        assert sig["title"]
        assert sig["explanation"]


def test_get_lead_score_nonexistent_lead(db_session):
    """Retrieving score for a nonexistent lead should return 404."""
    response = client.get("/api/v1/leads/99999/score")
    assert response.status_code == 404


def test_get_lead_score_missing_snapshot(db_session, sample_business_db):
    """Retrieving score for an existing lead with no snapshots should return 404."""
    lead = sample_business_db
    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 404


def test_get_lead_score_latest_selection_and_stability(db_session, sample_business_db):
    """Ensure latest snapshot is returned and historical snapshots remain stable."""
    lead = sample_business_db

    # Old audit (with issue)
    audit1 = WebsiteAuditModel(
        lead_id=lead.id,
        requested_url="http://old.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        is_https=False,
        created_at=datetime.now(timezone.utc) - timedelta(days=10),
    )
    db_session.add(audit1)
    db_session.commit()
    intelligence_service.detect_opportunities_for_audit(audit1.id)
    res1 = ScoringService.score_lead(lead.id)

    # New audit (no issues)
    audit2 = WebsiteAuditModel(
        lead_id=lead.id,
        requested_url="https://new.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        is_https=True,
        has_viewport_tag=True,
        page_title="Home",
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(audit2)
    db_session.commit()
    intelligence_service.detect_opportunities_for_audit(audit2.id)
    res2 = ScoringService.score_lead(lead.id)

    # API should return the latest score (from audit2 -> score 0)
    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["source_audit_id"] == audit2.id
    assert data["score"] == 0


def test_get_lead_score_read_only_guarantee(db_session, sample_business_db):
    """Verify that calling the score endpoint does not create or modify records."""
    lead = sample_business_db

    audit = WebsiteAuditModel(
        lead_id=lead.id,
        requested_url="http://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        is_https=False,
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(audit)
    db_session.commit()
    intelligence_service.detect_opportunities_for_audit(audit.id)
    ScoringService.score_lead(lead.id)

    initial_snapshot_count = db_session.query(LeadScoreSnapshot).count()
    initial_opportunity_count = db_session.query(DetectedOpportunity).count()
    snap_before = db_session.query(LeadScoreSnapshot).order_by(LeadScoreSnapshot.id.desc()).first()
    initial_created_at = snap_before.created_at

    with patch.object(ScoringService, "score_lead") as mock_score, \
         patch.object(ScoringService, "calculate_score") as mock_calc, \
         patch.object(ScoringService, "persist_snapshot") as mock_persist, \
         patch.object(intelligence_service, "detect_opportunities_for_audit") as mock_detect:
        response = client.get(f"/api/v1/leads/{lead.id}/score")
        assert response.status_code == 200
        mock_score.assert_not_called()
        mock_calc.assert_not_called()
        mock_persist.assert_not_called()
        mock_detect.assert_not_called()

    final_snapshot_count = db_session.query(LeadScoreSnapshot).count()
    final_opportunity_count = db_session.query(DetectedOpportunity).count()

    assert final_snapshot_count == initial_snapshot_count
    assert final_opportunity_count == initial_opportunity_count
    db_session.refresh(snap_before)
    assert snap_before.created_at == initial_created_at


# ------------------------------------------------------------------
# Phase 7.4 M1 remediation tests
# ------------------------------------------------------------------

def test_get_lead_score_missing_signal_metadata(db_session, sample_business_db):
    """Missing/unavailable signal metadata returns nulls, correct metadata_source."""
    lead = sample_business_db

    # (a) Legacy snapshot: no title/explanation captured in breakdown.
    # SignalDefinition exists in DB, but API must NOT enrich from it.
    _make_snapshot(db_session, lead, breakdown={
        "signals_considered": [{
            "signal_id": "HTTPS_MISSING", "severity": "high",
            "confidence": "high", "contribution": 30.0,
        }],
        "signals_excluded": [], "category_totals": {}, "calculation": {},
    }, score=30)
    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    sig = response.json()["signals_considered"][0]
    assert sig["title"] is None
    assert sig["explanation"] is None
    assert sig["metadata_source"] == "unavailable"

    # (b) New scoring when definition is missing at scoring time:
    # explicit nulls persisted, metadata_source="snapshot".
    # This simulates a legacy orphan opportunity (created before FK
    # enforcement existed). Arranged over a raw sqlite3 connection so FK
    # toggling is deterministic (the pragma is a no-op inside an open
    # transaction and pooled SQLAlchemy connections are not guaranteed
    # to be the same one across commits).
    import sqlite3

    from app.core.database import engine as sa_engine

    lead2 = _make_lead(db_session, "node/9991")
    audit2 = _make_audit(db_session, lead2)
    raw = sqlite3.connect(sa_engine.url.database)
    try:
        raw.execute("PRAGMA foreign_keys=OFF")
        raw.execute(
            "DELETE FROM signal_definitions WHERE signal_id = 'HTTPS_MISSING'"
        )
        raw.execute(
            "INSERT INTO detected_opportunities"
            " (lead_id, audit_id, signal_id, evidence, detected_at, algorithm_version)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                lead2.id,
                audit2.id,
                "HTTPS_MISSING",
                '{"confidence": "high"}',
                datetime.now(timezone.utc).replace(tzinfo=None).isoformat(sep=" "),
                "1.0.0",
            ),
        )
        raw.commit()
    finally:
        raw.close()
    db_session.expire_all()
    ScoringService.score_lead(lead2.id)

    response = client.get(f"/api/v1/leads/{lead2.id}/score")
    assert response.status_code == 200
    sig2 = response.json()["signals_considered"][0]
    assert sig2["title"] is None
    assert sig2["explanation"] is None
    assert sig2["metadata_source"] == "snapshot"


def test_get_lead_score_empty_and_incomplete_breakdown(db_session, sample_business_db):
    """Empty/incomplete breakdowns are handled safely with documented defaults."""
    lead = sample_business_db
    snap = _make_snapshot(db_session, lead, breakdown={}, score=0, status="unavailable")

    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["signals_considered"] == []
    assert data["signals_excluded"] == []
    assert data["category_totals"] == {}
    assert data["calculation"] == {}

    # Missing category_totals/calculation, incomplete signal entry
    snap.breakdown = {"signals_considered": [{"signal_id": "HTTPS_MISSING"}]}
    db_session.commit()
    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["category_totals"] == {}
    assert data["calculation"] == {}
    assert data["signals_considered"][0]["title"] is None
    assert data["signals_considered"][0]["metadata_source"] == "unavailable"

    # Missing signals_considered, present category_totals
    snap.breakdown = {"category_totals": {"security": {"contribution": 30.0}}}
    db_session.commit()
    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["signals_considered"] == []
    assert data["category_totals"] == {"security": {"contribution": 30.0}}
    assert data["calculation"] == {}


def test_get_lead_score_multiple_algorithm_versions(db_session, sample_business_db):
    """Latest snapshot by created_at wins across algorithm versions; no mixing."""
    lead = sample_business_db
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)

    _make_snapshot(db_session, lead, breakdown={
        "signals_considered": [{"signal_id": "HTTPS_MISSING"}],
        "category_totals": {"security": {"contribution": 30.0}},
        "calculation": {"raw_total": 30.0, "cap": 100, "final_score": 30},
    }, score=30, algorithm_version="1.0.0", created_at=base)
    _make_snapshot(db_session, lead, breakdown={
        "signals_considered": [{"signal_id": "SEO_TITLE_MISSING"}],
        "category_totals": {"seo": {"contribution": 15.0}},
        "calculation": {"raw_total": 15.0, "cap": 100, "final_score": 15},
    }, score=15, algorithm_version="1.5.0", created_at=base + timedelta(days=1))
    latest = _make_snapshot(db_session, lead, breakdown={
        "signals_considered": [{"signal_id": "VIEWPORT_MISSING"}],
        "category_totals": {"mobile": {"contribution": 10.0}},
        "calculation": {"raw_total": 10.0, "cap": 100, "final_score": 10},
    }, score=10, algorithm_version="2.0.0", created_at=base + timedelta(days=2))

    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["snapshot_id"] == latest.id
    assert data["algorithm_version"] == "2.0.0"
    assert data["score"] == 10
    assert [s["signal_id"] for s in data["signals_considered"]] == ["VIEWPORT_MISSING"]
    assert set(data["category_totals"]) == {"mobile"}


def test_get_lead_score_cross_lead_isolation(db_session, sample_business_db):
    """A lead's score never exposes another lead's snapshot, audit, or signals."""
    lead_a = sample_business_db
    lead_b = _make_lead(db_session, "node/9992")
    lead_c = _make_lead(db_session, "node/9993")  # no snapshot
    audit_a = _make_audit(db_session, lead_a, requested_url="http://a.example.com")
    audit_b = _make_audit(db_session, lead_b, requested_url="http://b.example.com")

    _make_snapshot(db_session, lead_a, breakdown={
        "signals_considered": [{"signal_id": "HTTPS_MISSING", "title": "A-title",
                                "explanation": "A-expl", "metadata_source": "snapshot"}],
        "category_totals": {"security": {"contribution": 30.0}},
        "calculation": {"raw_total": 30.0, "cap": 100, "final_score": 30},
    }, score=30, audit_id=audit_a.id)
    _make_snapshot(db_session, lead_b, breakdown={
        "signals_considered": [{"signal_id": "VIEWPORT_MISSING", "title": "B-title",
                                "explanation": "B-expl", "metadata_source": "snapshot"}],
        "category_totals": {"mobile": {"contribution": 15.0}},
        "calculation": {"raw_total": 15.0, "cap": 100, "final_score": 15},
    }, score=15, audit_id=audit_b.id)

    response = client.get(f"/api/v1/leads/{lead_a.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["lead_id"] == lead_a.id
    assert data["score"] == 30
    assert data["source_audit_id"] == audit_a.id
    assert [s["signal_id"] for s in data["signals_considered"]] == ["HTTPS_MISSING"]
    assert "VIEWPORT_MISSING" not in str(data)
    assert "B-title" not in str(data)

    # Lead with no snapshot -> 404 (existing convention), nothing leaked
    response_c = client.get(f"/api/v1/leads/{lead_c.id}/score")
    assert response_c.status_code == 404


def test_get_lead_score_historical_metadata_stability(db_session, sample_business_db):
    """Editing a SignalDefinition must not change an old snapshot's explanation."""
    lead = sample_business_db
    audit = _make_audit(db_session, lead)
    intelligence_service.detect_opportunities_for_audit(audit.id)
    ScoringService.score_lead(lead.id)

    definition = db_session.query(SignalDefinition).filter(
        SignalDefinition.signal_id == "HTTPS_MISSING"
    ).first()
    original_title, original_explanation = definition.title, definition.explanation

    before = client.get(f"/api/v1/leads/{lead.id}/score").json()
    https_before = next(s for s in before["signals_considered"] if s["signal_id"] == "HTTPS_MISSING")
    assert https_before["title"] == original_title
    assert https_before["explanation"] == original_explanation

    definition.title = "CHANGED TITLE"
    definition.explanation = "CHANGED EXPLANATION"
    db_session.commit()

    after = client.get(f"/api/v1/leads/{lead.id}/score").json()
    https_after = next(s for s in after["signals_considered"] if s["signal_id"] == "HTTPS_MISSING")
    assert https_after["title"] == original_title
    assert https_after["explanation"] == original_explanation
    assert https_after["title"] != "CHANGED TITLE"
    assert https_after["metadata_source"] == "snapshot"


def test_get_lead_score_category_and_calculation_fidelity(db_session, sample_business_db):
    """API faithfully returns persisted category_totals and calculation."""
    lead = sample_business_db
    audit = _make_audit(db_session, lead, response_time_ms=5000.0)
    intelligence_service.detect_opportunities_for_audit(audit.id)
    ScoringService.score_lead(lead.id)

    snap = db_session.query(LeadScoreSnapshot).filter(
        LeadScoreSnapshot.lead_id == lead.id
    ).order_by(LeadScoreSnapshot.created_at.desc()).first()
    persisted = dict(snap.breakdown)
    assert persisted["category_totals"]["security"]["contribution"] == 30.0
    assert persisted["category_totals"]["performance"]["contribution"] == 15.0
    assert persisted["calculation"] == {"raw_total": 45.0, "cap": 100, "final_score": 45}

    response = client.get(f"/api/v1/leads/{lead.id}/score")
    assert response.status_code == 200
    data = response.json()
    assert data["category_totals"] == persisted["category_totals"]
    assert data["calculation"] == persisted["calculation"]
    assert data["calculation"]["raw_total"] == 45.0
    assert data["calculation"]["cap"] == 100
    assert data["calculation"]["final_score"] == 45
    assert data["score"] == 45
