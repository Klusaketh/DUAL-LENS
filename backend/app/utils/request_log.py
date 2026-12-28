"""One log line for every request, and a few numbers since the start of the program.

The line has the pattern of the address (/submissions/{submission_id}), the role of the person and the beginning of the
ID, never the address itself, and no name, no computer address and no content. The request ID connects it with the error
message and the audit log, which says who it was.
"""

import logging
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from fastapi import Request

from app.utils.time import utc_now

logger = logging.getLogger("dual_lens.request")
QUIET = ("/health", "/ready")  # the hosting service asks every few seconds


@dataclass
class Traffic:
    """Only since the last start and only of this process. For a longer history, use the log of the host."""

    started_at: datetime = field(default_factory=utc_now)
    requests: int = 0
    server_errors: int = 0
    slowest_ms: int = 0
    slowest_route: str = ""
    statuses: Counter = field(default_factory=Counter)


traffic = Traffic()


def reset() -> None:
    """For tests: as if the program had just started."""
    vars(traffic).update(vars(Traffic()))


def route_of(request: Request) -> str:
    """The pattern of the address, without IDs and without a query. Empty for an address that does not exist."""
    return getattr(request.scope.get("route"), "path", "").removeprefix("/api/v1")


def resource_of(request: Request) -> str | None:
    """The kind and the first 8 characters of the last ID in the address: enough to find the project in the database, too
    short to open anything. The link of a certificate works without a login, so nothing of it is written down."""
    found = None
    for name, value in request.path_params.items():
        try:
            short = str(uuid.UUID(str(value)))[:8]
        except ValueError:
            continue  # not an ID: a visitor can write any text there
        if name != "certificate_id":
            found = f"{name.removesuffix('_id')}:{short}"
    return found


def record(request: Request, status: int, seconds: float) -> None:
    route, milliseconds = route_of(request) or "unknown address", round(seconds * 1000)
    traffic.requests += 1
    traffic.statuses[status] += 1
    if status >= 500:
        traffic.server_errors += 1
    if milliseconds > traffic.slowest_ms:
        traffic.slowest_ms, traffic.slowest_route = milliseconds, f"{request.method} {route}"
    if route in QUIET and status < 400:
        return
    fields = {
        "request_id": request.state.request_id, "method": request.method, "route": route, "status": status,
        "error": getattr(request.state, "error_code", None), "milliseconds": milliseconds,
        "actor": getattr(request.state, "role", None) or "nobody", "resource": resource_of(request),
    }
    logger.log(
        logging.ERROR if status >= 500 else logging.INFO, "%s %s %s%s %s ms actor=%s%s request_id=%s", request.method, route,
        status, f" {fields['error']}" if fields["error"] else "", milliseconds, fields["actor"],
        f" resource={fields['resource']}" if fields["resource"] else "", fields["request_id"], extra={"fields": fields},
    )
