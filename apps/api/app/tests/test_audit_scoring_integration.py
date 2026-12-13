"""Phase 7.5 — Automatic Scoring Pipeline Integration Tests.

Exercises the production audit workflow (POST /website-audits) end-to-end:
audit persistence -> signal detection -> automatic scoring -> snapshot.
The external website transport is stubbed at fetch_and_audit_url; the real
detection and scoring services run unmocked on the success path.
"""

import logging
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.models.business import BusinessModel
from app.models.lead import LeadModel
from app.models.website_audit import WebsiteAuditModel
from app.models.intelligence import LeadScoreSnapshot, DetectedOpportunity
from app.services.intelligence import intelligence_service
from app.services.scoring import ScoringService

client = TestClient(app)


def _make_lead(db_session, osm_id, name="Integration Cafe"):
    biz = BusinessModel(source="openstreetmap", osm_id=osm_id, name=name,
                        category="cafe", city="Vijayawada",
                        website="http://example.com", website_status="Website listed")
    db_session.add(biz)
    db_session.commit()
    db_session.refresh(biz)
    lead = LeadModel(business_id=biz.id, user_id="test-user", status="new")
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)
    return lead


def _audit_payload(**overrides):
    payload = {
        "status": "completed",
        "error_category": None,
        "http_status": 200,
        "is_reachable": True,
        "response_time_ms": 200.0,
        "response_size_bytes": 1234,
        "content_type": "text/html",
        "is_https": True,
        "tls_verification_status": True,
        "page_title": "Home",
        "meta_description": None,
        "has_viewport_tag": True,
        "tel_link_count": 0,
        "mailto_link_count": 0,
        "image_count": 0,
        "images_with_alt_count": 0,
    }
    payload.update(overrides)
    return payload


def _run_audit(lead_id, payload):
    with patch("app.services.website_audit.fetch_and_audit_url",
               new=AsyncMock(return_value=payload)):
        return client.post(f"/api/v1/leads/{lead_id}/website-audits")


def _snapshots_for(db_session, lead_id):
    return (db_session.query(LeadScoreSnapshot)
            .filter(LeadScoreSnapshot.lead_id == lead_id)
            .order_by(LeadScoreSnapshot.id.asc()).all())


def test_successful_audit_creates_snapshot_for_exact_audit(db_session):
    lead = _make_lead(db_session, "node/int1")
    # HTTP, no viewport -> HTTPS_MISSING (30) + VIEWPORT_MISSING (15) = 45
    resp = _run_audit(lead.id, _audit_payload(is_https=False, has_viewport_tag=False))
    assert resp.status_code == 201
    body = resp.json()

    snaps = _snapshots_for(db_session, lead.id)
    assert len(snaps) == 1
    snap = snaps[0]
    assert snap.lead_id == lead.id
    assert snap.audit_id == body["id"]
    assert snap.score == 45
    assert snap.algorithm_version == "1.0.0"

    breakdown = snap.breakdown
    assert breakdown["source_audit_id"] == body["id"]
    assert {s["signal_id"] for s in breakdown["signals_considered"]} == {
        "HTTPS_MISSING", "VIEWPORT_MISSING"}
    assert breakdown["category_totals"]["security"]["contribution"] == 30.0
    assert breakdown["category_totals"]["mobile"]["contribution"] == 15.0
    assert breakdown["calculation"] == {"raw_total": 45.0, "cap": 100, "final_score": 45}
    # M1 metadata snapshotted too
    https = next(s for s in breakdown["signals_considered"] if s["signal_id"] == "HTTPS_MISSING")
    assert https["title"] and https["metadata_source"] == "snapshot"

    # Persisted opportunities belong to the same audit
    opps = db_session.query(DetectedOpportunity).filter(
        DetectedOpportunity.audit_id == body["id"]).all()
    assert {o.signal_id for o in opps} == {"HTTPS_MISSING", "VIEWPORT_MISSING"}


def test_audit_response_contract_unchanged(db_session):
    lead = _make_lead(db_session, "node/int2")
    resp = _run_audit(lead.id, _audit_payload())
    assert resp.status_code == 201
    body = resp.json()
    for field in ("id", "lead_id", "requested_url", "status", "is_reachable",
                  "http_status", "response_time_ms", "is_https", "page_title",
                  "has_viewport_tag", "created_at"):
        assert field in body
    assert body["lead_id"] == lead.id


def test_clean_audit_creates_zero_score_snapshot(db_session):
    lead = _make_lead(db_session, "node/int3")
    resp = _run_audit(lead.id, _audit_payload())  # https, viewport, title, fast
    assert resp.status_code == 201

    snaps = _snapshots_for(db_session, lead.id)
    assert len(snaps) == 1
    assert snaps[0].score == 0
    assert snaps[0].status == "complete"
    assert snaps[0].breakdown["signals_considered"] == []


def test_detection_failure_preserves_audit_and_skips_scoring(db_session):
    lead = _make_lead(db_session, "node/int4")
    with patch.object(intelligence_service, "detect_opportunities_for_audit",
                     side_effect=RuntimeError("detection boom")), \
         patch.object(ScoringService, "score_lead") as mock_score:
        resp = _run_audit(lead.id, _audit_payload(is_https=False))
        mock_score.assert_not_called()

    assert resp.status_code == 201
    audit_id = resp.json()["id"]
    assert db_session.query(WebsiteAuditModel).filter(
        WebsiteAuditModel.id == audit_id).first() is not None
    assert db_session.query(LeadScoreSnapshot).count() == 0
    assert db_session.query(DetectedOpportunity).count() == 0


def test_scoring_failure_preserves_audit_and_opportunities(db_session, caplog):
    lead = _make_lead(db_session, "node/int5")
    with patch.object(ScoringService, "score_lead",
                     side_effect=RuntimeError("scoring boom")):
        with caplog.at_level(logging.ERROR, logger="app.services.website_audit"):
            resp = _run_audit(lead.id, _audit_payload(is_https=False))

    assert resp.status_code == 201  # not converted to HTTP 500
    body = resp.json()
    assert db_session.query(WebsiteAuditModel).filter(
        WebsiteAuditModel.id == body["id"]).first() is not None
    opps = db_session.query(DetectedOpportunity).filter(
        DetectedOpportunity.audit_id == body["id"]).all()
    assert {o.signal_id for o in opps} == {"HTTPS_MISSING"}
    assert db_session.query(LeadScoreSnapshot).count() == 0
    # Failure logged with lead + audit context
    assert any(f"lead {lead.id}" in r.message and f"audit {body['id']}" in r.message
               for r in caplog.records)

    # Retry is possible: unpatched scoring now succeeds idempotently
    ScoringService.score_lead(lead.id, audit_id=body["id"])
    assert len(_snapshots_for(db_session, lead.id)) == 1


def test_repeated_scoring_same_audit_is_idempotent(db_session):
    lead = _make_lead(db_session, "node/int6")
    resp = _run_audit(lead.id, _audit_payload(is_https=False))
    audit_id = resp.json()["id"]
    assert len(_snapshots_for(db_session, lead.id)) == 1

    ScoringService.score_lead(lead.id, audit_id=audit_id)
    ScoringService.score_lead(lead.id, audit_id=audit_id)
    snaps = _snapshots_for(db_session, lead.id)
    assert len(snaps) == 1


def test_subsequent_audit_separate_snapshot_no_mixing(db_session):
    lead = _make_lead(db_session, "node/int7")
    resp1 = _run_audit(lead.id, _audit_payload(is_https=False, has_viewport_tag=False))
    assert resp1.status_code == 201
    resp2 = _run_audit(lead.id, _audit_payload())  # clean
    assert resp2.status_code == 201

    snaps = _snapshots_for(db_session, lead.id)
    assert len(snaps) == 2
    assert snaps[0].audit_id == resp1.json()["id"] and snaps[0].score == 45
    assert snaps[1].audit_id == resp2.json()["id"] and snaps[1].score == 0
    assert snaps[1].breakdown["signals_considered"] == []


def test_explicit_audit_targeting_scores_requested_audit(db_session):
    lead = _make_lead(db_session, "node/int8")
    resp1 = _run_audit(lead.id, _audit_payload(is_https=False, has_viewport_tag=False))
    audit1_id = resp1.json()["id"]
    resp2 = _run_audit(lead.id, _audit_payload())  # newer clean audit exists
    audit2_id = resp2.json()["id"]

    # Remove audit1 snapshot, then score targeting audit1 explicitly:
    # must use audit1's findings despite audit2 being newer.
    db_session.query(LeadScoreSnapshot).filter(
        LeadScoreSnapshot.audit_id == audit1_id).delete()
    db_session.commit()
    result = ScoringService.score_lead(lead.id, audit_id=audit1_id)
    assert result["source_audit_id"] == audit1_id
    assert result["score"] == 45

    # Targeting audit1 for a different lead must not leak its snapshot
    other = _make_lead(db_session, "node/int9")
    result_other = ScoringService.calculate_score(other.id, audit_id=audit2_id)
    assert result_other["status"] == "unavailable"
    assert result_other["source_audit_id"] is None


def test_duplicate_snapshot_insert_violates_unique_constraint(db_session):
    lead = _make_lead(db_session, "node/int10")
    resp = _run_audit(lead.id, _audit_payload(is_https=False))
    audit_id = resp.json()["id"]
    existing = _snapshots_for(db_session, lead.id)[0]

    duplicate = LeadScoreSnapshot(
        lead_id=lead.id, audit_id=audit_id, score=existing.score,
        status=existing.status, algorithm_version=existing.algorithm_version,
        breakdown={}, config_snapshot={}, created_at=datetime.now(timezone.utc),
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    assert len(_snapshots_for(db_session, lead.id)) == 1
