"""Health check, login and logout."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.api.deps import Db
from app.database.session import get_read_db
from app.models import PrototypeCredential, User
from app.schemas.users import LoginRequest, LoginResponse, LogoutRequest, UserOut
from app.security import sessions
from app.security.auth import create_access_token
from app.security.passwords import DUMMY_HASH, verify_password
from app.security.permissions import CurrentUser
from app.security.rate_limit import address_limiter, login_limiter, public_limiter
from app.security.refusals import client_address
from app.services import audit_service, privacy_service, system_checks
from app.utils.errors import AuthenticationError

router = APIRouter(tags=["System"])
ReadDb = Annotated[Session, Depends(get_read_db)]


@router.get("/health")
def health(db: ReadDb, response: Response) -> dict:
    """Shows whether providers are configured, never their keys. 503 tells the host to restart us."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        logging.getLogger(__name__).exception("Health check: database error")
        database = "error"
        response.status_code = 503
    return {
        "status": "ok" if database == "ok" else "degraded",
        "database": database,
        "ai_mode": settings.ai_mode,
        "providers_configured": {
            "openai": settings.provider_is_configured("openai"),
            "anthropic": settings.provider_is_configured("anthropic"),
        },
        "second_factor": settings.second_factor_offered,
        "zip_uploads": settings.zip_uploads_enabled,
    }


@router.get("/ready")
def ready(request: Request, response: Response) -> dict:
    """503 while the server cannot do its work: database or storage missing, or the database not up to date.

    /health answers "is the program alive", this one answers "can people use it now".
    """
    public_limiter.check(client_address(request))
    checks = system_checks.run()
    is_ready = all(state in ("ok", "almost_full") for state in checks.values())
    response.status_code = 200 if is_ready else 503
    return {"status": "ready" if is_ready else "not_ready", "checks": checks}


@router.get("/privacy")
def privacy() -> dict:
    """What the public privacy page shows: version, institution, contact and retention time."""
    return privacy_service.notice()


@router.post("/auth/login")
def login(data: LoginRequest, request: Request, db: ReadDb) -> LoginResponse:
    """For the demo on one computer. A public server uses Supabase Auth instead."""
    if get_settings().auth_mode != "demo":
        raise AuthenticationError("Demo login is disabled.")
    email = data.email.lower()
    address_limiter.check(client_address(request))
    login_limiter.check(email)
    user = db.scalar(select(User).where(User.email == email))
    credential = db.get(PrototypeCredential, user.id) if user else None
    password_ok = verify_password(data.password, credential.password_hash if credential else DUMMY_HASH)
    if user is None or credential is None or not password_ok or not user.is_active:
        # The answer is always the same. The log has the reason, but not the address that was typed:
        # people sometimes type their password into the wrong field.
        reason = "unknown_account" if credential is None else "wrong_password" if not password_ok else "blocked_account"
        audit_service.record_now("LOGIN_FAILED", "user", user.id if user else audit_service.NOBODY,
                                 outcome="refused", details={"reason": reason})
        raise AuthenticationError("The email or password is wrong.")
    token = create_access_token(user.id, sessions.start(user))
    return LoginResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/auth/logout", status_code=204)
def logout(data: LogoutRequest, request: Request, user: CurrentUser, db: Db) -> None:
    """End this login, or every login of this person, for example after a new password.

    The token is refused from the next request on, also when somebody has copied it.
    """
    ended = sessions.end(db, user.id, None if data.everywhere else request.state.session_id)
    audit_service.record(db, "LOGOUT", "user", user.id, actor=user,
                         details={"everywhere": data.everywhere, "ended_logins": ended})
    db.commit()
