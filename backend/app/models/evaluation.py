import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt
from app.database.types import ExactDecimal, JsonType, UtcDateTime, enum_type
from app.models.enums import AIProvider, EvaluationStatus, JobStatus
from app.models.rubric import RubricCriterion
from app.models.submission import DocumentSegment, Submission

_ACTIVE_JOB = text("status IN ('queued', 'running')")


class EvaluationJob(CreatedAt, Base):
    """One evaluation attempt of one submission."""

    __tablename__ = "evaluation_jobs"
    __table_args__ = (
        UniqueConstraint("submission_id", "attempt_number"),
        # Only one queued or running job per submission.
        Index(
            "uq_evaluation_jobs_one_active",
            "submission_id",
            unique=True,
            sqlite_where=_ACTIVE_JOB,
            postgresql_where=_ACTIVE_JOB,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"))
    attempt_number: Mapped[int]
    rubric_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubrics.id"))
    prompt_version: Mapped[str] = mapped_column(String(50))
    input_package_hash: Mapped[str] = mapped_column(String(64))
    input_truncated: Mapped[bool] = mapped_column(default=False)
    injection_findings: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    # What was removed before the package was frozen: numbers by kind, never a removed value.
    redaction_summary: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, server_default="{}")
    status: Mapped[JobStatus] = mapped_column(enum_type(JobStatus, "job_status"), default=JobStatus.QUEUED)
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True)
    triggered_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    submission: Mapped[Submission] = relationship()
    evaluations: Mapped[list["Evaluation"]] = relationship(back_populates="job")


class EvidencePackage(CreatedAt, Base):
    """The text that both evaluators of one job received (submission.md), and what happened to every file.

    Never changed. After the retention time only the hash and the numbers stay.
    """

    __tablename__ = "evidence_packages"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_jobs.id"), primary_key=True)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    markdown: Mapped[str] = mapped_column(Text)
    markdown_sha256: Mapped[str] = mapped_column(String(64))
    manifest: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)
    summary: Mapped[dict[str, Any]] = mapped_column(JsonType)
    purged_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # emptied by the retention job


class Evaluation(CreatedAt, Base):
    """The result of one AI provider for one job. Never changed after it is finished."""

    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint("job_id", "provider"),
        CheckConstraint("status <> 'valid' OR calculated_total IS NOT NULL", name="valid_has_total"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_jobs.id"))
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    provider: Mapped[AIProvider] = mapped_column(enum_type(AIProvider, "ai_provider"))
    model_id: Mapped[str] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(50))
    rubric_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubrics.id"))
    input_package_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[EvaluationStatus] = mapped_column(
        enum_type(EvaluationStatus, "evaluation_status"), default=EvaluationStatus.PENDING
    )
    raw_response: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    reported_total: Mapped[Decimal | None] = mapped_column(ExactDecimal(6, 2))
    calculated_total: Mapped[Decimal | None] = mapped_column(ExactDecimal(6, 2))
    strengths: Mapped[list[str]] = mapped_column(JsonType, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JsonType, default=list)
    recommendations: Mapped[list[str]] = mapped_column(JsonType, default=list)
    limitations: Mapped[list[str]] = mapped_column(JsonType, default=list)
    validation_errors: Mapped[list[dict[str, str]]] = mapped_column(JsonType, default=list)
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(default=0)
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    latency_ms: Mapped[int | None]
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    job: Mapped[EvaluationJob] = relationship(back_populates="evaluations")
    criterion_scores: Mapped[list["CriterionScore"]] = relationship()


class CriterionScore(CreatedAt, Base):
    __tablename__ = "criterion_scores"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "criterion_id"),
        CheckConstraint(
            "CAST(score AS REAL) >= 0 AND CAST(score AS REAL) <= CAST(max_score AS REAL)",
            name="score_in_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    evaluation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluations.id"))
    criterion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubric_criteria.id"))
    score: Mapped[Decimal] = mapped_column(ExactDecimal(6, 2))
    max_score: Mapped[Decimal] = mapped_column(ExactDecimal(6, 2))
    feedback: Mapped[str] = mapped_column(Text)

    criterion: Mapped[RubricCriterion] = relationship()
    evidence: Mapped[list["EvidenceReference"]] = relationship(order_by="EvidenceReference.position")


class EvidenceReference(CreatedAt, Base):
    __tablename__ = "evidence_references"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    criterion_score_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("criterion_scores.id"), index=True)
    position: Mapped[int]
    claimed_source_file: Mapped[str] = mapped_column(Text)
    file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("submission_files.id"))
    location_number: Mapped[int | None]
    excerpt: Mapped[str] = mapped_column(Text)
    is_verified: Mapped[bool]
    match_ratio: Mapped[Decimal | None] = mapped_column(ExactDecimal(5, 2))
    matched_segment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("document_segments.id"))

    matched_segment: Mapped[DocumentSegment | None] = relationship()
