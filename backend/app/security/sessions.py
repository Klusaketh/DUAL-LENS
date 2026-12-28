"""Logins on the server. Logging out, blocking an account and deleting it end them immediately.

A signed token alone is not enough: it must belong to an open session. Without this check a copied
token would work until it expires, even after the person has logged out.
"""

import uuid

from sqlalchemy import CursorResult, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import write_session
from app.models import User, UserSession
from app.services import audit_service
from app.utils.time import utc_now


def start(user: User, session_id: uuid.UUID | None = None) -> uuid.UUID:
    """Remember a new login together with its audit entry. `session_id` comes from the hosted login service."""
    session_id = session_id or uuid.uuid4()
    with write_session() as db:
        if db.get(UserSession, session_id):
            return session_id
        db.add(UserSession(id=session_id, user_id=user.id))
        try:
            db.flush()
        except IntegrityError:  # a page sends several first requests at once: another one was faster
            db.rollback()
            return session_id
        audit_service.record(db, "LOGIN_SUCCEEDED", "user", user.id, actor=user)
        db.commit()
    return session_id


def is_open(db: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> bool | None:
    """None when the server does not know this login yet."""
    session = db.get(UserSession, session_id)
    if session is None:
        return None
    return session.user_id == user_id and session.ended_at is None


def end(db: Session, user_id: uuid.UUID, session_id: uuid.UUID | None = None) -> int:
    """End one login, or all logins of this person. The caller commits. Returns how many were open."""
    query = update(UserSession).where(UserSession.user_id == user_id, UserSession.ended_at.is_(None))
    if session_id is not None:
        query = query.where(UserSession.id == session_id)
    result = db.execute(query.values(ended_at=utc_now()).execution_options(synchronize_session=False))
    assert isinstance(result, CursorResult)
    return result.rowcount
