"""Read only bounded public GitHub text. No shell, clone, checkout or code execution."""
import base64
import http.client
import ipaddress
import json
import re
import socket
import ssl
from time import monotonic
from urllib.parse import urlsplit

import httpx

from app.utils.errors import RequestValidationFailed

REPO = re.compile(r"https://github\.com/([A-Za-z0-9-]{1,39})/([\w.-]{1,100})/?", re.ASCII)
SOURCE = re.compile(r"^[\w./ -]+\.(py|ts|tsx|js|jsx|java|go|rs|cpp|cs|kt|dart|rb|swift)$")


def reachable(url: str) -> bool:
    """One HEAD, with TLS to the original name and a pinned public IPv4 address."""
    try:
        target = urlsplit(url)
        host = target.hostname
        if not host or target.scheme != "https" or target.username is not None or target.port not in (None, 443):
            return False
        addresses = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        ips = [ipaddress.IPv4Address(item[4][0]) for item in addresses]
        if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
            return False
        path = target.path or "/"
        if target.query:
            path += "?" + target.query
        with socket.create_connection((str(ips[0]), 443), timeout=3) as raw:
            with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as secure:
                connection = http.client.HTTPConnection(host, timeout=3)
                connection.sock = secure
                try:
                    connection.request("HEAD", path)
                    return 200 <= connection.getresponse().status < 300
                finally:
                    connection.close()
    except (ValueError, OSError, http.client.HTTPException):
        return False


def read_repository(url: str) -> tuple[str, dict[str, str]]:
    match = REPO.fullmatch(url)
    if not match or match[2].strip(".") == "":
        raise RequestValidationFailed("Use a public GitHub repository URL.")
    root = f"https://api.github.com/repos/{match[1]}/{match[2]}"
    deadline = monotonic() + 20
    with httpx.Client(timeout=4, follow_redirects=False, trust_env=False) as client:
        def fetch(path: str) -> dict:
            with client.stream("GET", root + path, headers={"Accept-Encoding": "identity"}) as response:
                response.raise_for_status()
                body = bytearray()
                for part in response.iter_bytes(16384):
                    body.extend(part)
                    if len(body) > 2_000_000 or monotonic() > deadline:
                        raise ValueError
                return json.loads(body)

        try:
            commit = fetch("/commits/HEAD")["sha"]
            if not re.fullmatch("[0-9a-f]{40}", commit):
                raise ValueError
            files = {}
            for entry in fetch(f"/git/trees/{commit}?recursive=1")["tree"]:
                path = entry["path"]
                if (entry.get("mode") not in ("100644", "100755") or entry.get("size", 0) > 32000
                        or not SOURCE.fullmatch(path) or len(path) > 160
                        or set(path.split("/")) & {"vendor", "node_modules", "dist", "build", ".venv"}
                        or not re.fullmatch("[0-9a-f]{40}", entry["sha"])):
                    continue
                content = base64.b64decode(fetch("/git/blobs/" + entry["sha"])["content"])
                if len(content) <= 32000 and b"\0" not in content:
                    files[path] = content.decode("utf-8", "replace")
                if len(files) == 12:
                    break
            return commit, files
        except (KeyError, ValueError, TypeError, httpx.HTTPError) as error:
            raise RequestValidationFailed("GitHub snapshot unavailable or too large.") from error
