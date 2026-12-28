"""Login tokens and loading the current user.

The demo login signs its own tokens. A hosted server asks Supabase Auth (security/hosted.py).
Both ways end in the same check: the account is active and the login is still open.
"""

import logging
import secrets
import uuid
from datetime import timedelta
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models import User
from app.security import sessions
from app.security.rate_limit import request_limiter
from app.utils.errors import AuthenticationError, PermissionDeniedError
from app.utils.time import utc_now

ALGORITHM = "HS256"
AUDIENCE = "dual-lens-api"
ISSUER = "dual-lens-prototype"
MIN_SECRET_LENGTH = 32

bearer_scheme = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


@lru_cache
def _signing_secret() -> str:
    secret = get_settings().jwt_secret.get_secret_value()
    if not secret:
        logging.getLogger(__name__).warning("JWT_SECRET is empty: using a random one until restart")
        return secrets.token_urlsafe(48)
    if len(secret) < MIN_SECRET_LENGTH:
        raise RuntimeError(f"JWT_SECRET must have at least {MIN_SECRET_LENGTH} characters")
    return secret


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    """The token holds only two IDs. The role is always read from the database."""
    now = utc_now()
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "aud": AUDIENCE,
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=get_settings().access_token_minutes),
    }
    return jwt.encode(claims, _signing_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> tuple[uuid.UUID, uuid.UUID]:
    """(user ID, session ID) of a demo token with a valid signature that has not expired."""
    message = "Your login is missing or has expired. Please log in again."
    try:
        claims = jwt.decode(
            token,
            _signing_secret(),
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["sub", "sid", "exp", "aud", "iss"]},
        )
        return uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except jwt.ExpiredSignatureError as error:
        raise AuthenticationError(message) from error  # normal after some hours, so no audit entry
    except (jwt.PyJWTError, ValueError) as error:
        raise AuthenticationError(message, reason="invalid_token") from error


def _check_second_factor(user: User, connected: bool, used: bool) -> None:
    """Needed for the roles in the setting, and for everybody who has connected an app."""
    settings = get_settings()
    needed = connected or user.role.value in settings.second_factor_roles.split(",")
    if settings.second_factor_offered and needed and not used:
        raise PermissionDeniedError(
            "Your account needs the second login step.", code="SECOND_FACTOR_REQUIRED", reason="second_factor")


def _remember(request: Request, user: User) -> None:
    request.state.user_id = user.id  # for the audit log
    request.state.role = user.role.value  # for the server log, which never names a person


def _hosted_user(
    db: Session, credentials: HTTPAuthorizationCredentials, request: Request
) -> tuple[User, uuid.UUID]:
    from app.security.hosted import verified_identity

    identity = verified_identity(credentials, request)
    user = db.get(User, identity.user_id)
    if user is None:
        raise PermissionDeniedError("Complete your student profile.", code="PROFILE_REQUIRED")
    if user.email != identity.email:
        raise AuthenticationError("Account email has changed.", reason="email_changed")
    _remember(request, user)  # also when the next line refuses the request
    _check_second_factor(user, identity.has_second_factor, identity.used_second_factor)
    return user, identity.session_id


def get_current_user(request: Request, credentials: Credentials, db: Annotated[Session, Depends(get_db)]) -> User:
    if credentials is None:
        raise AuthenticationError("Please log in.")
    hosted = get_settings().auth_mode == "supabase"
    if hosted:
        user, session_id = _hosted_user(db, credentials, request)
    else:
        user_id, session_id = decode_token(credentials.credentials)
        user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("This account is not active.", reason="unknown_account")
    _remember(request, user)  # also when the login is refused below
    request_limiter.check(str(user.id))
    if not user.is_active:
        raise AuthenticationError("This account is not active.", reason="blocked_account")
    is_open = sessions.is_open(db, session_id, user.id)
    if is_open is None and hosted:
        db.commit()  # nothing was changed yet; this only frees the database for the next line
        sessions.start(user, session_id)  # the first request after a login at Supabase
    elif not is_open:
        raise AuthenticationError("Your login has ended. Please log in again.", reason="ended_session")
    request.state.session_id = session_id
    return user
