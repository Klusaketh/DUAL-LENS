"""Allowed status changes of a submission (LLD section 15.1)."""

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Submission
from app.models.enums import SubmissionStatus as S
from app.utils.errors import InvalidStateError

ALLOWED_TRANSITIONS: frozenset[tuple[S, S]] = frozenset({
    (S.DRAFT, S.AWAITING_EVALUATIONS),
    (S.DRAFT, S.FAILED),
    (S.AWAITING_EVALUATIONS, S.DRAFT),
    (S.AWAITING_EVALUATIONS, S.EVALUATING),
    (S.EVALUATING, S.AWAITING_VERIFICATION),
    (S.AWAITING_VERIFICATION, S.AUTO_FINALIZED),
    (S.AWAITING_VERIFICATION, S.MANUAL_REVIEW_REQUIRED),
    (S.FAILED, S.MANUAL_REVIEW_REQUIRED),
    (S.MANUAL_REVIEW_REQUIRED, S.MANUALLY_FINALIZED),
})


def transition(db: Session, submission: Submission, from_status: S, to_status: S) -> None:
    """Compare-and-set: the change happens only if the status is still `from_status`."""
    if (from_status, to_status) not in ALLOWED_TRANSITIONS:
        raise InvalidStateError(f"A submission cannot go from {from_status} to {to_status}.")
    result = db.execute(
        update(Submission)
        .where(Submission.id == submission.id, Submission.status == from_status)
        .values(status=to_status)
        .execution_options(synchronize_session=False)
    )
    db.refresh(submission)
    if result.rowcount != 1:
        raise InvalidStateError(
            "The submission is no longer in the expected state.",
            {"current_status": submission.status.value, "expected_status": from_status.value},
        )
