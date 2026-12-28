"""Role checks (403) and ownership checks (404, so that existence is not revealed).

docs/ACCESS_CONTROL_MATRIX.md lists every endpoint with the roles that may use it.
"""

import uuid
from typing import Annotated, Any, Callable

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Evaluation, Hackathon, HackathonEvaluator, Submission, TeamMember, User
from app.models.enums import HackathonStatus, UserRole
from app.security.auth import get_current_user
from app.security.rate_limit import RateLimiter
from app.utils.errors import NotFoundError, PermissionDeniedError


def require_role(*roles: UserRole) -> Callable[..., User]:
    """Dependency: the logged-in user must have one of these roles."""

    def check(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise PermissionDeniedError("Your role is not allowed to do this.", reason="role")
        return user

    return check


def limited_by(limiter: RateLimiter) -> Any:
    """For the `dependencies` of an endpoint that costs more than a normal page, such as uploads and exports."""

    def check(user: Annotated[User, Depends(get_current_user)]) -> None:
        limiter.check(str(user.id))

    return Depends(check)


CurrentUser = Annotated[User, Depends(get_current_user)]
StudentUser = Annotated[User, Depends(require_role(UserRole.STUDENT))]
OrganizerUser = Annotated[User, Depends(require_role(UserRole.ORGANIZER))]
EvaluatorUser = Annotated[User, Depends(require_role(UserRole.EVALUATOR))]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


# --- Facts about a user ------------------------------------------------------


def is_assigned_evaluator(db: Session, user: User, hackathon_id: uuid.UUID) -> bool:
    return (
        user.role == UserRole.EVALUATOR
        and db.get(HackathonEvaluator, (hackathon_id, user.id)) is not None
    )


def is_team_member(db: Session, user: User, team_id: uuid.UUID) -> bool:
    return user.role == UserRole.STUDENT and db.get(TeamMember, (team_id, user.id)) is not None


def has_conflict_of_interest(db: Session, user: User, hackathon_id: uuid.UUID) -> bool:
    """True when the user is in any team of the hackathon (OD-23)."""
    query = select(TeamMember.user_id).where(
        TeamMember.hackathon_id == hackathon_id, TeamMember.user_id == user.id
    )
    return db.scalar(query) is not None


def can_view_hackathon_internals(db: Session, user: User, hackathon: Hackathon) -> bool:
    """Owner, assigned evaluator or admin. Never a student."""
    return (
        user.role == UserRole.ADMIN
        or (user.role == UserRole.ORGANIZER and hackathon.created_by == user.id)
        or is_assigned_evaluator(db, user, hackathon.id)
    )


# --- Load an object, or 404 --------------------------------------------------


def hidden(message: str, found: object) -> NotFoundError:
    """The answer is the same whether the object exists or not. Only the audit log knows the difference."""
    return NotFoundError(message, reason=None if found is None else "not_own_object")


def get_visible_hackathon(db: Session, user: User, hackathon_id: uuid.UUID) -> Hackathon:
    hackathon = db.get(Hackathon, hackathon_id)
    if hackathon is not None:
        if user.role == UserRole.STUDENT and hackathon.status != HackathonStatus.DRAFT:
            return hackathon
        if can_view_hackathon_internals(db, user, hackathon):
            return hackathon
    raise hidden("Hackathon not found.", hackathon)


def get_owned_hackathon(db: Session, user: User, hackathon_id: uuid.UUID) -> Hackathon:
    hackathon = db.get(Hackathon, hackathon_id)
    if hackathon is None or hackathon.created_by != user.id or user.role != UserRole.ORGANIZER:
        raise hidden("Hackathon not found.", hackathon)
    return hackathon


def get_visible_submission(db: Session, user: User, submission_id: uuid.UUID) -> Submission:
    """Team member, owner, assigned evaluator or admin."""
    submission = db.get(Submission, submission_id)
    if submission is not None and (
        is_team_member(db, user, submission.team_id)
        or can_view_hackathon_internals(db, user, submission.hackathon)
    ):
        return submission
    raise hidden("Submission not found.", submission)


def get_internal_submission(db: Session, user: User, submission_id: uuid.UUID) -> Submission:
    """For evaluation data: owner, assigned evaluator or admin. Students get 404."""
    submission = db.get(Submission, submission_id)
    if submission is None or not can_view_hackathon_internals(db, user, submission.hackathon):
        raise hidden("Submission not found.", submission)
    return submission


def get_team_submission(db: Session, user: User, submission_id: uuid.UUID) -> Submission:
    """For changes by the team itself."""
    submission = db.get(Submission, submission_id)
    if submission is None or not is_team_member(db, user, submission.team_id):
        raise hidden("Submission not found.", submission)
    return submission


def get_owned_submission(db: Session, user: User, submission_id: uuid.UUID) -> Submission:
    submission = db.get(Submission, submission_id)
    if submission is None or submission.hackathon.created_by != user.id or user.role != UserRole.ORGANIZER:
        raise hidden("Submission not found.", submission)
    return submission


def get_internal_evaluation(db: Session, user: User, evaluation_id: uuid.UUID) -> Evaluation:
    evaluation = db.get(Evaluation, evaluation_id)
    submission = db.get(Submission, evaluation.submission_id) if evaluation else None
    if evaluation is None or submission is None or not can_view_hackathon_internals(db, user, submission.hackathon):
        raise hidden("Evaluation not found.", evaluation)
    return evaluation
