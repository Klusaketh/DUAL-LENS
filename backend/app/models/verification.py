import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt
from app.database.types import ExactDecimal, JsonType, UtcDateTime, enum_type
from app.models.enums import FinalSource, ReviewStatus, VerificationDecision
from app.models.rubric import RubricCriterion
from app.models.submission import Submission

_PENDING_REVIEW = text("status = 'pending'")


class VerificationResult(CreatedAt, Base):
    """The decision of the verification engine. Stored apart from the final score."""

    __tablename__ = "verification_results"
    __table_args__ = (
        # The database itself refuses an impossible "eligible" row.
        CheckConstraint(
            "decision <> 'auto_finalize_eligible' OR (total_a IS NOT NULL AND total_b IS NOT NULL "
            "AND difference IS NOT NULL "
            "AND CAST(difference AS REAL) <= CAST(threshold AS REAL))",
            name="eligible_is_possible",
        ),
        # The limit of 5 marks is an approved rule and never a setting.
        CheckConstraint("CAST(threshold AS REAL) = 5", name="limit_is_fixed"),
        CheckConstraint(
            "difference IS NULL OR (total_a IS NOT NULL AND total_b IS NOT NULL AND CAST(difference AS REAL) = "
            "abs(CAST(total_a AS REAL) - CAST(total_b AS REAL)))",
            name="difference_is_exact",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_jobs.id"), unique=True)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    evaluation_a_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("evaluations.id"))
    evaluation_b_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("evaluations.id"))
    total_a: Mapped[Decimal | None] = mapped_column(ExactDecimal(6, 2))
    total_b: Mapped[Decimal | None] = mapped_column(ExactDecimal(6, 2))
    difference: Mapped[Decimal | None] = mapped_column(ExactDecimal(6, 2))
    threshold: Mapped[Decimal] = mapped_column(ExactDecimal(6, 2))
    decision: Mapped[VerificationDecision] = mapped_column(
        enum_type(VerificationDecision, "verification_decision")
    )
    reasons: Mapped[list[str]] = mapped_column(JsonType)
    criterion_differences: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)
    engine_version: Mapped[str] = mapped_column(String(20))


class ManualReview(CreatedAt, Base):
    __tablename__ = "manual_reviews"
    __table_args__ = (
        CheckConstraint(
            "status <> 'finalized' OR (reviewer_id IS NOT NULL AND final_score IS NOT NULL "
            "AND finalized_at IS NOT NULL AND justification IS NOT NULL "
            "AND length(trim(justification)) >= 30)",
            name="finalized_is_complete",
        ),
        Index(
            "uq_manual_reviews_one_pending",
            "submission_id",
            unique=True,
            sqlite_where=_PENDING_REVIEW,
            postgresql_where=_PENDING_REVIEW,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"))
    # NULL when the organizer sent a submission without usable text to a human (OD-12).
    verification_result_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("verification_results.id"), unique=True
    )
    status: Mapped[ReviewStatus] = mapped_column(
        enum_type(ReviewStatus, "review_status"), default=ReviewStatus.PENDING
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    final_score: Mapped[Decimal | None] = mapped_column(ExactDecimal(7, 3))
    justification: Mapped[str | None] = mapped_column(Text)
    student_feedback: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    finalized_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    submission: Mapped[Submission] = relationship()
    verification_result: Mapped[VerificationResult | None] = relationship()
    scores: Mapped[list["ManualReviewScore"]] = relationship()


class ManualReviewScore(CreatedAt, Base):
    __tablename__ = "manual_review_scores"
    __table_args__ = (
        UniqueConstraint("manual_review_id", "criterion_id"),
        CheckConstraint("CAST(score AS REAL) >= 0", name="score_not_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    manual_review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("manual_reviews.id"))
    criterion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubric_criteria.id"))
    score: Mapped[Decimal] = mapped_column(ExactDecimal(6, 2))

    criterion: Mapped[RubricCriterion] = relationship()


class FinalResult(CreatedAt, Base):
    """Exactly one per submission, and never changed (OD-24)."""

    __tablename__ = "final_results"
    __table_args__ = (
        CheckConstraint(
            "CAST(final_score AS REAL) >= 0 AND CAST(final_score AS REAL) <= 100", name="score_0_to_100"
        ),
        CheckConstraint(
            "(source = 'manual' AND manual_review_id IS NOT NULL) OR "
            "(source = 'auto' AND manual_review_id IS NULL AND verification_result_id IS NOT NULL)",
            name="source_matches_links",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), unique=True)
    source: Mapped[FinalSource] = mapped_column(enum_type(FinalSource, "final_source"))
    final_score: Mapped[Decimal] = mapped_column(ExactDecimal(7, 3))
    aggregation_method: Mapped[str] = mapped_column(String(50))
    verification_result_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("verification_results.id"))
    manual_review_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("manual_reviews.id"))
    finalized_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    finalized_at: Mapped[datetime] = mapped_column(UtcDateTime)
