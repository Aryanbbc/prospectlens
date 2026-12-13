import pytest
from sqlalchemy.exc import IntegrityError
from app.models.website_audit import WebsiteAuditModel, WebsiteAuditStatusEnum
from app.models.business import BusinessModel
from app.models.lead import LeadModel
from app.models.intelligence import DetectedOpportunity, SignalDefinition
from app.services.intelligence import intelligence_service
from app.core.config import settings

@pytest.fixture
def sample_lead(db_session):
    biz = BusinessModel(
        source="openstreetmap",
        osm_id="node/9999",
        name="Test Cafe",
        category="cafe",
        city="Test City",
        website="http://example.com"
    )
    db_session.add(biz)
    db_session.commit()
    lead = LeadModel(business_id=biz.id, user_id="test-user")
    db_session.add(lead)
    db_session.commit()
    return lead

def test_detect_https_missing(db_session, sample_lead):
    audit = WebsiteAuditModel(
        lead_id=sample_lead.id,
        requested_url="http://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        is_https=False,
    )
    db_session.add(audit)
    db_session.commit()

    opps = intelligence_service.detect_opportunities_for_audit(audit.id)
    assert any(o.signal_id == "HTTPS_MISSING" for o in opps)

def test_detect_viewport_missing(db_session, sample_lead):
    audit = WebsiteAuditModel(
        lead_id=sample_lead.id,
        requested_url="https://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        is_https=True,
        has_viewport_tag=False,
    )
    db_session.add(audit)
    db_session.commit()

    opps = intelligence_service.detect_opportunities_for_audit(audit.id)
    assert any(o.signal_id == "VIEWPORT_MISSING" for o in opps)

def test_detect_seo_title_missing_empty_and_whitespace(db_session, sample_lead):
    # Test empty
    audit1 = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="https://a.com", status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True, page_title="")
    db_session.add(audit1)
    db_session.commit()
    opps1 = intelligence_service.detect_opportunities_for_audit(audit1.id)
    assert any(o.signal_id == "SEO_TITLE_MISSING" for o in opps1)

    # Test whitespace
    audit2 = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="https://b.com", status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True, page_title="   ")
    db_session.add(audit2)
    db_session.commit()
    opps2 = intelligence_service.detect_opportunities_for_audit(audit2.id)
    assert any(o.signal_id == "SEO_TITLE_MISSING" for o in opps2)

def test_detect_website_unreachable_cases(db_session, sample_lead):
    # Test genuine connection failure
    audit1 = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="https://a.com", status=WebsiteAuditStatusEnum.FAILED.value, is_reachable=False, error_category="network")
    db_session.add(audit1)
    db_session.commit()
    opps1 = intelligence_service.detect_opportunities_for_audit(audit1.id)
    assert any(o.signal_id == "WEBSITE_UNREACHABLE" for o in opps1)

    # Test HTTP 404 (reachable, but error status)
    audit2 = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="https://b.com", status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True, http_status=404)
    db_session.add(audit2)
    db_session.commit()
    opps2 = intelligence_service.detect_opportunities_for_audit(audit2.id)
    assert not any(o.signal_id == "WEBSITE_UNREACHABLE" for o in opps2)

def test_detect_slow_response(db_session, sample_lead, monkeypatch):
    monkeypatch.setattr(settings, "SLOW_RESPONSE_THRESHOLD_MS", 1000.0)
    audit = WebsiteAuditModel(
        lead_id=sample_lead.id,
        requested_url="https://example.com",
        status=WebsiteAuditStatusEnum.COMPLETED.value,
        is_reachable=True,
        response_time_ms=1500.0
    )
    db_session.add(audit)
    db_session.commit()

    opps = intelligence_service.detect_opportunities_for_audit(audit.id)
    assert any(o.signal_id == "SLOW_RESPONSE" for o in opps)

def test_idempotent_processing(db_session, sample_lead):
    audit = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="http://a.com", status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True, is_https=False)
    db_session.add(audit)
    db_session.commit()

    opps1 = intelligence_service.detect_opportunities_for_audit(audit.id)
    opps2 = intelligence_service.detect_opportunities_for_audit(audit.id)

    count = db_session.query(DetectedOpportunity).filter(DetectedOpportunity.audit_id == audit.id).count()
    assert count == len(opps1)
    assert count == len(opps2)

def test_historical_audit_preservation(db_session, sample_lead):
    # Audit 1: No HTTPS
    audit1 = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="http://a.com", status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True, is_https=False)
    db_session.add(audit1)
    db_session.commit()
    intelligence_service.detect_opportunities_for_audit(audit1.id)

    # Audit 2: HTTPS
    audit2 = WebsiteAuditModel(lead_id=sample_lead.id, requested_url="https://a.com", status=WebsiteAuditStatusEnum.COMPLETED.value, is_reachable=True, is_https=True)
    db_session.add(audit2)
    db_session.commit()
    intelligence_service.detect_opportunities_for_audit(audit2.id)

    # Ensure opportunities still exist for Audit 1
    opps1 = db_session.query(DetectedOpportunity).filter(DetectedOpportunity.audit_id == audit1.id).all()
    assert any(o.signal_id == "HTTPS_MISSING" for o in opps1)

    # Audit 2 should not have HTTPS_MISSING
    opps2 = db_session.query(DetectedOpportunity).filter(DetectedOpportunity.audit_id == audit2.id).all()
    assert not any(o.signal_id == "HTTPS_MISSING" for o in opps2)
