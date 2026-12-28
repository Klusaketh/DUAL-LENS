"""What people add to the similarity check: the starter project, and a note about a pair they looked at.

Both have an entry in the audit log. Neither changes a score, a status or a decision.
"""

import uuid

from sqlalchemy.orm import Session

from app.models import Hackathon, SimilarityReview, StarterProject, Submission, User
from app.models.enums import SubmissionStatus
from app.schemas.similarity import SimilarityReviewIn
from app.services import audit_service, repository
from app.utils.errors import NotFoundError
from app.utils.time import utc_now


def set_starter_project(db: Session, user: User, hackathon: Hackathon, url: str) -> StarterProject:
    """Reads the public repository once and keeps the copy, so that every comparison gives the same result."""
    db.commit()  # release the database while GitHub answers
    copy = repository.read_repository(url)
    db.get_one(Hackathon, hackathon.id, with_for_update=True)  # two requests at the same time: one after the other
    if old := db.get(StarterProject, hackathon.id):
        db.delete(old)
        db.flush()
    starter = StarterProject(hackathon_id=hackathon.id, url=url, revision=copy.revision, sources=copy.sources,
                             listing=copy.listing, added_by=user.id)
    db.add(starter)
    db.flush()
    audit_service.record(db, "STARTER_PROJECT_SET", "hackathon", hackathon.id, actor=user, hackathon_id=hackathon.id,
                         details={"url": url, "revision": copy.revision, "files": len(copy.sources)})
    db.commit()
    return starter


def remove_starter_project(db: Session, user: User, hackathon: Hackathon) -> None:
    starter = db.get(StarterProject, hackathon.id)
    if starter is None:
        return
    db.delete(starter)
    db.flush()
    audit_service.record(db, "STARTER_PROJECT_REMOVED", "hackathon", hackathon.id, actor=user, hackathon_id=hackathon.id)
    db.commit()


def save_review(db: Session, user: User, hackathon: Hackathon, first_id: uuid.UUID, second_id: uuid.UUID, data: SimilarityReviewIn) -> None:
    first_id, second_id = sorted((first_id, second_id))
    projects = [db.get(Submission, item) for item in (first_id, second_id)]
    if first_id == second_id or any(
            project is None or project.hackathon_id != hackathon.id or project.status == SubmissionStatus.DRAFT for project in projects):
        raise NotFoundError("Project not found.")
    review = db.get(SimilarityReview, (first_id, second_id), with_for_update=True)
    before = review.status if review else "open"
    if review is None:
        review = SimilarityReview(first_id=first_id, second_id=second_id, hackathon_id=hackathon.id)
        db.add(review)
    review.status, review.note, review.reviewed_by, review.reviewed_at = data.status, data.note, user.id, utc_now()
    db.flush()
    audit_service.record(db, "SIMILARITY_REVIEWED", "hackathon", hackathon.id, actor=user, hackathon_id=hackathon.id,
                         details={"projects": [str(first_id), str(second_id)], "status": data.status, "before": before,
                                  "has_note": bool(data.note)})
    db.commit()
