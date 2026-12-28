import uuid

from fastapi import APIRouter
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import Db, Paging
from app.config import get_settings
from app.models import User
from app.models.enums import UserRole
from app.schemas.common import Page
from app.schemas.users import AccountDeletion, RoleUpdate, StatusUpdate, UserOut, UserUpdate
from app.security import sessions
from app.security.hosted import remove_second_factors
from app.security.permissions import AdminUser, CurrentUser, limited_by
from app.security.rate_limit import export_limiter
from app.services import audit_service, privacy_service
from app.utils.errors import InvalidStateError, NotFoundError, RequestValidationFailed

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserOut)
def get_me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(data: UserUpdate, user: CurrentUser, db: Db) -> User:
    user.full_name = data.full_name
    db.flush()
    audit_service.record(db, "USER_UPDATED", "user", user.id, actor=user)
    db.commit()
    return user


@router.get("/me/export", dependencies=[limited_by(export_limiter)])
def export_me(user: CurrentUser, db: Db) -> dict:
    """A copy of the own account, teams, projects, agreements, certificates and invitations."""
    audit_service.record_now("OWN_DATA_EXPORTED", "user", user.id, actor=user)
    return privacy_service.export_data(db, user)


@router.post("/me/delete", status_code=204)
def delete_me(data: AccountDeletion, user: CurrentUser, db: Db) -> None:
    """Typing the own e-mail address prevents an accident."""
    if data.email.strip().lower() != user.email:
        raise RequestValidationFailed("The email address does not match your account.")
    privacy_service.delete_account(db, user)


@router.get("", response_model=Page[UserOut])
def list_users(_admin: AdminUser, db: Db, paging: Paging, role: UserRole | None = None, q: str = "") -> dict:
    query = select(User).order_by(User.email)
    if role:
        query = query.where(User.role == role)
    if q:
        query = query.where(or_(User.email.icontains(q, autoescape=True),
                                User.full_name.icontains(q, autoescape=True)))
    users, next_cursor = paging.fetch(db, query)
    return {"items": users, "next_cursor": next_cursor}


def _other_user(db: Session, admin: User, user_id: uuid.UUID) -> User:
    """Never the own account: at least one admin always stays able to work."""
    user = db.get(User, user_id, with_for_update=True)
    if user is None or privacy_service.is_deleted(user):
        raise NotFoundError("User not found.")
    if user.id == admin.id:
        raise InvalidStateError("You cannot change your own role or block yourself.")
    return user


@router.patch("/{user_id}/role", response_model=UserOut)
def change_role(user_id: uuid.UUID, data: RoleUpdate, admin: AdminUser, db: Db) -> User:
    """Refused while the person takes part in a running hackathon: a team would lose a member,
    a judge the open decisions, and an organizer the event."""
    user = _other_user(db, admin, user_id)
    if not user.is_active:
        raise InvalidStateError("This account is blocked. Unblock it first.")
    if user.role != data.role and (running := privacy_service.running_events(db, user)):
        raise InvalidStateError(
            "This person takes part in a hackathon whose results are not released yet. Change the role afterwards.",
            {"running_hackathons": running},
        )
    old_role = user.role
    user.role = data.role
    db.flush()
    audit_service.record(
        db, "USER_ROLE_CHANGED", "user", user.id, actor=admin,
        details={"from": old_role.value, "to": data.role.value},
    )
    db.commit()
    return user


@router.patch("/{user_id}/status", response_model=UserOut)
def change_status(user_id: uuid.UUID, data: StatusUpdate, admin: AdminUser, db: Db) -> User:
    """Block or unblock an account. Blocking ends every login of the person immediately."""
    user = _other_user(db, admin, user_id)
    if user.is_active == data.is_active:
        return user
    user.is_active = data.is_active
    ended = 0 if data.is_active else sessions.end(db, user.id)
    db.flush()
    audit_service.record(db, "ACCOUNT_UNBLOCKED" if data.is_active else "ACCOUNT_BLOCKED", "user", user.id,
                         actor=admin, details={"ended_logins": ended})
    db.commit()
    return user


@router.delete("/{user_id}/second-factor", status_code=204)
def reset_second_factor(user_id: uuid.UUID, admin: AdminUser, db: Db) -> None:
    """For somebody who lost the phone. All logins of the person end, so only the next login counts."""
    if not get_settings().second_factor_offered:
        raise InvalidStateError("The second login step is not switched on.")
    user = _other_user(db, admin, user_id)
    removed = remove_second_factors(user.id)
    ended = sessions.end(db, user.id)
    audit_service.record(db, "SECOND_FACTOR_RESET", "user", user.id, actor=admin,
                         details={"removed_apps": removed, "ended_logins": ended})
    db.commit()
