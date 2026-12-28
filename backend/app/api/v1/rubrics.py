import uuid

from fastapi import APIRouter, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Db
from app.models import Hackathon, Rubric, User
from app.models.enums import UserRole
from app.schemas.hackathons import RubricIn, RubricOut
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    get_owned_hackathon,
    get_visible_hackathon,
    hidden,
)
from app.services import rubric_service
from app.utils.errors import InvalidStateError, NotFoundError

router = APIRouter(tags=["Rubrics"])


def _get_owned_rubric(db: Session, user: User, rubric_id: uuid.UUID) -> tuple[Hackathon, Rubric]:
    rubric = db.get(Rubric, rubric_id, with_for_update=True)
    hackathon = db.get(Hackathon, rubric.hackathon_id) if rubric else None
    if rubric is None or hackathon is None or hackathon.created_by != user.id:
        raise hidden("Rubric not found.", rubric)
    return hackathon, rubric


@router.post("/hackathons/{hackathon_id}/rubrics", status_code=201, response_model=RubricOut)
def create_rubric(hackathon_id: uuid.UUID, data: RubricIn, user: OrganizerUser, db: Db) -> Rubric:
    hackathon = get_owned_hackathon(db, user, hackathon_id)
    return rubric_service.create_rubric(db, user, hackathon, data)


@router.get("/hackathons/{hackathon_id}/rubrics", response_model=list[RubricOut])
def list_rubrics(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> list[Rubric]:
    """Students see only the approved active version."""
    hackathon = get_visible_hackathon(db, user, hackathon_id)
    query = select(Rubric).where(Rubric.hackathon_id == hackathon.id).order_by(Rubric.version.desc())
    if user.role == UserRole.STUDENT:
        query = query.where(Rubric.id == hackathon.active_rubric_id)
    return list(db.scalars(query))


@router.get("/rubrics/{rubric_id}", response_model=RubricOut)
def get_rubric(rubric_id: uuid.UUID, user: CurrentUser, db: Db) -> Rubric:
    rubric = db.get(Rubric, rubric_id)
    try:
        hackathon = get_visible_hackathon(db, user, rubric.hackathon_id) if rubric else None
    except NotFoundError:
        hackathon = None
    if rubric is None or hackathon is None or (
        user.role == UserRole.STUDENT and hackathon.active_rubric_id != rubric.id
    ):
        raise hidden("Rubric not found.", rubric)
    return rubric


@router.patch("/rubrics/{rubric_id}", response_model=RubricOut)
def update_rubric(rubric_id: uuid.UUID, data: RubricIn, user: OrganizerUser, db: Db,
                  if_match: str | None = Header(default=None)) -> Rubric:
    _, rubric = _get_owned_rubric(db, user, rubric_id)
    if if_match and if_match.strip('"').replace("Z", "+00:00") != rubric.updated_at.isoformat():
        raise InvalidStateError("Another tab changed this draft. Reload before saving.")
    return rubric_service.update_rubric(db, user, rubric, data)


@router.post("/rubrics/{rubric_id}/approve", response_model=RubricOut)
def approve_rubric(rubric_id: uuid.UUID, user: OrganizerUser, db: Db) -> Rubric:
    hackathon, rubric = _get_owned_rubric(db, user, rubric_id)
    return rubric_service.approve_rubric(db, user, hackathon, rubric)
