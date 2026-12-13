"""Dedicated Clerk authentication security tests.

These tests exercise the REAL verification path (no dependency override —
see the ``real_auth`` marker handling in conftest.py). Tokens are minted
with an ephemeral RSA keypair and genuine RS256 signatures; the backend
verifies against the matching PEM public key via Clerk's official SDK.
"""

import base64
import json
import time

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.config import settings
from app.core.security import get_current_user_id
from app.main import app

pytestmark = pytest.mark.real_auth

ISSUER = "https://test-instance.clerk.accounts.dev"
ORIGIN = "http://localhost:3000"
SUB = "user_test123"


@pytest.fixture(scope="module")
def rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def other_rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def public_pem(rsa_key) -> str:
    return rsa_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()


@pytest.fixture(autouse=True)
def clerk_env(monkeypatch, public_pem):
    """Point the real verifier at the ephemeral test keypair."""
    # Belt-and-braces: ensure no leftover override from other fixtures.
    app.dependency_overrides.pop(get_current_user_id, None)
    monkeypatch.setattr(settings, "CLERK_JWT_KEY", public_pem)
    monkeypatch.setattr(settings, "CLERK_ISSUER", ISSUER)
    monkeypatch.setattr(settings, "CLERK_AUTHORIZED_PARTIES", ORIGIN)
    yield
    app.dependency_overrides.pop(get_current_user_id, None)


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def mint_token(key, claims: dict, header_extra: dict | None = None) -> str:
    header = {"alg": "RS256", "typ": "JWT", "kid": "test-key-1"}
    if header_extra:
        header.update(header_extra)
    signing_input = ".".join(
        [
            _b64url(json.dumps(header, separators=(",", ":")).encode()),
            _b64url(json.dumps(claims, separators=(",", ":")).encode()),
        ]
    )
    signature = key.sign(
        signing_input.encode(), padding.PKCS1v15(), hashes.SHA256()
    )
    return f"{signing_input}.{_b64url(signature)}"


def valid_claims(**overrides) -> dict:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "sub": SUB,
        "azp": ORIGIN,
        "iat": now - 5,
        "nbf": now - 10,
        "exp": now + 600,
        "sid": "sess_test123",
        "v": 2,
    }
    claims.update(overrides)
    return claims


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _request_with(token: str) -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/leads",
        "headers": [[b"authorization", f"Bearer {token}".encode()]],
    }
    return Request(scope)


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_valid_token_returns_correct_sub(rsa_key):
    token = mint_token(rsa_key, valid_claims())
    assert get_current_user_id(_request_with(token)) == SUB


def test_valid_token_accepted_by_protected_endpoints(client, rsa_key):
    token = mint_token(rsa_key, valid_claims())
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 200
    assert (
        client.get("/api/v1/intelligence/insights", headers=bearer(token)).status_code
        == 200
    )


# ---------------------------------------------------------------------------
# Rejection cases — all must be 401 (never 500)
# ---------------------------------------------------------------------------

def test_missing_token_returns_401(client):
    res = client.get("/api/v1/leads")
    assert res.status_code == 401
    assert res.headers.get("www-authenticate") == "Bearer"


def test_malformed_token_returns_401(client):
    for bad in ["not-a-jwt", "aaa.bbb.ccc", ""]:
        res = client.get("/api/v1/leads", headers=bearer(bad))
        assert res.status_code == 401, bad


def test_invalid_signature_returns_401(client, other_rsa_key):
    token = mint_token(other_rsa_key, valid_claims())
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 401


def test_expired_token_returns_401(client, rsa_key):
    now = int(time.time())
    token = mint_token(rsa_key, valid_claims(iat=now - 7200, nbf=now - 7200, exp=now - 3600))
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 401


def test_future_nbf_returns_401(client, rsa_key):
    now = int(time.time())
    token = mint_token(rsa_key, valid_claims(nbf=now + 3600, exp=now + 7200))
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 401


def test_wrong_issuer_returns_401(client, rsa_key):
    token = mint_token(
        rsa_key, valid_claims(iss="https://attacker.clerk.accounts.dev")
    )
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 401


def test_wrong_azp_returns_401(client, rsa_key):
    token = mint_token(rsa_key, valid_claims(azp="https://evil.example.com"))
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 401


def test_missing_azp_returns_401(client, rsa_key):
    claims = valid_claims()
    del claims["azp"]
    token = mint_token(rsa_key, claims)
    assert client.get("/api/v1/leads", headers=bearer(token)).status_code == 401


def test_unsupported_token_type_returns_401(client):
    # Clerk API-key-prefixed tokens are not session tokens.
    res = client.get("/api/v1/leads", headers=bearer("ak_test_faketokenvalue"))
    assert res.status_code == 401


def test_dependency_rejects_bad_token_without_decoding_trust(rsa_key, other_rsa_key):
    from fastapi import HTTPException

    token = mint_token(other_rsa_key, valid_claims())
    with pytest.raises(HTTPException) as excinfo:
        get_current_user_id(_request_with(token))
    assert excinfo.value.status_code == 401


# ---------------------------------------------------------------------------
# Configuration failure modes — fail closed
# ---------------------------------------------------------------------------

def test_missing_config_fails_closed(client, monkeypatch, rsa_key):
    monkeypatch.setattr(settings, "CLERK_JWT_KEY", None)
    token = mint_token(rsa_key, valid_claims())
    res = client.get("/api/v1/leads", headers=bearer(token))
    assert res.status_code == 503
    # Public endpoints unaffected by auth misconfiguration.
    assert client.get("/health").status_code == 200


def test_wildcard_authorized_parties_fails_closed(client, monkeypatch, rsa_key):
    monkeypatch.setattr(settings, "CLERK_AUTHORIZED_PARTIES", "*")
    token = mint_token(rsa_key, valid_claims())
    res = client.get("/api/v1/leads", headers=bearer(token))
    assert res.status_code == 503


def test_malformed_authorized_parties_fails_closed(client, monkeypatch, rsa_key):
    monkeypatch.setattr(settings, "CLERK_AUTHORIZED_PARTIES", "not a url")
    token = mint_token(rsa_key, valid_claims())
    res = client.get("/api/v1/leads", headers=bearer(token))
    assert res.status_code == 503


def test_missing_issuer_fails_closed(client, monkeypatch, rsa_key):
    monkeypatch.setattr(settings, "CLERK_ISSUER", "")
    token = mint_token(rsa_key, valid_claims())
    res = client.get("/api/v1/leads", headers=bearer(token))
    assert res.status_code == 503


# ---------------------------------------------------------------------------
# Route surface: public stays public, protected rejects anonymous
# ---------------------------------------------------------------------------

def test_public_endpoints_remain_accessible(client):
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/api/v1/meta").status_code == 200


def test_protected_endpoints_reject_anonymous(client):
    cases = [
        ("GET", "/api/v1/leads", None),
        ("GET", "/api/v1/leads/1", None),
        ("PATCH", "/api/v1/leads/1", {"status": "contacted"}),
        ("DELETE", "/api/v1/leads/1", None),
        ("GET", "/api/v1/leads/1/score", None),
        ("POST", "/api/v1/leads/1/website-audits", None),
        ("GET", "/api/v1/leads/1/website-audits", None),
        ("GET", "/api/v1/website-audits/1", None),
        ("GET", "/api/v1/intelligence/insights", None),
        (
            "GET",
            "/api/v1/discovery/search?city=Vijayawada&category=cafe",
            None,
        ),
        (
            "POST",
            "/api/v1/leads",
            {
                "osm_id": "node/1",
                "name": "Anon Cafe",
                "category": "cafe",
                "city": "Vijayawada, India",
            },
        ),
    ]
    for method, path, body in cases:
        res = client.request(method, path, json=body)
        assert res.status_code == 401, f"{method} {path} -> {res.status_code}"
        assert res.status_code != 500
