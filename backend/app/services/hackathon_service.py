"""Hackathons, evaluator assignment and teams."""

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Hackathon, HackathonEvaluator, Submission, Team, TeamMember, User
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.models.workspace import Invitation
from app.schemas.hackathons import HackathonCreate, HackathonUpdate
from app.security.permissions import has_conflict_of_interest, hidden
from app.security.rate_limit import member_limiter
from app.services import audit_service
from app.utils.errors import (
    ConflictError,
    DeadlinePassedError,
    InvalidStateError,
    NotFoundError,
    RequestValidationFailed,
)
from app.utils.time import utc_now

STATUS_STEPS = {
    (HackathonStatus.DRAFT, HackathonStatus.OPEN),
    (HackathonStatus.OPEN, HackathonStatus.CLOSED),
}
EDITABLE = (HackathonStatus.DRAFT, HackathonStatus.OPEN, HackathonStatus.CLOSED)
FINISHED = (SubmissionStatus.AUTO_FINALIZED, SubmissionStatus.MANUALLY_FINALIZED, SubmissionStatus.FAILED)


def submissions_open(hackathon: Hackathon) -> bool:
    return hackathon.status == HackathonStatus.OPEN and utc_now() < hackathon.submission_deadline


def ensure_submissions_open(hackathon: Hackathon) -> None:
    if not submissions_open(hackathon):
        raise DeadlinePassedError("Submissions are closed for this hackathon.")


def team_deadline(hackathon: Hackathon) -> datetime:
    """Teams are formed until the registration deadline, or the submission deadline when there is none."""
    return hackathon.registration_deadline or hackathon.submission_deadline


def registration_open(hackathon: Hackathon) -> bool:
    return hackathon.status == HackathonStatus.OPEN and utc_now() < team_deadline(hackathon)


def ensure_registration_open(hackathon: Hackathon) -> None:
    if not registration_open(hackathon):
        raise DeadlinePassedError("Team registration is closed for this hackathon.")


def _check_deadlines(submission_deadline: datetime, registration_deadline: datetime | None) -> None:
    if registration_deadline is not None and registration_deadline > submission_deadline:
        raise RequestValidationFailed(
            "The registration deadline must not be after the submission deadline.",
            {"fields": {"registration_deadline": "Must be on or before the submission deadline."}},
        )


def create_hackathon(db: Session, organizer: User, data: HackathonCreate) -> Hackathon:
    _check_deadlines(data.submission_deadline, data.registration_deadline)
    hackathon = Hackathon(id=uuid.uuid4(), created_by=organizer.id, **data.model_dump())
    db.add(hackathon)
    db.flush()
    audit_service.record(
        db, "HACKATHON_CREATED", "hackathon", hackathon.id,
        actor=organizer, hackathon_id=hackathon.id, details={"title": hackathon.title},
    )
    db.commit()
    return hackathon


def update_hackathon(db: Session, organizer: User, hackathon: Hackathon, data: HackathonUpdate) -> Hackathon:
    if hackathon.status not in EDITABLE:
        raise InvalidStateError(
            "The hackathon cannot be changed after evaluation has started.",
            {"current_status": hackathon.status.value},
        )
    changes = {name: value for name, value in data.model_dump(exclude_unset=True).items() if value is not None}
    if "registration_deadline" in data.model_fields_set:
        changes["registration_deadline"] = data.registration_deadline
    new_status = changes.get("status")
    if new_status == hackathon.status:
        changes.pop("status")
    elif new_status and (hackathon.status, new_status) not in STATUS_STEPS:
        raise InvalidStateError(
            "The status can only go from draft to open to closed.",
            {"current_status": hackathon.status.value},
        )
    _check_deadlines(
        changes.get("submission_deadline", hackathon.submission_deadline),
        changes.get("registration_deadline", hackathon.registration_deadline),
    )
    for name, value in changes.items():
        setattr(hackathon, name, value)
    db.flush()
    audit_service.record(
        db, "HACKATHON_UPDATED", "hackathon", hackathon.id, actor=organizer, hackathon_id=hackathon.id,
        details={"changed_fields": sorted(changes), "status": hackathon.status.value},
    )
    db.commit()
    return hackathon


def known_judges(db: Session, organizer: User) -> list[User]:
    """Judges who already work with this organizer. Everybody else on the platform stays unknown;
    a new judge joins by invitation."""
    own_events = select(Hackathon.id).where(Hackathon.created_by == organizer.id)
    assigned = select(HackathonEvaluator.user_id).where(HackathonEvaluator.hackathon_id.in_(own_events))
    invited = select(Invitation.accepted_by).where(
        Invitation.hackathon_id.in_(own_events), Invitation.accepted_by.is_not(None))
    return list(db.scalars(
        select(User).where(User.role == UserRole.EVALUATOR, User.is_active,
                           or_(User.id.in_(assigned), User.id.in_(invited))).order_by(User.full_name)))


def assign_evaluator(db: Session, organizer: User, hackathon: Hackathon, user_id: uuid.UUID) -> User:
    evaluator = db.get(User, user_id)
    if evaluator is None or not evaluator.is_active:
        raise NotFoundError("User not found.")
    if evaluator.role != UserRole.EVALUATOR:
        raise RequestValidationFailed("This user does not have the evaluator role.")
    if db.get(HackathonEvaluator, (hackathon.id, user_id)):
        raise ConflictError("This evaluator is already assigned.")
    if has_conflict_of_interest(db, evaluator, hackathon.id):
        raise RequestValidationFailed("This evaluator is a member of a team in this hackathon.")
    db.add(HackathonEvaluator(hackathon_id=hackathon.id, user_id=user_id, assigned_by=organizer.id))
    db.flush()
    audit_service.record(
        db, "EVALUATOR_ASSIGNED", "user", user_id, actor=organizer, hackathon_id=hackathon.id
    )
    db.commit()
    return evaluator


def release_results(db: Session, organizer: User, hackathon: Hackathon) -> Hackathon:
    if hackathon.results_released_at is not None:
        raise InvalidStateError("The results have already been released.")
    if hackathon.status != HackathonStatus.EVALUATING:
        raise InvalidStateError(
            "Results can be released only after evaluation.", {"current_status": hackathon.status.value}
        )
    unfinished = db.scalar(
        select(func.count())
        .select_from(Submission)
        .where(Submission.hackathon_id == hackathon.id, Submission.status.not_in(FINISHED))
    )
    if unfinished:
        raise InvalidStateError(
            f"{unfinished} submission(s) are not finished yet.", {"unfinished_submissions": unfinished}
        )
    hackathon.results_released_at = utc_now()
    hackathon.status = HackathonStatus.COMPLETED
    db.flush()
    audit_service.record(
        db, "RESULTS_RELEASED", "hackathon", hackathon.id, actor=organizer, hackathon_id=hackathon.id
    )
    db.commit()
    return hackathon


# --- Teams -------------------------------------------------------------------


def _ensure_has_no_team(db: Session, hackathon_id: uuid.UUID, user_id: uuid.UUID, message: str) -> None:
    query = select(TeamMember).where(TeamMember.hackathon_id == hackathon_id, TeamMember.user_id == user_id)
    if db.scalar(query):
        raise ConflictError(message)


def create_team(db: Session, student: User, hackathon: Hackathon, name: str) -> Team:
    ensure_registration_open(hackathon)
    _ensure_has_no_team(db, hackathon.id, student.id, "You are already in a team for this hackathon.")
    if db.scalar(select(Team).where(Team.hackathon_id == hackathon.id, Team.name == name)):
        raise ConflictError("This team name is already taken.")
    team = Team(id=uuid.uuid4(), hackathon_id=hackathon.id, name=name, created_by=student.id)
    db.add(team)
    db.flush()
    db.add(TeamMember(team_id=team.id, user_id=student.id, hackathon_id=hackathon.id, member_role="leader"))
    db.flush()
    audit_service.record(
        db, "TEAM_CREATED", "team", team.id, actor=student, hackathon_id=hackathon.id, details={"name": name}
    )
    db.commit()
    return team


def add_member(db: Session, leader: User, team_id: uuid.UUID, email: str) -> Team:
    team = db.get(Team, team_id)
    membership = db.get(TeamMember, (team_id, leader.id))
    if team is None or membership is None:
        raise hidden("Team not found.", team)
    if membership.member_role != "leader":
        raise InvalidStateError("Only the team leader can add members.")
    ensure_registration_open(db.get_one(Hackathon, team.hackathon_id))
    member_limiter.check(str(leader.id))
    student = db.scalar(select(User).where(User.email == email.lower()))
    taken = student is not None and db.scalar(
        select(TeamMember.team_id).where(TeamMember.hackathon_id == team.hackathon_id, TeamMember.user_id == student.id))
    if student is None or student.role != UserRole.STUDENT or not student.is_active or taken:
        # One answer for every reason: otherwise a leader could find out who has an account here.
        raise ConflictError("This person cannot be added. They need a student account with this email address "
                            "and must not be in a team of this hackathon yet.", code="CANNOT_ADD_MEMBER")
    db.add(TeamMember(team_id=team.id, user_id=student.id, hackathon_id=team.hackathon_id))
    db.flush()
    audit_service.record(
        db, "TEAM_MEMBER_ADDED", "team", team.id, actor=leader, hackathon_id=team.hackathon_id,
        details={"added_user_id": str(student.id)},
    )
    db.commit()
    db.refresh(team)
    return team


def remove_member(db: Session, organizer: User, hackathon: Hackathon, team_id: uuid.UUID, user_id: uuid.UUID) -> Team:
    """The organizer removes a member before the registration deadline.

    Never the leader, and never after the team has submitted: the submitted project
    must keep the members it was submitted by.
    """
    team = db.get(Team, team_id)
    membership = db.get(TeamMember, (team_id, user_id))
    if team is None or team.hackathon_id != hackathon.id or membership is None:
        raise NotFoundError("Team member not found.")
    ensure_registration_open(hackathon)
    if membership.member_role == "leader":
        raise InvalidStateError("The team leader cannot be removed.")
    submission = db.scalar(select(Submission).where(Submission.team_id == team.id))
    if submission is not None and submission.status != SubmissionStatus.DRAFT:
        raise InvalidStateError("This team has already submitted its project.")
    db.delete(membership)
    db.flush()
    audit_service.record(
        db, "TEAM_MEMBER_REMOVED", "team", team.id, actor=organizer, hackathon_id=hackathon.id,
        details={"removed_user_id": str(user_id)},
    )
    db.commit()
    db.refresh(team)
    return team
