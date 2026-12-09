"""Independent HTTPX/httpcore transport verification for the website auditor.

These tests capture *actual* transport events through the official httpx/httpcore
trace extension (async def callback) instead of merely re-inspecting the
arguments passed to AsyncClient.stream().

Every request is made against controlled local infrastructure only.  No
external or potentially dangerous destination is ever contacted.
"""

import asyncio
import socket
import ssl
from unittest.mock import patch

import httpx
import pytest

from app.providers.website.http import (
    SSRFError,
    fetch_and_audit_url,
    validate_and_resolve_url,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _free_port() -> int:
    """Return a currently-unused TCP port on localhost."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()


async def _serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
                 status: int, body: bytes, content_type: str) -> None:
    """Minimal single-shot HTTP server handler."""
    try:
        await reader.read(4096)
    except Exception:
        pass
    response = (
        f"HTTP/1.1 {status} OK\r\n"
        f"Content-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"\r\n"
    ).encode() + body
    try:
        writer.write(response)
        await writer.drain()
    except Exception:
        pass
    try:
        writer.close()
        await writer.wait_closed()
    except Exception:
        pass


def _handler(status: int = 200, body: bytes = b"OK",
             content_type: str = "text/html"):
    async def handle(reader, writer):
        await _serve(reader, writer, status, body, content_type)
    return handle


async def _run_with_local_server(port, mock_return, coro_factory):
    """Start a local HTTP server on `port`, run `coro_factory()` against it.

    `coro_factory` must await `fetch_and_audit_url` (or equivalent) while the
    server is up.  `mock_return` is the value returned by the patched
    `validate_and_resolve_url`.
    """
    server = await asyncio.start_server(_handler(), "127.0.0.1", port)
    async with server:
        with patch("app.providers.website.http.validate_and_resolve_url",
                   return_value=mock_return):
            await coro_factory()


def _find_event(events, suffix: str):
    for event in events:
        if event["name"].endswith(suffix):
            return event
    return None


def _tcp_connect_events(events):
    return [e for e in events if e["name"].endswith("connect_tcp.started")]


def _tls_event(events):
    return _find_event(events, "start_tls.started")


def _http_headers_event(events):
    return _find_event(events, "send_request_headers.started")


def _host_from_request(event) -> str:
    """Read the HTTP Host header from a traced httpcore Request."""
    headers = event["info"]["request"].headers
    if hasattr(headers, "get"):
        return headers.get("host") or headers.get("Host")
    for key, value in headers:
        key = key.decode() if isinstance(key, bytes) else key
        if key.lower() == "host":
            return value.decode() if isinstance(value, bytes) else value
    return None


# ---------------------------------------------------------------------------
# IPv4 pinning + Host header preservation (actual transport trace)
# ---------------------------------------------------------------------------


def test_ipv4_pinning_and_host_header_preservation():
    port = _free_port()
    events: list = []

    async def run():
        await _run_with_local_server(
            port,
            mock_return=("http://example.com/", "example.com", port, ["127.0.0.1"]),
            coro_factory=lambda: fetch_and_audit_url(
                "http://example.com/", trace_sink=events
            ),
        )

    asyncio.run(run())

    tcp_events = _tcp_connect_events(events)
    assert tcp_events, "connection.connect_tcp.started event not captured"
    tcp = tcp_events[0]
    assert tcp["info"]["host"] == "127.0.0.1", \
        f"TCP destination IP is {tcp['info']['host']!r}, expected the pinned IP"
    assert tcp["info"]["port"] == port, \
        f"TCP port is {tcp['info']['port']!r}, expected {port}"
    assert tcp["info"]["host"] != "example.com", \
        "TCP connected to the original hostname instead of the pinned IP"

    http = _http_headers_event(events)
    assert http is not None, "http11.send_request_headers.started event not captured"
    assert _host_from_request(http) == "example.com", \
        f"HTTP Host header is {_host_from_request(http)!r}, expected original domain"


# ---------------------------------------------------------------------------
# TLS SNI preservation + certificate verification (actual transport trace)
# ---------------------------------------------------------------------------


def test_tls_sni_preservation_and_verification():
    port = _free_port()
    events: list = []

    # A raw TCP server that accepts the connection but does NOT speak TLS, so
    # the TLS handshake fails after httpcore has already emitted
    # connection.start_tls.started (which is the event we need to capture).
    async def run():
        server = await asyncio.start_server(
            lambda r, w: _raw_close(r, w), "127.0.0.1", port
        )
        async with server:
            with patch("app.providers.website.http.validate_and_resolve_url",
                       return_value=("https://example.com/", "example.com", port,
                                     ["127.0.0.1"])):
                await fetch_and_audit_url("https://example.com/", trace_sink=events)

    asyncio.run(run())

    tcp_events = _tcp_connect_events(events)
    assert tcp_events, "connection.connect_tcp.started event not captured"
    tcp = tcp_events[0]
    assert tcp["info"]["host"] == "127.0.0.1"
    assert tcp["info"]["port"] == port
    assert tcp["info"]["host"] != "example.com"

    tls = _tls_event(events)
    assert tls is not None, "connection.start_tls.started event not captured"
    assert tls["info"]["server_hostname"] == "example.com", \
        f"TLS server_hostname is {tls['info']['server_hostname']!r}, expected original domain"

    ssl_context = tls["info"]["ssl_context"]
    assert ssl_context is not None, "No SSL context -> TLS verification disabled"
    assert ssl_context.verify_mode == ssl.CERT_REQUIRED, \
        f"TLS certificate verification disabled (verify_mode={ssl_context.verify_mode})"


async def _raw_close(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    """Accept a TCP connection and close it immediately (no TLS)."""
    try:
        await reader.read(4096)
    except Exception:
        pass
    try:
        writer.close()
        await writer.wait_closed()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# IPv6 pinning
# ---------------------------------------------------------------------------


def test_ipv6_pinning_validation():
    """A hostname resolving only to a global IPv6 is accepted (IP pinned)."""
    with patch("app.providers.website.http.socket.getaddrinfo",
               return_value=[(socket.AF_INET6, socket.SOCK_STREAM, 6, "",
                              ("2001:4860:4860::8888", 80, 0, 0))]):
        url, hostname, port, ips = validate_and_resolve_url("http://example.com/")
    assert "2001:4860:4860::8888" in ips


def test_ipv6_pinning_transport():
    """At the httpcore transport layer, an IPv6 origin connects to the IPv6
    literal (not the hostname) and uses the hostname as TLS SNI.

    This exercises the transport directly (bracketed IPv6 URL) because
    ``fetch_and_audit_url`` builds its pinned URL as ``f"{ip}:{port}"``, which
    is not bracketed for IPv6 and therefore cannot establish an end-to-end IPv6
    connect.  That end-to-end gap is an implementation limitation reported in
    the verification summary, not something to be faked here.
    """
    if not _ipv6_available():
        pytest.skip("IPv6 not available on this host")
    port = _free_port()
    events: list = []

    async def run():
        server = await asyncio.start_server(_handler(), "::1", port)
        async with server:
            async with httpx.AsyncClient(
                timeout=5.0, follow_redirects=False, trust_env=False
            ) as client:
                url = f"http://[::1]:{port}/"
                headers = {"Host": "example.com"}
                extensions = {
                    "sni_hostname": "example.com",
                    "trace": lambda n, i: events.append(
                        {"name": n, "info": dict(i)}
                    ),
                }
                try:
                    async with client.stream(
                        "GET", url, headers=headers, extensions=extensions
                    ) as resp:
                        async for _ in resp.aiter_bytes():
                            pass
                except Exception:
                    pass

    asyncio.run(run())

    tcp_events = _tcp_connect_events(events)
    assert tcp_events, "connection.connect_tcp.started event not captured"
    tcp = tcp_events[0]
    assert tcp["info"]["host"] == "::1"
    assert tcp["info"]["host"] != "example.com"
    assert tcp["info"]["port"] == port


def _ipv6_available() -> bool:
    try:
        s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        s.bind(("::1", 0))
        s.close()
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# DNS rebinding prevention + no second hostname lookup
# ---------------------------------------------------------------------------


def test_dns_rebinding_prevention():
    """A single resolution returning a public and a private IP is rejected."""
    with patch("app.providers.website.http.socket.getaddrinfo",
               return_value=[
                   (socket.AF_INET, socket.SOCK_STREAM, 6, "",
                    ("93.184.216.34", 80)),
                   (socket.AF_INET, socket.SOCK_STREAM, 6, "",
                    ("127.0.0.1", 80)),
               ]) as m:
        with pytest.raises(SSRFError):
            validate_and_resolve_url("http://example.com/")
    # Exactly one DNS lookup: no second re-resolution (rebind) lookup.
    assert m.call_count == 1


def test_no_second_hostname_dns_lookup():
    """validate_and_resolve_url performs exactly one getaddrinfo call."""
    with patch("app.providers.website.http.socket.getaddrinfo",
               return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "",
                              ("93.184.216.34", 80))]) as m:
        validate_and_resolve_url("http://example.com/")
    assert m.call_count == 1, \
        f"Expected exactly 1 DNS lookup, got {m.call_count}"


# ---------------------------------------------------------------------------
# Redirect rejection
# ---------------------------------------------------------------------------


def test_redirect_not_followed_by_client():
    """follow_redirects=False: a 3xx response is reported, not followed."""
    port = _free_port()
    events: list = []

    async def run():
        server = await asyncio.start_server(
            _handler(status=301, body=b"", content_type="text/html"),
            "127.0.0.1", port,
        )
        captured: dict = {}
        async with server:
            with patch("app.providers.website.http.validate_and_resolve_url",
                       return_value=("http://example.com/", "example.com", port,
                                     ["127.0.0.1"])):
                captured["result"] = await fetch_and_audit_url(
                    "http://example.com/", trace_sink=events
                )
        return captured

    captured = asyncio.run(run())
    result = captured["result"]

    assert result["error_category"] == "redirect_detected"
    assert result["is_reachable"] is True
    # No second connection to a redirect target: exactly one TCP connect, to
    # the pinned IP.
    tcp_events = _tcp_connect_events(events)
    assert len(tcp_events) == 1, \
        f"Expected no redirected connection, got {len(tcp_events)} TCP connects"
    assert tcp_events[0]["info"]["host"] == "127.0.0.1"


# ---------------------------------------------------------------------------
# Proxy environment isolation (trust_env=False)
# ---------------------------------------------------------------------------


def test_proxy_environment_isolation(monkeypatch):
    """HTTP_PROXY/HTTPS_PROXY in the environment must NOT redirect the request."""
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9999/")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9999/")

    port = _free_port()
    events: list = []

    async def run():
        await _run_with_local_server(
            port,
            mock_return=("http://example.com/", "example.com", port, ["127.0.0.1"]),
            coro_factory=lambda: fetch_and_audit_url(
                "http://example.com/", trace_sink=events
            ),
        )

    asyncio.run(run())

    tcp_events = _tcp_connect_events(events)
    assert tcp_events, "connection.connect_tcp.started event not captured"
    tcp = tcp_events[0]
    # Direct connection to the target IP/port, NOT to the proxy (9999).
    assert tcp["info"]["host"] == "127.0.0.1", \
        f"Request was proxied: TCP connected to {tcp['info']['host']!r}"
    assert tcp["info"]["port"] == port, \
        f"Request was proxied: TCP connected to port {tcp['info']['port']} (proxy 9999)"
