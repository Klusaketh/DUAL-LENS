"""Workspace owners group their events. Judges receive event-specific access."""
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import select

from app.api.deps import Db
from app.models import Hackathon, TeamMember, User
from app.models.enums import UserRole
from app.models.workspace import Invitation, OrganizerRequest, StudentProfile, Workspace, WorkspaceEvent
from app.schemas.common import RequestModel, text_field
from app.security.hosted import HostedIdentity, verified_identity
from app.security.permissions import (
    AdminUser,
    CurrentUser,
    OrganizerUser,
    StudentUser,
    get_owned_hackathon,
    hidden,
    limited_by,
)
from app.security.rate_limit import invite_limiter
from app.services import audit_service, hackathon_service
from app.utils.errors import ConflictError, InvalidStateError, NotFoundError, PermissionDeniedError
from app.utils.time import utc_now

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])
Name = Annotated[str, text_field(2, 120)]


class Profile(RequestModel):
    full_name: Name
    institution: Annotated[str, text_field(2, 160)]
    department: Name
    roll_number: Annotated[str, text_field(1, 60)]
    year: int = Field(ge=1, le=12)


class JudgeProfile(RequestModel):
    full_name: Name


class Organization(RequestModel):
    name: Name


class Invite(RequestModel):
    hackathon_id: uuid.UUID
    email: str = Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _open_invitation() -> tuple:
    return Invitation.accepted_by.is_(None), Invitation.expires > utc_now()


@router.post("/profile")
def register(data: Profile, db: Db, identity: Annotated[HostedIdentity, Depends(verified_identity)]) -> dict:
    user_id, email = identity.user_id, identity.email
    if db.get(User, user_id) or db.scalar(select(User).where(User.email == email)):
        raise ConflictError("Account already registered.")
    user = User(id=user_id, email=email, full_name=data.full_name, role=UserRole.STUDENT)
    db.add(user)
    db.flush()
    db.add(StudentProfile(user_id=user_id, institution=data.institution.lower(), department=data.department,
                          roll_number=data.roll_number.lower(), year=data.year))
    audit_service.record(db, "STUDENT_REGISTERED", "user", user.id, actor=user)
    db.commit()
    return {"id": user.id}


@router.post("/judge-profile")
def register_judge(
    data: JudgeProfile, db: Db, identity: Annotated[HostedIdentity, Depends(verified_identity)]
) -> dict:
    """An invited judge gets an account without student details. The invitation itself is accepted afterwards."""
    user_id, email = identity.user_id, identity.email
    if db.get(User, user_id) or db.scalar(select(User).where(User.email == email)):
        raise ConflictError("Account already registered.")
    if not db.scalar(select(Invitation.id).where(Invitation.email == email, *_open_invitation())):
        raise NotFoundError("There is no open judge invitation for this email address.")
    user = User(id=user_id, email=email, full_name=data.full_name, role=UserRole.EVALUATOR)
    db.add(user)
    db.flush()
    audit_service.record(db, "JUDGE_REGISTERED", "user", user.id, actor=user)
    db.commit()
    return {"id": user.id}


@router.post("/requests")
def request_organization(data: Organization, user: StudentUser, db: Db) -> dict:
    db.add(OrganizerRequest(user_id=user.id, organization=data.name))
    audit_service.record(db, "ORGANIZER_REQUESTED", "user", user.id, actor=user)
    db.commit()
    return {"pending": True}


@router.post("/requests/{user_id}/{decision}")
def decide(user_id: uuid.UUID, decision: str, user: AdminUser, db: Db) -> dict:
    request = db.get(OrganizerRequest, user_id, with_for_update=True)
    if not request or decision not in ("approve", "decline"):
        raise NotFoundError("Request unavailable.")
    applicant = db.get_one(User, user_id, with_for_update=True)
    if decision == "approve":
        if applicant.role != UserRole.STUDENT or not applicant.is_active:
            raise InvalidStateError("Applicant is no longer eligible.")
        applicant.role = UserRole.ORGANIZER
        db.add(Workspace(name=request.organization, owner_id=user_id))
    db.delete(request)
    audit_service.record(db, "ORGANIZER_DECISION", "user", user_id, actor=user, details={"decision": decision})
    db.commit()
    return {"decision": decision}


@router.get("")
def overview(user: CurrentUser, db: Db) -> dict:
    if user.role == UserRole.ADMIN:
        rows = db.execute(select(OrganizerRequest, User).join(User)).all()
        return {"requests": [{"id": u.id, "name": r.organization, "email": u.email} for r, u in rows]}
    if user.role == UserRole.ORGANIZER:
        spaces = db.scalars(select(Workspace).where(Workspace.owner_id == user.id)).all()
        events = db.execute(select(Hackathon, WorkspaceEvent).outerjoin(WorkspaceEvent)
                            .where(Hackathon.created_by == user.id)).all()
        return {"spaces": [{"id": s.id, "name": s.name} for s in spaces],
                "events": [{"id": h.id, "name": h.title, "space": link.workspace_id if link else None}
                           for h, link in events]}
    pending = db.execute(select(Invitation, Workspace, Hackathon)
                         .join(Workspace, Workspace.id == Invitation.workspace_id)
                         .join(Hackathon, Hackathon.id == Invitation.hackathon_id)
                         .where(Invitation.email == user.email, *_open_invitation())).all()
    return {"pending": bool(db.get(OrganizerRequest, user.id)),
            "invitations": [{"id": i.id, "name": w.name, "event": h.title} for i, w, h in pending]}


@router.post("")
def create(data: Organization, user: OrganizerUser, db: Db) -> dict:
    space = Workspace(name=data.name, owner_id=user.id)
    db.add(space)
    db.flush()
    audit_service.record(db, "WORKSPACE_CREATED", "workspace", space.id, actor=user)
    db.commit()
    return {"id": space.id}


@router.post("/{space_id}/invite", dependencies=[limited_by(invite_limiter)])
def invite(space_id: uuid.UUID, data: Invite, user: OrganizerUser, db: Db) -> dict:
    space = db.get(Workspace, space_id)
    if not space or space.owner_id != user.id:
        raise hidden("Workspace unavailable.", space)
    event = get_owned_hackathon(db, user, data.hackathon_id)
    if event.results_released_at:
        raise InvalidStateError("Released events cannot invite judges.")
    link = db.get(WorkspaceEvent, event.id)
    if link and link.workspace_id != space.id:
        raise InvalidStateError("Event belongs to another workspace.")
    if db.scalar(select(Invitation.id).where(
            Invitation.hackathon_id == event.id, Invitation.email == data.email.lower(), *_open_invitation())):
        raise ConflictError("This person already has an open invitation for this hackathon.")
    if not link:
        db.add(WorkspaceEvent(workspace_id=space.id, hackathon_id=event.id))
    invitation = Invitation(workspace_id=space.id, hackathon_id=event.id, email=data.email.lower(),
                            expires=utc_now() + timedelta(days=7))
    db.add(invitation)
    db.flush()
    audit_service.record(db, "JUDGE_INVITED", "invitation", invitation.id, actor=user, hackathon_id=event.id)
    db.commit()
    return {"id": invitation.id}


@router.get("/events/{event_id}/invitations")
def list_invitations(event_id: uuid.UUID, user: OrganizerUser, db: Db) -> list[dict]:
    event = get_owned_hackathon(db, user, event_id)
    rows = db.scalars(select(Invitation).where(Invitation.hackathon_id == event.id)
                      .order_by(Invitation.created_at.desc())).all()
    now = utc_now()
    return [{"id": row.id, "email": row.email, "expires": row.expires,
             "state": "accepted" if row.accepted_by else "pending" if row.expires > now else "expired"} for row in rows]


@router.delete("/invitations/{invite_id}", status_code=204)
def withdraw_invitation(invite_id: uuid.UUID, user: OrganizerUser, db: Db) -> None:
    invitation = db.get(Invitation, invite_id, with_for_update=True)
    event = db.get(Hackathon, invitation.hackathon_id) if invitation else None
    if not invitation or not event or event.created_by != user.id:
        raise hidden("Invitation unavailable.", invitation)
    if invitation.accepted_by:
        raise NotFoundError("Invitation unavailable.")
    db.delete(invitation)
    audit_service.record(db, "JUDGE_INVITATION_WITHDRAWN", "invitation", invite_id, actor=user, hackathon_id=event.id)
    db.commit()


def _become_judge(db: Db, user: User, inviter: User, event: Hackathon) -> None:
    """OD-42: accepting an organizer's invitation gives the judge role, and never any other role."""
    if user.role == UserRole.EVALUATOR:
        return
    if user.role != UserRole.STUDENT:
        raise PermissionDeniedError("Organizers and admins cannot become judges with the same account.", reason="role")
    if db.scalar(select(TeamMember.team_id).where(TeamMember.user_id == user.id).limit(1)):
        raise InvalidStateError("This account belongs to a student team. Use another account for judging.")
    user.role = UserRole.EVALUATOR
    db.flush()
    audit_service.record(db, "USER_ROLE_CHANGED", "user", user.id, actor=user, hackathon_id=event.id,
                         details={"from": "student", "to": "evaluator", "invited_by": str(inviter.id)})


@router.post("/invitations/{invite_id}/accept")
def accept(invite_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    invitation = db.get(Invitation, invite_id, with_for_update=True)
    if not invitation or invitation.email != user.email:
        raise hidden("Invitation unavailable.", invitation)
    if invitation.accepted_by or invitation.expires <= utc_now():
        raise NotFoundError("Invitation unavailable.")
    space = db.get_one(Workspace, invitation.workspace_id)
    owner = db.get_one(User, space.owner_id)
    if not owner.is_active or owner.role != UserRole.ORGANIZER:
        raise InvalidStateError("Organizer no longer active.")
    event = get_owned_hackathon(db, owner, invitation.hackathon_id)
    _become_judge(db, user, owner, event)
    invitation.accepted_by = user.id
    audit_service.record(db, "JUDGE_ACCEPTED", "invitation", invitation.id, actor=user, hackathon_id=event.id)
    hackathon_service.assign_evaluator(db, owner, event, user.id)
    return {"hackathon_id": event.id}


@router.post("/{space_id}/events/{event_id}")
def link_event(space_id: uuid.UUID, event_id: uuid.UUID, user: OrganizerUser, db: Db) -> dict:
    space = db.get(Workspace, space_id)
    if not space or space.owner_id != user.id:
        raise hidden("Workspace unavailable.", space)
    event = get_owned_hackathon(db, user, event_id)
    if event.results_released_at:
        raise InvalidStateError("Released events cannot change organization.")
    db.add(WorkspaceEvent(workspace_id=space_id, hackathon_id=event_id))
    audit_service.record(db, "EVENT_LINKED", "workspace", space_id, actor=user, hackathon_id=event_id)
    db.commit()
    return {"event": event_id}
