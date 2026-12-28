import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import Db, Paging
from app.models import AuditLog, User
from app.models.enums import UserRole
from app.schemas.common import Page, UtcInput
from app.schemas.evaluations import AuditOut, ChainReportOut
from app.security.permissions import AdminUser, CurrentUser, get_owned_hackathon
from app.services import audit_service
from app.utils.errors import PermissionDeniedError, RequestValidationFailed

router = APIRouter(prefix="/audit-logs", tags=["Audit"])


@router.get("")
def list_audit_logs(
    user: CurrentUser, db: Db, paging: Paging,
    hackathon_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    action: str | None = None,
    request_id: Annotated[str | None, Query(max_length=36)] = None,
    from_time: Annotated[UtcInput | None, Query(alias="from")] = None,
    to_time: Annotated[UtcInput | None, Query(alias="to")] = None,
) -> Page[AuditOut]:
    """Newest first. Admins see everything, organizers only their own hackathons."""
    if user.role == UserRole.ORGANIZER:
        if hackathon_id is None:
            raise RequestValidationFailed("hackathon_id is required.")
        get_owned_hackathon(db, user, hackathon_id)
    elif user.role != UserRole.ADMIN:
        raise PermissionDeniedError("Your role is not allowed to do this.", reason="role")

    query = select(AuditLog).order_by(AuditLog.sequence_no.desc())
    equal_filters = {
        AuditLog.hackathon_id: hackathon_id,
        AuditLog.entity_type: entity_type,
        AuditLog.entity_id: entity_id,
        AuditLog.action: action,
        AuditLog.request_id: request_id,
    }
    for column, value in equal_filters.items():
        if value is not None:
            query = query.where(column == value)
    if from_time is not None:
        query = query.where(AuditLog.created_at >= from_time)
    if to_time is not None:
        query = query.where(AuditLog.created_at <= to_time)
    rows, next_cursor = paging.fetch(db, query)

    actor_ids = {row.actor_id for row in rows if row.actor_id}
    names = {person.id: person.full_name for person in db.scalars(select(User).where(User.id.in_(actor_ids)))}
    copied = ("sequence_no", "actor_id", "actor_type", "action", "entity_type", "entity_id", "hackathon_id",
              "details", "outcome", "request_id", "prev_hash", "record_hash", "created_at")
    items = [
        AuditOut(actor_name=names.get(row.actor_id), **{name: getattr(row, name) for name in copied})
        for row in rows
    ]
    return Page(items=items, next_cursor=next_cursor)


@router.get("/verify")
def verify_audit_chain(
    _admin: AdminUser, db: Db,
    checkpoint_no: Annotated[int | None, Query(ge=1)] = None,
    checkpoint_hash: Annotated[str | None, Query(pattern="^[0-9a-f]{64}$")] = None,
) -> ChainReportOut:
    """Checks every entry. With an earlier checkpoint it also finds out whether the newest entries were removed."""
    if (checkpoint_no is None) != (checkpoint_hash is None):
        raise RequestValidationFailed("A checkpoint has two parts: the number and the hash.")
    return ChainReportOut.model_validate(audit_service.verify_chain(db, checkpoint_no, checkpoint_hash))
