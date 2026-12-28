"""Human review: the evaluator's scores become the final result. AI results are only read."""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FinalResult, HackathonEvaluator, ManualReview, ManualReviewScore, Rubric, Submission, User
from app.models.enums import FinalSource, ReviewStatus, SubmissionStatus, UserRole
from app.schemas.evaluations import PendingReviewOut, ReviewFinalizeRequest
from app.security.permissions import (
    can_view_hackathon_internals,
    has_conflict_of_interest,
    hidden,
    is_assigned_evaluator,
)
from app.services import audit_service, scoring_engine
from app.services.state_machine import transition
from app.services.redaction import redactor_for
from app.utils.errors import (
    AlreadyFinalizedError,
    PermissionDeniedError,
    RequestValidationFailed,
)
from app.utils.time import utc_now

NO_AI_RESULT = "NO_AI_EVALUATION"  # reason shown for submissions without usable text


def list_pending(db: Session, evaluator: User) -> list[PendingReviewOut]:
    assigned = select(HackathonEvaluator.hackathon_id).where(HackathonEvaluator.user_id == evaluator.id)
    query = (
        select(ManualReview)
        .join(Submission)
        .where(ManualReview.status == ReviewStatus.PENDING, Submission.hackathon_id.in_(assigned))
        .order_by(ManualReview.created_at)
    )
    return [
        PendingReviewOut(
            review_id=review.id,
            submission_id=review.submission_id,
            project_title=redactor_for(review.submission).for_judge(review.submission.project_title),
            hackathon_title=review.submission.hackathon.title,
            reasons=review.verification_result.reasons if review.verification_result else [NO_AI_RESULT],
            created_at=review.created_at,
        )
        for review in db.scalars(query)
    ]


def get_review(db: Session, user: User, review_id: uuid.UUID) -> ManualReview:
    """Assigned evaluators, the hackathon's owner and admins. Others get 404."""
    review = db.get(ManualReview, review_id)
    if review is None or not can_view_hackathon_internals(db, user, review.submission.hackathon):
        raise hidden("Review not found.", review)
    return review


def can_finalize(db: Session, user: User, review: ManualReview) -> bool:
    hackathon_id = review.submission.hackathon_id
    return (
        review.status == ReviewStatus.PENDING
        and user.role == UserRole.EVALUATOR
        and is_assigned_evaluator(db, user, hackathon_id)
        and not has_conflict_of_interest(db, user, hackathon_id)
    )


def finalize(
    db: Session, evaluator: User, review_id: uuid.UUID, data: ReviewFinalizeRequest, key: uuid.UUID
) -> ManualReview:
    """Save the human decision. Two simultaneous calls can never both succeed."""
    review = get_review(db, evaluator, review_id)
    if has_conflict_of_interest(db, evaluator, review.submission.hackathon_id):
        raise PermissionDeniedError("You are a member of a team in this hackathon.", reason="conflict_of_interest")
    if review.status == ReviewStatus.FINALIZED:
        if review.idempotency_key == str(key) and review.reviewer_id == evaluator.id:
            return review  # the same request again
        raise AlreadyFinalizedError("This submission has already been finalized.")

    # PostgreSQL: lock the row. SQLite: the transaction already holds the write lock.
    submission = db.scalars(
        select(Submission).where(Submission.id == review.submission_id).with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    if submission.status == SubmissionStatus.MANUALLY_FINALIZED:  # another judge was faster while we waited
        raise AlreadyFinalizedError("This submission has already been finalized.")
    rubric = db.get_one(Rubric, submission.rubric_id)
    scores = _check_scores(rubric, data)

    transition(db, submission, SubmissionStatus.MANUAL_REVIEW_REQUIRED, SubmissionStatus.MANUALLY_FINALIZED)
    now = utc_now()
    final_score = scoring_engine.manual_final_score(scores.values())
    db.add_all(
        ManualReviewScore(manual_review_id=review.id, criterion_id=criterion_id, score=score)
        for criterion_id, score in scores.items()
    )
    if data.student_feedback:
        review.student_feedback = redactor_for(submission).for_judge(data.student_feedback)
    review.status = ReviewStatus.FINALIZED
    review.reviewer_id = evaluator.id
    review.final_score = final_score
    review.justification = data.justification
    review.idempotency_key = str(key)
    review.finalized_at = now
    db.flush()  # the database accepts a final result only for a finished review with the same score
    db.add(
        FinalResult(
            submission_id=submission.id,
            source=FinalSource.MANUAL,
            final_score=final_score,
            aggregation_method=scoring_engine.MANUAL_METHOD,
            verification_result_id=review.verification_result_id,
            manual_review_id=review.id,
            finalized_by=evaluator.id,
            finalized_at=now,
        )
    )
    db.flush()
    audit_service.record(
        db, "MANUAL_REVIEW_FINALIZED", "submission", submission.id,
        actor=evaluator, hackathon_id=submission.hackathon_id,
        details={"review_id": str(review.id), "final_score": str(final_score)},
    )
    db.commit()
    return review


def _check_scores(rubric: Rubric, data: ReviewFinalizeRequest) -> dict[uuid.UUID, Decimal]:
    """Every rubric criterion exactly once, and no score above its maximum."""
    criteria = {criterion.criterion_key: criterion for criterion in rubric.criteria}
    problems: list[dict[str, str]] = []
    scores: dict[uuid.UUID, Decimal] = {}
    for item in data.criterion_scores:
        criterion = criteria.get(item.criterion_key)
        if criterion is None:
            problems.append({"field": item.criterion_key, "message": "This criterion is not in the rubric."})
        elif criterion.id in scores:
            problems.append({"field": item.criterion_key, "message": "This criterion was sent twice."})
        elif item.score > criterion.max_score:
            problems.append({"field": item.criterion_key, "message": f"The maximum is {criterion.max_score}."})
        else:
            scores[criterion.id] = item.score
    sent_keys = {item.criterion_key for item in data.criterion_scores}
    problems += [
        {"field": key, "message": "A score is required."} for key in criteria if key not in sent_keys
    ]
    if problems:
        raise RequestValidationFailed("Please check the scores.", {"fields": problems})
    return scores
