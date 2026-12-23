import uuid

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Db, Paging
from app.models import Hackathon, HackathonEvaluator, Rubric, Submission, Team, TeamMember, User
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.schemas.common import Page
from app.schemas.hackathons import (
    ActiveRubricOut,
    EvaluatorAssign,
    EvaluatorsOut,
    HackathonCreate,
    HackathonOut,
    HackathonUpdate,
    MemberAdd,
    TeamCreate,
    TeamMemberOut,
    TeamOut,
)
from app.schemas.users import PersonOut
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    StudentUser,
    get_owned_hackathon,
    get_visible_hackathon,
)
from app.services import hackathon_service
from app.utils.errors import PermissionDeniedError

router = APIRouter(tags=["Hackathons and teams"])


def hackathon_out(db: Session, hackathon: Hackathon) -> HackathonOut:
    rubric = db.get(Rubric, hackathon.active_rubric_id) if hackathon.active_rubric_id else None
    return HackathonOut(
        id=hackathon.id,
        title=hackathon.title,
        description=hackathon.description,
        problem_statement=hackathon.problem_statement,
        submission_deadline=hackathon.submission_deadline,
        registration_deadline=hackathon.registration_deadline,
        status=hackathon.status,
        results_released_at=hackathon.results_released_at,
        submissions_open=hackathon_service.submissions_open(hackathon),
        registration_open=hackathon_service.registration_open(hackathon),
        active_rubric=ActiveRubricOut.model_validate(rubric) if rubric else None,
        created_at=hackathon.created_at,
    )


def team_out(team: Team, submission_status: SubmissionStatus | None = None) -> TeamOut:
    members = [
        TeamMemberOut(
            user_id=m.user_id, full_name=m.user.full_name, email=m.user.email, member_role=m.member_role
        )
        for m in team.members
    ]
    return TeamOut(
        id=team.id, hackathon_id=team.hackathon_id, name=team.name, members=members,
        submission_status=submission_status,
    )


@router.post("/hackathons", status_code=201)
def create_hackathon(data: HackathonCreate, user: OrganizerUser, db: Db) -> HackathonOut:
    return hackathon_out(db, hackathon_service.create_hackathon(db, user, data))


@router.get("/hackathons")
def list_hackathons(user: CurrentUser, db: Db, paging: Paging) -> Page[HackathonOut]:
    query = select(Hackathon).order_by(Hackathon.created_at.desc())
    if user.role == UserRole.STUDENT:
        query = query.where(Hackathon.status != HackathonStatus.DRAFT)
    elif user.role == UserRole.ORGANIZER:
        query = query.where(Hackathon.created_by == user.id)
    elif user.role == UserRole.EVALUATOR:
        assigned = select(HackathonEvaluator.hackathon_id).where(HackathonEvaluator.user_id == user.id)
        query = query.where(Hackathon.id.in_(assigned))
    hackathons, next_cursor = paging.fetch(db, query)
    return Page(items=[hackathon_out(db, item) for item in hackathons], next_cursor=next_cursor)


@router.get("/hackathons/{hackathon_id}")
def get_hackathon(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> HackathonOut:
    return hackathon_out(db, get_visible_hackathon(db, user, hackathon_id))


@router.patch("/hackathons/{hackathon_id}")
def update_hackathon(hackathon_id: uuid.UUID, data: HackathonUpdate, user: OrganizerUser, db: Db) -> HackathonOut:
    hackathon = get_owned_hackathon(db, user, hackathon_id)
    return hackathon_out(db, hackathon_service.update_hackathon(db, user, hackathon, data))


@router.get("/hackathons/{hackathon_id}/evaluators")
def list_evaluators(hackathon_id: uuid.UUID, user: OrganizerUser, db: Db) -> EvaluatorsOut:
    """Assigned evaluators, and the ones the organizer can still assign."""
    get_owned_hackathon(db, user, hackathon_id)
    assigned_ids = set(
        db.scalars(select(HackathonEvaluator.user_id).where(HackathonEvaluator.hackathon_id == hackathon_id))
    )
    evaluators = db.scalars(
        select(User).where(User.role == UserRole.EVALUATOR, User.is_active).order_by(User.full_name)
    ).all()
    return EvaluatorsOut(
        assigned=[PersonOut.model_validate(e) for e in evaluators if e.id in assigned_ids],
        available=[PersonOut.model_validate(e) for e in evaluators if e.id not in assigned_ids],
    )


@router.post("/hackathons/{hackathon_id}/evaluators", status_code=201)
def assign_evaluator(hackathon_id: uuid.UUID, data: EvaluatorAssign, user: OrganizerUser, db: Db) -> PersonOut:
    hackathon = get_owned_hackathon(db, user, hackathon_id)
    return PersonOut.model_validate(hackathon_service.assign_evaluator(db, user, hackathon, data.user_id))


@router.post("/hackathons/{hackathon_id}/release-results")
def release_results(hackathon_id: uuid.UUID, user: OrganizerUser, db: Db) -> HackathonOut:
    hackathon = get_owned_hackathon(db, user, hackathon_id)
    return hackathon_out(db, hackathon_service.release_results(db, user, hackathon))


@router.get("/hackathons/{hackathon_id}/teams")
def list_teams(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> list[TeamOut]:
    """The owner and the admin see all teams, a student only their own."""
    hackathon = get_visible_hackathon(db, user, hackathon_id)
    query = select(Team).where(Team.hackathon_id == hackathon.id).order_by(Team.name)
    if user.role == UserRole.STUDENT:
        query = query.join(TeamMember).where(TeamMember.user_id == user.id)
    elif user.role == UserRole.EVALUATOR:
        raise PermissionDeniedError("Your role is not allowed to do this.")
    teams = db.scalars(query).all()
    if user.role == UserRole.STUDENT:
        return [team_out(team) for team in teams]
    # Organizer and admin: also show how far each team's project is.
    rows = db.execute(select(Submission.team_id, Submission.status).where(Submission.hackathon_id == hackathon.id))
    statuses = {row.team_id: row.status for row in rows}
    return [team_out(team, statuses.get(team.id)) for team in teams]


@router.post("/hackathons/{hackathon_id}/teams", status_code=201)
def create_team(hackathon_id: uuid.UUID, data: TeamCreate, user: StudentUser, db: Db) -> TeamOut:
    hackathon = get_visible_hackathon(db, user, hackathon_id)
    return team_out(hackathon_service.create_team(db, user, hackathon, data.name))


@router.post("/teams/{team_id}/members", status_code=201)
def add_member(team_id: uuid.UUID, data: MemberAdd, user: StudentUser, db: Db) -> TeamOut:
    return team_out(hackathon_service.add_member(db, user, team_id, data.email))


@router.delete("/hackathons/{hackathon_id}/teams/{team_id}/members/{user_id}")
def remove_member(hackathon_id: uuid.UUID, team_id: uuid.UUID, user_id: uuid.UUID, user: OrganizerUser, db: Db) -> TeamOut:
    """The organizer removes a member before the registration deadline (never the leader)."""
    hackathon = get_owned_hackathon(db, user, hackathon_id)
    return team_out(hackathon_service.remove_member(db, user, hackathon, team_id, user_id))
