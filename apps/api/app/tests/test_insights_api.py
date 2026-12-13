"""Phase 7.4 M3a — Actionable Intelligence API Tests."""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.models.business import BusinessModel
from app.models.lead import LeadModel
from app.models.website_audit import WebsiteAuditModel, WebsiteAuditStatusEnum
from app.models.intelligence import LeadScoreSnapshot, DetectedOpportunity, SignalDefinition
from app.services.insights import InsightsService
from app.services.intelligence import intelligence_service
from app.services.scoring import ScoringService

client = TestClient(app)
AS_OF = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


def _make_lead(db_session, osm_id, name="Cafe"):
    biz = BusinessModel(source="openstreetmap", osm_id=osm_id, name=name,
                        category="cafe", city="Test City", website="http://example.com")
    db_session.add(biz)
    db_session.commit()
    db_session.refresh(biz)
    lead = LeadModel(business_id=biz.id, user_id="test-user", status="new")
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)
    return lead


def _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=10), **overrides):
    fields = dict(
        lead_id=lead.id, requested_url="http://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True,
        is_https=True, has_viewport_tag=True, page_title="Home",
        created_at=created_at,
    )
    fields.update(overrides)
    audit = WebsiteAuditModel(**fields)
    db_session.add(audit)
    db_session.commit()
    db_session.refresh(audit)
    return audit


def _force_null_created_at(db_session, audit):
    """Set created_at=NULL via UPDATE (constructor default fires on None)."""
    db_session.query(WebsiteAuditModel).filter(
        WebsiteAuditModel.id == audit.id
    ).update({WebsiteAuditModel.created_at: None})
    db_session.commit()
    db_session.refresh(audit)
    return audit


def _make_opp(db_session, lead, audit, signal_id, evidence=None):
    opp = DetectedOpportunity(lead_id=lead.id, audit_id=audit.id, signal_id=signal_id,
                                evidence=evidence or {})
    db_session.add(opp)
    db_session.commit()
    db_session.refresh(opp)
    return opp


def _make_snapshot(db_session, lead, score, created_at, audit_id=None,
                   algorithm_version="1.0.0", status="complete"):
    snap = LeadScoreSnapshot(
        lead_id=lead.id, audit_id=audit_id, score=score, status=status,
        algorithm_version=algorithm_version,
        breakdown={"signals_considered": [], "category_totals": {}, "calculation": {}},
        config_snapshot={}, created_at=created_at,
    )
    db_session.add(snap)
    db_session.commit()
    db_session.refresh(snap)
    return snap


def _insights(db_session, limit=10):
    return InsightsService.get_insights(db_session, "test-user", limit=limit, as_of=AS_OF)


def test_critical_finding_on_latest_audit_returned(db_session):
    lead = _make_lead(db_session, "node/c1", name="Crit Cafe")
    audit = _make_audit(db_session, lead, is_reachable=False,
                        status=WebsiteAuditStatusEnum.FAILED.value)
    intelligence_service.detect_opportunities_for_audit(audit.id)

    data = _insights(db_session)
    assert data["summary"]["critical_leads"] == 1
    assert data["summary"]["critical_findings"] == 1
    finding = data["critical_findings"][0]
    assert finding["lead_id"] == lead.id
    assert finding["business_name"] == "Crit Cafe"
    assert finding["audit_id"] == audit.id
    assert finding["severity"] == "critical"
    assert finding["metadata_source"] == "current_definition"
    assert finding["title"]


def test_critical_finding_on_superseded_audit_excluded(db_session):
    lead = _make_lead(db_session, "node/c2")
    old = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=20),
                      is_reachable=False, status=WebsiteAuditStatusEnum.FAILED.value)
    intelligence_service.detect_opportunities_for_audit(old.id)
    newer = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=1))
    intelligence_service.detect_opportunities_for_audit(newer.id)

    data = _insights(db_session)
    assert data["critical_findings"] == []
    assert data["summary"]["critical_leads"] == 0


def test_latest_audit_equal_timestamps_uses_id_desc(db_session):
    lead = _make_lead(db_session, "node/c3")
    ts = AS_OF - timedelta(days=5)
    older = _make_audit(db_session, lead, created_at=ts, is_reachable=False,
                        status=WebsiteAuditStatusEnum.FAILED.value)
    intelligence_service.detect_opportunities_for_audit(older.id)
    newer = _make_audit(db_session, lead, created_at=ts)  # same ts, higher id, clean
    intelligence_service.detect_opportunities_for_audit(newer.id)

    data = _insights(db_session)
    assert data["critical_findings"] == []


def test_latest_audit_policy_regardless_of_status(db_session):
    lead = _make_lead(db_session, "node/c4")
    _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=9))
    latest = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=2),
                         status=WebsiteAuditStatusEnum.FAILED.value, is_reachable=False)
    _make_opp(db_session, lead, latest, "WEBSITE_UNREACHABLE")

    data = _insights(db_session)
    assert len(data["critical_findings"]) == 1
    assert data["critical_findings"][0]["audit_status"] == "failed"
    assert data["critical_findings"][0]["audit_id"] == latest.id


def test_critical_discovered_by_severity_not_hardcoded_id(db_session):
    lead = _make_lead(db_session, "node/c5")
    audit = _make_audit(db_session, lead)
    db_session.add(SignalDefinition(signal_id="CUSTOM_CRITICAL", category="customcat",
                                    title="Custom Critical", explanation="Custom expl.",
                                    severity="critical"))
    db_session.add(SignalDefinition(signal_id="CUSTOM_HIGH", category="customcat",
                                    title="Custom High", explanation="High expl.",
                                    severity="high"))
    db_session.commit()
    _make_opp(db_session, lead, audit, "CUSTOM_CRITICAL")
    _make_opp(db_session, lead, audit, "CUSTOM_HIGH")

    data = _insights(db_session)
    assert [f["signal_id"] for f in data["critical_findings"]] == ["CUSTOM_CRITICAL"]
    assert data["critical_findings"][0]["category"] == "customcat"


def test_high_priority_sorted_with_tie_break(db_session):
    a = _make_lead(db_session, "node/h1")
    b = _make_lead(db_session, "node/h2")
    c = _make_lead(db_session, "node/h3")
    _make_snapshot(db_session, a, 30, AS_OF - timedelta(days=1))
    _make_snapshot(db_session, b, 50, AS_OF - timedelta(days=1))
    _make_snapshot(db_session, c, 30, AS_OF - timedelta(days=1))

    data = _insights(db_session)
    assert [r["lead_id"] for r in data["high_priority_leads"]] == [b.id, a.id, c.id]
    assert [r["opportunity_score"] for r in data["high_priority_leads"]] == [50, 30, 30]


def test_high_priority_excludes_zero_and_unscored(db_session):
    zero = _make_lead(db_session, "node/h4")
    unscored = _make_lead(db_session, "node/h5")
    scored = _make_lead(db_session, "node/h6")
    _make_snapshot(db_session, zero, 0, AS_OF - timedelta(days=1))
    _make_snapshot(db_session, scored, 20, AS_OF - timedelta(days=1))

    data = _insights(db_session)
    assert [r["lead_id"] for r in data["high_priority_leads"]] == [scored.id]
    assert data["summary"]["total_leads"] == 3
    assert data["summary"]["scored_leads"] == 2


def test_exactly_90_days_not_stale(db_session):
    lead = _make_lead(db_session, "node/s90")
    _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=90))

    data = _insights(db_session)
    assert data["stale_audits"] == []
    assert data["summary"]["stale_audit_leads"] == 0
    assert data["unknown_age_audits"] == []


def test_more_than_90_days_is_stale_with_snapshot_metadata(db_session):
    lead = _make_lead(db_session, "node/s91")
    audit = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=91))
    snap = _make_snapshot(db_session, lead, 20, AS_OF - timedelta(days=90),
                          audit_id=audit.id, status="stale")

    data = _insights(db_session)
    assert data["summary"]["stale_audit_leads"] == 1
    entry = data["stale_audits"][0]
    assert entry["lead_id"] == lead.id
    assert entry["audit_id"] == audit.id
    assert entry["audit_age_days"] == 91.0
    assert entry["age_classification"] == "stale"
    assert entry["latest_snapshot_id"] == snap.id
    assert entry["latest_score"] == 20
    assert entry["latest_score_status"] == "stale"


def test_null_audit_timestamp_is_age_unknown(db_session):
    lead = _make_lead(db_session, "node/snull")
    audit = _force_null_created_at(
        db_session, _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=1))
    )

    data = _insights(db_session)
    assert data["stale_audits"] == []
    assert data["summary"]["unknown_audit_age_leads"] == 1
    entry = data["unknown_age_audits"][0]
    assert entry["audit_id"] == audit.id
    assert entry["audit_age_days"] is None
    assert entry["age_classification"] == "unknown"


def test_timestamped_audit_preferred_over_null(db_session):
    lead = _make_lead(db_session, "node/snull2")
    _force_null_created_at(
        db_session, _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=1))
    )
    dated = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=3),
                        is_reachable=False, status=WebsiteAuditStatusEnum.FAILED.value)
    _make_opp(db_session, lead, dated, "WEBSITE_UNREACHABLE")

    data = _insights(db_session)
    # Latest = dated audit (NULLS LAST), so no unknown-age entry
    assert data["unknown_age_audits"] == []
    assert data["critical_findings"][0]["audit_id"] == dated.id


def test_empty_database_zeroed_summary(db_session):
    data = _insights(db_session)
    assert data["summary"] == {
        "total_leads": 0, "scored_leads": 0, "critical_leads": 0,
        "critical_findings": 0, "stale_audit_leads": 0, "unknown_audit_age_leads": 0,
    }
    assert data["critical_findings"] == []
    assert data["high_priority_leads"] == []
    assert data["stale_audits"] == []
    assert data["unknown_age_audits"] == []
    assert data["category_breakdown"] == []


def test_lead_without_audit_excluded_from_findings(db_session):
    lead = _make_lead(db_session, "node/noaudit")
    _make_snapshot(db_session, lead, 20, AS_OF - timedelta(days=1))

    data = _insights(db_session)
    assert data["summary"]["total_leads"] == 1
    assert data["critical_findings"] == []
    assert data["stale_audits"] == []
    assert data["unknown_age_audits"] == []
    # Snapshot-only lead can still rank by score
    assert [r["lead_id"] for r in data["high_priority_leads"]] == [lead.id]
    assert data["high_priority_leads"][0]["source_audit_id"] is None


def test_category_aggregation_distinct_leads(db_session):
    db_session.add(SignalDefinition(signal_id="CUSTOM_SECURITY", category="security",
                                     title="Custom Security", explanation="Expl.",
                                     severity="high"))
    db_session.commit()
    lead_a = _make_lead(db_session, "node/cat1")
    lead_b = _make_lead(db_session, "node/cat2")
    audit_a = _make_audit(db_session, lead_a)
    audit_b = _make_audit(db_session, lead_b)
    _make_opp(db_session, lead_a, audit_a, "HTTPS_MISSING")
    _make_opp(db_session, lead_a, audit_a, "CUSTOM_SECURITY")
    _make_opp(db_session, lead_b, audit_b, "HTTPS_MISSING")

    data = _insights(db_session)
    security = [c for c in data["category_breakdown"] if c["category"] == "security"]
    https_row = next(c for c in security if c["signal_id"] == "HTTPS_MISSING")
    assert https_row["affected_leads"] == 2
    assert https_row["finding_count"] == 2
    custom_row = next(c for c in security if c["signal_id"] == "CUSTOM_SECURITY")
    assert custom_row["affected_leads"] == 1
    assert custom_row["finding_count"] == 1


def test_historical_findings_not_double_counted(db_session):
    lead = _make_lead(db_session, "node/hist1")
    for days_ago in (30, 20, 10):
        old = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=days_ago))
        _make_opp(db_session, lead, old, "HTTPS_MISSING")
    _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=1))  # latest, clean

    data = _insights(db_session)
    assert data["category_breakdown"] == []
    assert data["summary"]["critical_findings"] == 0


def test_summary_counts_unaffected_by_limit(db_session):
    leads = []
    for i in range(3):
        lead = _make_lead(db_session, f"node/lim{i}")
        audit = _make_audit(db_session, lead, is_reachable=False,
                            status=WebsiteAuditStatusEnum.FAILED.value)
        _make_opp(db_session, lead, audit, "WEBSITE_UNREACHABLE")
        _make_snapshot(db_session, lead, 10 * (i + 1), AS_OF - timedelta(days=1))
        leads.append(lead)

    data = _insights(db_session, limit=1)
    assert len(data["critical_findings"]) == 1
    assert len(data["high_priority_leads"]) == 1
    assert data["summary"]["critical_leads"] == 3
    assert data["summary"]["critical_findings"] == 3
    assert data["summary"]["total_leads"] == 3
    # Category aggregates are full, not limited
    crit = next(c for c in data["category_breakdown"] if c["signal_id"] == "WEBSITE_UNREACHABLE")
    assert crit["affected_leads"] == 3


def test_high_priority_source_audit_metadata(db_session):
    lead = _make_lead(db_session, "node/meta1")
    audit = _make_audit(db_session, lead, created_at=AS_OF - timedelta(days=4),
                        status=WebsiteAuditStatusEnum.COMPLETED.value)
    snap = _make_snapshot(db_session, lead, 45, AS_OF - timedelta(days=3),
                          audit_id=audit.id, algorithm_version="9.9.9")

    data = _insights(db_session)
    row = data["high_priority_leads"][0]
    assert row["snapshot_id"] == snap.id
    assert row["algorithm_version"] == "9.9.9"
    assert row["source_audit_id"] == audit.id
    assert row["source_audit_status"] == "completed"
    assert row["source_audit_created_at"] is not None


def test_cross_lead_isolation_and_linkage(db_session):
    lead_a = _make_lead(db_session, "node/x1", name="Alpha")
    lead_b = _make_lead(db_session, "node/x2", name="Beta")
    audit_a = _make_audit(db_session, lead_a)
    audit_b = _make_audit(db_session, lead_b)
    _make_opp(db_session, lead_a, audit_a, "WEBSITE_UNREACHABLE")
    _make_opp(db_session, lead_b, audit_b, "WEBSITE_UNREACHABLE")

    data = _insights(db_session)
    by_lead = {f["lead_id"]: f for f in data["critical_findings"]}
    assert by_lead[lead_a.id]["business_name"] == "Alpha"
    assert by_lead[lead_a.id]["audit_id"] == audit_a.id
    assert by_lead[lead_b.id]["business_name"] == "Beta"
    assert by_lead[lead_b.id]["audit_id"] == audit_b.id


def test_insights_endpoint_via_http_and_invalid_limit(db_session):
    lead = _make_lead(db_session, "node/http1")
    audit = _make_audit(db_session, lead, created_at=datetime.now(timezone.utc) - timedelta(days=100),
                        is_reachable=False, status=WebsiteAuditStatusEnum.FAILED.value)
    _make_opp(db_session, lead, audit, "WEBSITE_UNREACHABLE")

    resp = client.get("/api/v1/intelligence/insights?limit=5")
    assert resp.status_code == 200
    body = resp.json()
    assert body["summary"]["critical_findings"] == 1
    assert body["summary"]["stale_audit_leads"] == 1
    assert body["critical_findings"][0]["metadata_source"] == "current_definition"

    assert client.get("/api/v1/intelligence/insights?limit=0").status_code == 422
    assert client.get("/api/v1/intelligence/insights?limit=51").status_code == 422


def test_insights_read_only_guarantee(db_session):
    lead = _make_lead(db_session, "node/ro1")
    audit = _make_audit(db_session, lead, is_https=False)
    intelligence_service.detect_opportunities_for_audit(audit.id)
    ScoringService.score_lead(lead.id)

    before = (
        db_session.query(LeadScoreSnapshot).count(),
        db_session.query(DetectedOpportunity).count(),
        db_session.query(WebsiteAuditModel).count(),
        db_session.query(LeadModel).count(),
    )
    snap = db_session.query(LeadScoreSnapshot).first()
    audit_before = (audit.created_at, audit.updated_at if hasattr(audit, "updated_at") else None)
    snap_created = snap.created_at

    with patch.object(ScoringService, "score_lead") as m1, \
         patch.object(ScoringService, "calculate_score") as m2, \
         patch.object(ScoringService, "persist_snapshot") as m3, \
         patch.object(intelligence_service, "detect_opportunities_for_audit") as m4:
        resp = client.get("/api/v1/intelligence/insights?limit=5")
        assert resp.status_code == 200
        m1.assert_not_called()
        m2.assert_not_called()
        m3.assert_not_called()
        m4.assert_not_called()

    after = (
        db_session.query(LeadScoreSnapshot).count(),
        db_session.query(DetectedOpportunity).count(),
        db_session.query(WebsiteAuditModel).count(),
        db_session.query(LeadModel).count(),
    )
    assert after == before
    db_session.refresh(snap)
    db_session.refresh(audit)
    assert snap.created_at == snap_created
    assert (audit.created_at, audit.updated_at if hasattr(audit, "updated_at") else None) == audit_before
