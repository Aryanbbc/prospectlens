import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app
from app.models.business import BusinessModel
from app.models.lead import LeadModel
from app.models.website_audit import WebsiteAuditModel
import asyncio

client = TestClient(app)

def test_ip_pinning_verification(db_session):
    async def run():
        # Setup lead with website
        biz = BusinessModel(osm_id="node/201", name="Pinning Cafe", category="cafe", city="Vijayawada", website="https://pinning.com", website_status="Website listed")
        db_session.add(biz)
        db_session.commit()
        db_session.refresh(biz)
        lead = LeadModel(business_id=biz.id, user_id="test-user", status="new")
        db_session.add(lead)
        db_session.commit()
        db_session.refresh(lead)
        lead_id = lead.id

        # We need to mock validate_and_resolve_url to return a controlled IP
        with patch("app.providers.website.http.validate_and_resolve_url",
                return_value=("https://pinning.com", "pinning.com", 443, ["93.184.216.34"])) as mock_validate:
            with patch("httpx.AsyncClient.stream") as mock_stream:
                # Setup a mock stream response
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.headers = {"content-type": "text/html"}
                mock_response.aiter_bytes.return_value = []

                # Use __aenter__ for Async context manager
                mock_stream.return_value.__aenter__.return_value = mock_response

                client.post(f"/api/v1/leads/{lead_id}/website-audits")

                # Verify the call
                # The URL should have 93.184.216.34, and Host should be pinning.com
                call_args = mock_stream.call_args
                called_url = call_args[0][1]
                called_kwargs = call_args[1]

                assert "93.184.216.34" in called_url
                assert "pinning.com" not in called_url # Hostname should be gone from URL
                assert called_kwargs["headers"]["Host"] == "pinning.com"
                assert called_kwargs["extensions"]["sni_hostname"] == "pinning.com"
    asyncio.run(run())

def test_audit_no_website(db_session):
    biz = BusinessModel(osm_id="node/102", name="No Web Cafe", category="cafe", city="Vijayawada", website_status="No website listed")
    db_session.add(biz)
    db_session.commit()
    db_session.refresh(biz)
    lead = LeadModel(business_id=biz.id, user_id="test-user", status="new")
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)
    lead_id = lead.id

    response = client.post(f"/api/v1/leads/{lead_id}/website-audits")
    assert response.status_code == 400
    assert "No website listed" in response.json()["detail"]

def test_ssrf_validation_cases():
    from app.providers.website.http import validate_and_resolve_url, SSRFError

    # Unsupported scheme
    with pytest.raises(SSRFError):
        validate_and_resolve_url("ftp://example.com")

    # Localhost
    with pytest.raises(SSRFError):
        validate_and_resolve_url("http://localhost/admin")

    # Embedded credentials
    with pytest.raises(SSRFError):
        validate_and_resolve_url("https://user:pass@example.com")

    # Non-standard port
    with pytest.raises(SSRFError):
        validate_and_resolve_url("http://example.com:8080")
