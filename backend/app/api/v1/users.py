import uuid

from fastapi import APIRouter
from sqlalchemy import or_, select

from app.api.deps import Db, Paging
from app.models import User
from app.models.enums import UserRole
from app.schemas.common import Page
from app.schemas.users import RoleUpdate, UserOut, UserUpdate
from app.security.permissions import AdminUser, CurrentUser
from app.services import audit_service
from app.utils.errors import InvalidStateError, NotFoundError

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


@router.patch("/{user_id}/role", response_model=UserOut)
def change_role(user_id: uuid.UUID, data: RoleUpdate, admin: AdminUser, db: Db) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if user.id == admin.id:
        raise InvalidStateError("You cannot change your own role.")
    old_role = user.role
    user.role = data.role
    db.flush()
    audit_service.record(
        db, "USER_ROLE_CHANGED", "user", user.id, actor=admin,
        details={"from": old_role.value, "to": data.role.value},
    )
    db.commit()
    return user
