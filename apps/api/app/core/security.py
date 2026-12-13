"""Clerk session-token authentication for FastAPI.

Verification is delegated to Clerk's official Python SDK
(`clerk_backend_api.authenticate_request`) using the instance PEM public
key (`CLERK_JWT_KEY`) for networkless RS256 signature verification — no
Clerk secret key and no per-request network call are required. The SDK
validates signature, exp/nbf, and the authorized-party (`azp`) allowlist;
issuer matching is then enforced here against the SDK-verified payload.

Identity (`sub`) is trusted only after all of the above succeeds. It is
never read from request parameters or bodies. Ordinary authentication
failures are always HTTP 401 (fail-closed); missing/unusable server
configuration is HTTP 503. Token contents are never logged or returned.
"""

import logging
from urllib.parse import urlparse

from fastapi import HTTPException, Request, status
from clerk_backend_api import authenticate_request
from clerk_backend_api.security.types import AuthenticateRequestOptions

from app.core.config import settings

logger = logging.getLogger(__name__)

_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


class _AuthConfigError(ValueError):
    """Server-side Clerk configuration is missing or malformed."""


def parse_authorized_parties(raw: str | None) -> list[str]:
    """Parse and validate the comma-separated authorized-parties allowlist.

    Returns normalized origins (scheme://host[:port], no path/query).
    Raises _AuthConfigError on empty config, wildcards, or malformed URLs.
    """
    parties: list[str] = []
    for entry in (raw or "").split(","):
        origin = entry.strip()
        if not origin:
            continue
        if origin == "*":
            raise _AuthConfigError("Wildcard authorized party is not allowed")
        parsed = urlparse(origin)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.netloc
            or parsed.username
            or parsed.password
            or " " in origin
            or any(ch in origin for ch in "*?#")
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise _AuthConfigError("Malformed authorized party origin")
        normalized = f"{parsed.scheme}://{parsed.netloc}"
        if normalized not in parties:
            parties.append(normalized)
    if not parties:
        raise _AuthConfigError("CLERK_AUTHORIZED_PARTIES is empty")
    return parties


def _load_clerk_config() -> tuple[str, str, list[str]]:
    """Load and validate Clerk settings. Raises _AuthConfigError if unusable.

    Settings are read per-request from the shared settings object so tests
    and deployments can reconfigure without restarting imports.
    """
    jwt_key_raw = settings.CLERK_JWT_KEY
    if not jwt_key_raw or not jwt_key_raw.strip():
        raise _AuthConfigError("CLERK_JWT_KEY is not configured")
    # Env vars commonly carry PEMs with literal \n escapes.
    jwt_key = jwt_key_raw.replace("\\n", "\n").strip()
    if "BEGIN PUBLIC KEY" not in jwt_key:
        raise _AuthConfigError("CLERK_JWT_KEY is not a PEM public key")

    issuer = (settings.CLERK_ISSUER or "").strip().rstrip("/")
    if not issuer:
        raise _AuthConfigError("CLERK_ISSUER is not configured")
    parsed_issuer = urlparse(issuer)
    if parsed_issuer.scheme != "https" or not parsed_issuer.netloc:
        raise _AuthConfigError("CLERK_ISSUER must be an https origin")

    parties = parse_authorized_parties(settings.CLERK_AUTHORIZED_PARTIES)
    return jwt_key, issuer, parties


def get_current_user_id(request: Request) -> str:
    """FastAPI dependency: verify the Clerk session token, return its `sub`.

    Raises 503 when authentication is not configured (fail closed), 401 for
    any missing/malformed/invalid/expired/wrong-party/wrong-issuer token.
    """
    try:
        jwt_key, issuer, parties = _load_clerk_config()
    except _AuthConfigError as exc:
        # Configuration detail stays server-side; clients get a generic 503.
        logger.error("Authentication misconfigured: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        )

    try:
        state = authenticate_request(
            request,
            AuthenticateRequestOptions(
                jwt_key=jwt_key,
                authorized_parties=parties,
                accepts_token=["session_token"],
            ),
        )
    except Exception as exc:  # never surface verifier internals as 500 for bad tokens
        logger.warning("Clerk verification failed unexpectedly: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers=_UNAUTHORIZED_HEADERS,
        )

    if not state.is_signed_in or not state.payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers=_UNAUTHORIZED_HEADERS,
        )

    # Issuer enforcement on the SDK-verified payload (SDK does not check iss).
    if state.payload.get("iss") != issuer:
        logger.warning("Rejected token with unexpected issuer")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers=_UNAUTHORIZED_HEADERS,
        )

    sub = state.payload.get("sub")
    if not isinstance(sub, str) or not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers=_UNAUTHORIZED_HEADERS,
        )
    return sub
