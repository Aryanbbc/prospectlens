import pytest
import httpx
import httpcore
import asyncio
import socket
import ssl
from app.providers.website.http import validate_and_resolve_url


def _free_port() -> int:
    """Return a currently-unused TCP port on localhost (controlled infra only)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()


@pytest.mark.asyncio
async def test_transport_behavior():
    """Capture *actual* HTTPX/httpcore transport events via the trace extension.

    The request targets controlled local infrastructure only (127.0.0.1).  No
    external or potentially dangerous destination is contacted.

    Asserts on the real transport arguments observed through the
    ``connection.connect_tcp.started`` and ``connection.start_tls.started``
    trace events, rather than re-inspecting the arguments passed to
    ``AsyncClient.stream()``.
    """
    original_hostname = "example.com"
    # Controlled local pinned IP (never an external destination).
    validated_ip = "127.0.0.1"
    port = _free_port()

    events: list = []

    async def trace_callback(name: str, info: dict) -> None:
        events.append({"name": name, "info": dict(info)})

    # Raw TCP server that accepts the connection but does NOT speak TLS, so
    # httpcore emits ``connection.start_tls.started`` before the handshake
    # fails.  This lets us capture the TLS arguments without a real TLS server.
    async def _handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await reader.read(4096)
        except Exception:
            pass
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass

    server = await asyncio.start_server(_handle, "127.0.0.1", port)
    async with server:
        async with httpx.AsyncClient(
            timeout=5.0, follow_redirects=False, trust_env=False,
        ) as client:
            url = f"https://{validated_ip}:{port}/"
            headers = {"Host": original_hostname}
            request_extensions = {
                "sni_hostname": original_hostname,
                "trace": trace_callback,
            }
            try:
                await client.get(url, headers=headers, extensions=request_extensions)
            except Exception:
                # Expected to fail (no TLS server); the trace events were still
                # emitted and are what we assert on.
                pass

    # --- TCP: connection.connect_tcp.started -------------------------------
    tcp_events = [e for e in events if e["name"].endswith("connect_tcp.started")]
    assert len(tcp_events) > 0, "connection.connect_tcp.started event not captured"
    tcp = tcp_events[0]
    assert tcp["info"]["host"] == validated_ip, \
        f"TCP destination IP is {tcp['info']['host']!r}, expected pinned IP {validated_ip!r}"
    assert tcp["info"]["port"] == port, \
        f"TCP port is {tcp['info']['port']!r}, expected {port}"
    assert tcp["info"]["host"] != original_hostname, \
        "TCP connected to the original hostname instead of the pinned IP"

    # --- TLS: connection.start_tls.started ---------------------------------
    tls_events = [e for e in events if e["name"].endswith("start_tls.started")]
    assert len(tls_events) > 0, "connection.start_tls.started event not captured"
    tls = tls_events[0]
    assert tls["info"]["server_hostname"] == original_hostname, \
        f"TLS server_hostname is {tls['info']['server_hostname']!r}, expected {original_hostname!r}"
    ssl_context = tls["info"]["ssl_context"]
    assert ssl_context is not None, "No SSL context -> TLS certificate verification disabled"
    assert ssl_context.verify_mode == ssl.CERT_REQUIRED, \
        f"TLS certificate verification disabled (verify_mode={ssl_context.verify_mode})"
