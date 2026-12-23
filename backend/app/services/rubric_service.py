"""Rubrics: drafts can be edited, approved versions never change (TD-20)."""

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Hackathon, Rubric, RubricCriterion, User
from app.models.enums import RubricStatus
from app.schemas.hackathons import RubricIn
from app.services import audit_service
from app.services.hackathon_service import EDITABLE
from app.utils.errors import InvalidStateError, RequestValidationFailed
from app.utils.hashing import canonical_json, decimal_text, sha256_text
from app.utils.time import utc_now

REQUIRED_TOTAL = Decimal("100")


def _build_criteria(data: RubricIn) -> list[RubricCriterion]:
    criteria = []
    for order, item in enumerate(data.criteria, start=1):
        bands = [band.model_dump(mode="json") for band in item.scoring_bands] if item.scoring_bands else None
        fields = item.model_dump(exclude={"scoring_bands"})
        criteria.append(RubricCriterion(**fields, scoring_bands=bands, display_order=order))
    return criteria


def create_rubric(db: Session, organizer: User, hackathon: Hackathon, data: RubricIn) -> Rubric:
    """Always a new draft with the next version number."""
    last_version = db.scalar(select(func.max(Rubric.version)).where(Rubric.hackathon_id == hackathon.id))
    rubric = Rubric(
        id=uuid.uuid4(),
        hackathon_id=hackathon.id,
        version=(last_version or 0) + 1,
        title=data.title,
        total_max_score=data.total_max_score,
        criteria=_build_criteria(data),
    )
    db.add(rubric)
    db.flush()
    audit_service.record(
        db, "RUBRIC_CREATED", "rubric", rubric.id, actor=organizer, hackathon_id=hackathon.id,
        details={"version": rubric.version},
    )
    db.commit()
    return rubric


def _ensure_draft(rubric: Rubric) -> None:
    if rubric.status != RubricStatus.DRAFT:
        raise InvalidStateError(
            "An approved rubric cannot be changed. Create a new version instead.",
            {"current_status": rubric.status.value},
        )


def update_rubric(db: Session, organizer: User, rubric: Rubric, data: RubricIn) -> Rubric:
    _ensure_draft(rubric)
    rubric.updated_at = utc_now()
    rubric.title = data.title
    rubric.criteria.clear()
    db.flush()  # remove the old criteria first, so that keys can be used again
    rubric.criteria.extend(_build_criteria(data))
    db.flush()
    audit_service.record(
        db, "RUBRIC_UPDATED", "rubric", rubric.id, actor=organizer, hackathon_id=rubric.hackathon_id,
        details={"version": rubric.version},
    )
    db.commit()
    return rubric


def rubric_hash(rubric: Rubric) -> str:
    """Fingerprint of everything in the rubric that influences scoring."""
    content = {
        "version": rubric.version,
        "title": rubric.title,
        "total_max_score": decimal_text(rubric.total_max_score),
        "criteria": [
            {
                "criterion_key": c.criterion_key,
                "name": c.name,
                "description": c.description,
                "max_score": decimal_text(c.max_score),
                "evaluation_guidance": c.evaluation_guidance,
                "scoring_bands": c.scoring_bands,
            }
            for c in rubric.criteria
        ],
    }
    return sha256_text(canonical_json(content))


def approve_rubric(db: Session, organizer: User, hackathon: Hackathon, rubric: Rubric) -> Rubric:
    _ensure_draft(rubric)
    if hackathon.status not in EDITABLE:
        raise InvalidStateError("A rubric cannot be approved after evaluation has started.")
    total = sum((criterion.max_score for criterion in rubric.criteria), Decimal(0))
    if not rubric.criteria or total != REQUIRED_TOTAL:
        raise RequestValidationFailed(
            "The maximum scores of all criteria must add up to 100.",
            {"sum_of_criteria": f"{total.normalize():f}", "expected": "100"},
        )
    if hackathon.active_rubric_id:
        db.get_one(Rubric, hackathon.active_rubric_id).status = RubricStatus.ARCHIVED
    rubric.content_hash = rubric_hash(rubric)
    rubric.approved_by = organizer.id
    rubric.approved_at = utc_now()
    rubric.status = RubricStatus.APPROVED
    hackathon.active_rubric_id = rubric.id
    db.flush()
    audit_service.record(
        db, "RUBRIC_APPROVED", "rubric", rubric.id, actor=organizer, hackathon_id=hackathon.id,
        details={"version": rubric.version, "content_hash": rubric.content_hash},
    )
    db.commit()
    return rubric
