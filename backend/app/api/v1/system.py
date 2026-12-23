"""Health check and login."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_read_db
from app.models import PrototypeCredential, User
from app.schemas.users import LoginRequest, LoginResponse, UserOut
from app.security.auth import create_access_token
from app.security.passwords import DUMMY_HASH, verify_password
from app.security.rate_limit import login_limiter
from app.utils.errors import AuthenticationError

router = APIRouter(tags=["System"])
ReadDb = Annotated[Session, Depends(get_read_db)]


@router.get("/health")
def health(db: ReadDb) -> dict:
    """Shows whether providers are configured, never their keys."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        logging.getLogger(__name__).exception("Health check: database error")
        database = "error"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "database": database,
        "ai_mode": settings.ai_mode,
        "providers_configured": {
            "openai": settings.provider_is_configured("openai"),
            "anthropic": settings.provider_is_configured("anthropic"),
        },
    }


@router.post("/auth/login")
def login(data: LoginRequest, db: ReadDb) -> LoginResponse:
    """PROTOTYPE ONLY: Supabase Auth replaces this endpoint."""
    if get_settings().auth_mode != "demo":
        raise AuthenticationError("Demo login is disabled.")
    email = data.email.lower()
    login_limiter.check(email)
    user = db.scalar(select(User).where(User.email == email))
    credential = db.get(PrototypeCredential, user.id) if user else None
    password_ok = verify_password(data.password, credential.password_hash if credential else DUMMY_HASH)
    if user is None or credential is None or not password_ok or not user.is_active:
        raise AuthenticationError("The email or password is wrong.")
    return LoginResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))
