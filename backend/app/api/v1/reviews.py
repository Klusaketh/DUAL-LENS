import uuid

from fastapi import APIRouter

from app.api.deps import Db, IdempotencyKey
from app.config import get_settings
from app.api.v1.submissions import submission_out
from app.models import Rubric, User
from app.schemas.common import Page
from app.schemas.evaluations import (
    HumanScoreOut,
    PendingReviewOut,
    ReviewFinalizedOut,
    ReviewFinalizeRequest,
    ReviewOut,
)
from app.schemas.hackathons import RubricOut
from app.security.permissions import CurrentUser, EvaluatorUser
from app.services import manual_review_service
from app.services.evaluation_views import (
    advisory_evaluation,
    evaluation_out,
    evaluation_pair,
    latest_job,
    verification_out,
)

router = APIRouter(prefix="/reviews", tags=["Human review"])


@router.get("/pending")
def list_pending(user: EvaluatorUser, db: Db) -> Page[PendingReviewOut]:
    """The whole queue of this evaluator (no paging in the prototype)."""
    return Page(items=manual_review_service.list_pending(db, user))


@router.get("/{review_id}")
def get_review(review_id: uuid.UUID, user: CurrentUser, db: Db) -> ReviewOut:
    review = manual_review_service.get_review(db, user, review_id)
    submission = review.submission
    job = latest_job(db, submission)
    evaluation_a, evaluation_b = evaluation_pair(job)
    reviewer = db.get(User, review.reviewer_id) if review.reviewer_id else None
    return ReviewOut(
        review_id=review.id,
        status=review.status,
        can_finalize=manual_review_service.can_finalize(db, user, review),
        problem_statement=submission.hackathon.problem_statement,
        submission=submission_out(submission, user),
        rubric=RubricOut.model_validate(db.get_one(Rubric, submission.rubric_id)),
        evaluation_a=evaluation_out(evaluation_a),
        evaluation_b=evaluation_out(evaluation_b),
        evaluation_c=evaluation_out(advisory_evaluation(job)),
        advisory_provider_name=get_settings().advisory_provider_name or None,
        verification=verification_out(db, submission),
        injection_findings=job.injection_findings if job else [],
        reviewer_name=reviewer.full_name if reviewer else None,
        human_scores=[
            HumanScoreOut(criterion_key=row.criterion.criterion_key, score=row.score) for row in review.scores
        ],
        final_score=review.final_score,
        justification=review.justification,
        finalized_at=review.finalized_at,
    )


@router.post("/{review_id}/finalize")
def finalize(
    review_id: uuid.UUID, data: ReviewFinalizeRequest, key: IdempotencyKey, user: EvaluatorUser, db: Db
) -> ReviewFinalizedOut:
    review = manual_review_service.finalize(db, user, review_id, data, key)
    return ReviewFinalizedOut(
        review_id=review.id,
        status=review.status,
        final_score=review.final_score,
        submission_status=review.submission.status,
        finalized_at=review.finalized_at,
    )
