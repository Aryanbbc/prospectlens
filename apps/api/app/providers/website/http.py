import ipaddress
import socket
import urllib.parse
import time
import logging
import httpx
from html.parser import HTMLParser
from typing import Optional, Dict, Any, Tuple, List

logger = logging.getLogger(__name__)

class SSRFError(Exception):
    pass


# ---------------------------------------------------------------------------
# Transport tracing instrumentation (security verification only).
#
# The httpcore/httpx trace extension invokes this callback for every real
# transport event (TCP connect, TLS handshake start, HTTP request headers,
# ...).  It is an `async def` because httpcore awaits it for asynchronous
# clients.  Recording the events here lets tests assert on the *actual*
# addresses/arguments used by the transport (TCP destination IP/port, TLS
# server_hostname, SSL verification, HTTP Host header) instead of merely
# re-inspecting the arguments passed to AsyncClient.stream().
#
# `fetch_and_audit_url` only installs this callback when a `trace_sink` list
# is supplied, so production behaviour is unchanged when tracing is not
# requested.
# ---------------------------------------------------------------------------


def _make_transport_trace_callback(sink: list):
    async def callback(name: str, info: dict) -> None:
        sink.append({"name": name, "info": dict(info)})

    return callback

class HomepageHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title_parts = []
        self.page_title = None
        self.meta_description = None
        self.has_viewport = False
        self.tel_count = 0
        self.mailto_count = 0
        self.image_count = 0
        self.images_with_alt_count = 0

    def handle_starttag(self, tag, attrs):
        attrs_dict = {k.lower(): v for k, v in attrs}
        tag_lower = tag.lower()

        if tag_lower == "title":
            self.in_title = True
        elif tag_lower == "meta":
            name = attrs_dict.get("name", "").lower()
            if name == "description":
                self.meta_description = attrs_dict.get("content")
            elif name == "viewport":
                self.has_viewport = True
        elif tag_lower == "a":
            href = attrs_dict.get("href", "").strip().lower()
            if href.startswith("tel:"):
                self.tel_count += 1
            elif href.startswith("mailto:"):
                self.mailto_count += 1
        elif tag_lower == "img":
            self.image_count += 1
            if "alt" in attrs_dict and attrs_dict["alt"].strip() != "":
                self.images_with_alt_count += 1

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False
            self.page_title = "".join(self.title_parts).strip()

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)


def validate_and_resolve_url(url: str) -> Tuple[str, str, int, List[str]]:
    """
    Validates URL against SSRF rules, resolves DNS A/AAAA records,
    and returns (validated_url, hostname, port, resolved_ips).
    """
    try:
        parsed = urllib.parse.urlparse(url)
    except Exception:
        raise SSRFError("Malformed URL.")

    # 1. Scheme check
    if parsed.scheme not in ("http", "https"):
        raise SSRFError(f"Unsupported URL scheme: {parsed.scheme}")

    # 2. Embedded credentials check
    if parsed.username or parsed.password or "@" in parsed.netloc:
        raise SSRFError("URLs containing embedded credentials are not allowed.")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFError("Missing hostname in URL.")

    # 3. Port check
    port = parsed.port
    if port is None:
        port = 443 if parsed.scheme == "https" else 80

    if parsed.scheme == "http" and port != 80:
        raise SSRFError(f"Non-standard port for HTTP: {port}")
    if parsed.scheme == "https" and port != 443:
        raise SSRFError(f"Non-standard port for HTTPS: {port}")

    # Reject localhost literal
    if hostname.lower() in ("localhost", "127.0.0.1", "::1"):
        raise SSRFError("Localhost targets are not allowed.")

    # 4. DNS Resolution (A and AAAA records)
    resolved_ips = []
    try:
        infos = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
        for info in infos:
            ip_str = info[4][0]
            resolved_ips.append(ip_str)
    except socket.gaierror:
        raise SSRFError(f"DNS resolution failed for hostname: {hostname}")
    except Exception as e:
        raise SSRFError(f"DNS resolution error: {str(e)}")

    if not resolved_ips:
        raise SSRFError(f"No IP addresses resolved for hostname: {hostname}")

    # 5. Validate every resolved IP address
    for ip_str in resolved_ips:
        try:
            clean_ip = ip_str.split("%")[0]
            ip_obj = ipaddress.ip_address(clean_ip)
        except ValueError:
            raise SSRFError(f"Invalid IP address resolved: {ip_str}")

        if not ip_obj.is_global or ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast:
            raise SSRFError(f"Resolved IP {clean_ip} is not in a globally routable range.")

        if ip_obj.is_unspecified:
            raise SSRFError("Unspecified IP address range is blocked.")

    return url, hostname, port, resolved_ips


async def fetch_and_audit_url(url: str, timeout: float = 10.0, trace_sink: Optional[list] = None) -> Dict[str, Any]:
    try:
        validated_url, hostname, port, resolved_ips = validate_and_resolve_url(url)
    except SSRFError as e:
        return {
            "status": "blocked",
            "error_category": "ssrf_blocked",
            "is_reachable": False,
            "message": str(e)
        }
    except Exception as e:
        return {
            "status": "failed",
            "error_category": "invalid_url",
            "is_reachable": False,
            "message": str(e)
        }

    is_https = validated_url.lower().startswith("https")
    parsed_url = urllib.parse.urlparse(validated_url)

    # Try each resolved IP until one succeeds
    for ip in resolved_ips:
        # Construct pinned URL: <scheme>://<ip>:<port>/<path>?<query>
        pinned_netloc = f"{ip}:{port}"
        pinned_url = urllib.parse.urlunparse((
            parsed_url.scheme,
            pinned_netloc,
            parsed_url.path,
            parsed_url.params,
            parsed_url.query,
            parsed_url.fragment
        ))

        headers = {"Host": hostname, "User-Agent": "ProspectLens-Auditor/0.1.0"}
        extensions = {"sni_hostname": hostname} if is_https else {}
        if trace_sink is not None:
            extensions["trace"] = _make_transport_trace_callback(trace_sink)

        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False) as client:
                req_start = time.time()
                # For TLS verification, httpx uses the sni_hostname provided
                async with client.stream("GET", pinned_url, headers=headers, extensions=extensions) as response:
                    req_duration = (time.time() - req_start) * 1000.0

                    http_status = response.status_code
                    content_type = response.headers.get("content-type", "")

                    if 300 <= http_status < 400:
                        return {
                            "status": "completed",
                            "http_status": http_status,
                            "is_reachable": True,
                            "response_time_ms": req_duration,
                            "response_size_bytes": 0,
                            "content_type": content_type,
                            "is_https": is_https,
                            "tls_verification_status": True,
                            "error_category": "redirect_detected"
                        }

                    if "text/html" not in content_type.lower():
                        return {
                            "status": "failed",
                            "error_category": "invalid_content_type",
                            "http_status": http_status,
                            "is_reachable": True,
                            "response_time_ms": req_duration,
                            "content_type": content_type,
                            "is_https": is_https
                        }

                    body_bytes = bytearray()
                    max_size = 1024 * 1024 # 1 MB
                    async for chunk in response.aiter_bytes():
                        body_bytes.extend(chunk)
                        if len(body_bytes) > max_size:
                            return {
                                "status": "failed",
                                "error_category": "body_too_large",
                                "http_status": http_status,
                                "is_reachable": True,
                                "response_time_ms": req_duration,
                                "response_size_bytes": len(body_bytes),
                                "content_type": content_type,
                                "is_https": is_https
                            }

                    html_content = body_bytes.decode("utf-8", errors="ignore")

                    parser = HomepageHTMLParser()
                    try:
                        parser.feed(html_content)
                    except Exception:
                        pass

                    return {
                        "status": "completed",
                        "http_status": http_status,
                        "is_reachable": True,
                        "response_time_ms": req_duration,
                        "response_size_bytes": len(body_bytes),
                        "content_type": content_type,
                        "is_https": is_https,
                        "tls_verification_status": True,
                        "page_title": parser.page_title,
                        "meta_description": parser.meta_description,
                        "has_viewport_tag": parser.has_viewport,
                        "tel_link_count": parser.tel_count,
                        "mailto_link_count": parser.mailto_count,
                        "image_count": parser.image_count,
                        "images_with_alt_count": parser.images_with_alt_count,
                    }

        except httpx.TimeoutException:
            continue # Try next IP
        except httpx.ConnectError:
            continue # Try next IP
        except Exception:
            continue # Try next IP

    # If all IPs fail
    return {
        "status": "failed",
        "error_category": "connection_error",
        "is_reachable": False,
        "is_https": is_https,
    }
