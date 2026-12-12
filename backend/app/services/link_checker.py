"""One reachability check of a demo link, with protection against server-side request forgery.

The link is written by students, so before every request (and every redirect) the host is
resolved and each address must be a public internet address: no localhost, no private
network, no cloud metadata address. https only, short timeout, the body is never read.

"Reachable" only means that a web server answered. It never means that the demo works.
Known limit: DNS could change between our check and the request (DNS rebinding).
"""

import ipaddress
import socket
from typing import Any

import httpx

from app.utils.time import utc_now

TIMEOUT_SECONDS = 5.0
MAX_REDIRECTS = 3


class BlockedLink(Exception):
    pass


def _check_host(url: httpx.URL) -> None:
    if url.scheme != "https" or not url.host:
        raise BlockedLink("Only https links are checked.")
    if url.port not in (None, 443):
        raise BlockedLink("Only the standard https port is checked.")
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(url.host, 443, proto=socket.IPPROTO_TCP)}
    except (socket.gaierror, UnicodeError) as error:
        raise httpx.ConnectError("The host name could not be resolved.") from error
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
        if not ip.is_global or ip.is_multicast:
            raise BlockedLink("The link points to a private or local network address.")


def check_link(url: str | None, transport: httpx.BaseTransport | None = None) -> dict[str, Any] | None:
    """None when there is no link. Never raises."""
    if not url:
        return None
    result: dict[str, Any] = {"url": url, "checked_at": utc_now().isoformat(), "http_status": None}
    try:
        current = httpx.URL(url)
        with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=False, transport=transport) as client:
            for _ in range(MAX_REDIRECTS + 1):
                _check_host(current)
                with client.stream("GET", current, headers={"User-Agent": "DualLens-LinkCheck"}) as response:
                    status = response.status_code
                    location = response.headers.get("location")
                if status in (301, 302, 303, 307, 308) and location:
                    current = current.join(location)
                    continue
                result["http_status"] = status
                result["status"] = "reachable" if status < 400 else "error_status"
                result["detail"] = f"A web server answered with HTTP {status}."
                return result
            result.update(status="unreachable", detail="Too many redirects.")
    except BlockedLink as error:
        result.update(status="blocked", detail=str(error))
    except httpx.TimeoutException:
        result.update(status="unreachable", detail="No answer within 5 seconds.")
    except (httpx.HTTPError, ValueError) as error:
        result.update(status="unreachable", detail=str(error) or "The link could not be opened.")
    return result
