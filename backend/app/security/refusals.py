"""Writes refused access into the audit log.

Recorded: a role that is not allowed, an object of somebody else, a login that is no longer valid,
and a reached limit. Not recorded: an expired login, a missing login and a wrong ID, because they
happen all day without any bad intention.
"""

import logging
import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import read_session
from app.models import User
from app.security.rate_limit import refusal_limiter
from app.services import audit_service
from app.utils.errors import AppError, AuthenticationError, RateLimitedError
from app.utils.request_log import route_of

logger = logging.getLogger(__name__)


def client_address(request: Request) -> str:
    """The computer of the visitor. Behind the proxy of a hosting service the connection itself comes from the proxy.

    Every proxy adds the address it sees to the end of X-Forwarded-For. The visitor can write anything into the
    beginning of this header, so the addresses are counted from the end and only for the known number of proxies.
    """
    proxies = get_settings().trusted_proxies
    listed = [part.strip() for part in ",".join(request.headers.getlist("x-forwarded-for")).split(",") if part.strip()]
    if proxies and len(listed) >= proxies:
        return listed[-proxies]
    return request.client.host if request.client else "unknown"


def _action(error: AppError) -> str:
    if isinstance(error, RateLimitedError):
        return "LIMIT_REACHED"
    return "SESSION_REFUSED" if isinstance(error, AuthenticationError) else "ACCESS_REFUSED"


def _target(request: Request) -> tuple[str, uuid.UUID]:
    """The last ID in the address says which object somebody wanted: /submissions/{submission_id}/files/{file_id}."""
    for name, value in reversed(request.path_params.items()):
        try:
            return name.removesuffix("_id"), uuid.UUID(str(value))
        except ValueError:
            continue
    return "endpoint", audit_service.NOBODY


def record(request: Request, error: AppError) -> None:
    """Never raises: access stays refused, also when the audit log cannot be written."""
    if error.reason is None:
        return
    try:
        user_id: uuid.UUID | None = getattr(request.state, "user_id", None)
        details: dict[str, Any] = {"reason": error.reason, "method": request.method, "route": route_of(request)}
        try:
            refusal_limiter.check(str(user_id or client_address(request)))
        except RateLimitedError as limit:
            if limit.reason is None:
                return  # one entry already says that more refusals followed
            details["more_not_recorded"] = True
        entity_type, entity_id = _target(request)
        with read_session() as db:
            actor = _actor(db, user_id)
        audit_service.record_now(
            _action(error), entity_type, entity_id, actor=actor, outcome="refused", details=details)
    except Exception:
        logger.exception("A refused request could not be written to the audit log")


def _actor(db: Session, user_id: uuid.UUID | None) -> User | None:
    return db.get(User, user_id) if user_id else None
