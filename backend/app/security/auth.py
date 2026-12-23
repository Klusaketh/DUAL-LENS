"""Login tokens (JWT) and loading the current user.

PROTOTYPE: the backend signs its own tokens. With Supabase, only `decode_token`
changes: it will check Supabase's signing keys instead of our secret.
"""

import logging
import secrets
import uuid
from datetime import timedelta
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models import User
from app.utils.errors import AuthenticationError
from app.utils.time import utc_now

ALGORITHM = "HS256"
AUDIENCE = "dual-lens-api"
ISSUER = "dual-lens-prototype"
MIN_SECRET_LENGTH = 32

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def _signing_secret() -> str:
    secret = get_settings().jwt_secret.get_secret_value()
    if not secret:
        logging.getLogger(__name__).warning("JWT_SECRET is empty: using a random one until restart")
        return secrets.token_urlsafe(48)
    if len(secret) < MIN_SECRET_LENGTH:
        raise RuntimeError(f"JWT_SECRET must have at least {MIN_SECRET_LENGTH} characters")
    return secret


def create_access_token(user_id: uuid.UUID) -> str:
    """The token holds only the user ID. The role is always read from the database."""
    now = utc_now()
    claims = {
        "sub": str(user_id),
        "aud": AUDIENCE,
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=get_settings().access_token_minutes),
    }
    return jwt.encode(claims, _signing_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> uuid.UUID:
    try:
        claims = jwt.decode(
            token,
            _signing_secret(),
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["sub", "exp", "aud", "iss"]},
        )
        return uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError) as error:
        raise AuthenticationError("Your login is missing or has expired. Please log in again.") from error


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Please log in.")
    if get_settings().auth_mode == "supabase":
        from app.security.hosted import verified_identity

        user_id, email = verified_identity(credentials)
        user = db.get(User, user_id)
        if user is None:
            from app.utils.errors import PermissionDeniedError
            raise PermissionDeniedError("Complete your student profile.", code="PROFILE_REQUIRED")
        if user.email != email:
            raise AuthenticationError("Account email has changed.")
    else:
        user = db.get(User, decode_token(credentials.credentials))
    if user is None or not user.is_active:
        raise AuthenticationError("This account is not active.")
    return user
