"""Evaluation data. Only for organizers (own hackathon), assigned evaluators and admins."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import Field

from app.models.enums import (
    AIProvider,
    EvaluationStatus,
    FinalSource,
    JobStatus,
    ReviewStatus,
    SubmissionStatus,
    VerificationDecision,
)
from app.schemas.common import FinalScore, RequestModel, ResponseModel, Score, text_field
from app.schemas.hackathons import RubricOut
from app.schemas.submissions import SubmissionOut


class JobStartedOut(ResponseModel):
    job_id: uuid.UUID
    attempt_number: int
    status: JobStatus
    submission_status: SubmissionStatus


class HackathonJobsOut(ResponseModel):
    jobs_created: int
    skipped: int


class EvaluationSummary(ResponseModel):
    id: uuid.UUID
    slot: str  # "A", "B", or "C" for the advisory third opinion (OD-34)
    provider: AIProvider
    model_id: str
    status: EvaluationStatus
    calculated_total: Score | None


class JobOut(ResponseModel):
    job_id: uuid.UUID
    attempt_number: int
    status: JobStatus
    prompt_version: str
    input_package_hash: str
    input_truncated: bool
    injection_findings: list[dict[str, Any]]
    started_at: datetime | None
    completed_at: datetime | None
    evaluations: list[EvaluationSummary]


class JobsOut(ResponseModel):
    items: list[JobOut]


class EvidenceOut(ResponseModel):
    claimed_source_file: str
    location_number: int | None
    excerpt: str
    is_verified: bool
    match_ratio: Score | None
    matched_location: str | None  # e.g. "page 5"
    location_mismatch: bool


class CriterionScoreOut(ResponseModel):
    criterion_key: str
    criterion_name: str
    score: Score
    max_score: Score
    feedback: str
    evidence: list[EvidenceOut]


class EvaluationOut(EvaluationSummary):
    job_id: uuid.UUID
    submission_id: uuid.UUID
    prompt_version: str
    rubric_id: uuid.UUID
    input_package_hash: str
    reported_total: Score | None
    strengths: list[str]
    weaknesses: list[str]
    recommendations: list[str]
    limitations: list[str]
    validation_errors: list[dict[str, str]]
    error_code: str | None
    error_message: str | None
    retry_count: int
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int | None
    started_at: datetime | None
    completed_at: datetime | None
    criterion_scores: list[CriterionScoreOut]
    raw_response: dict[str, Any] | None = None


class FinalResultOut(ResponseModel):
    source: FinalSource
    final_score: FinalScore
    display_score: str
    aggregation_method: str
    finalized_at: datetime


class VerificationOut(ResponseModel):
    job_id: uuid.UUID
    decision: VerificationDecision
    total_a: Score | None
    total_b: Score | None
    difference: Score | None
    threshold: Score
    reasons: list[str]
    criterion_differences: list[dict[str, Any]]
    engine_version: str
    final_result: FinalResultOut | None


# --- Human review --------------------------------------------------------------


class PendingReviewOut(ResponseModel):
    anonymous_code: str
    review_id: uuid.UUID
    submission_id: uuid.UUID
    project_title: str
    hackathon_title: str
    reasons: list[str]
    created_at: datetime


class HumanScoreOut(ResponseModel):
    criterion_key: str
    score: Score


class ReviewOut(ResponseModel):
    review_id: uuid.UUID
    status: ReviewStatus
    can_finalize: bool
    problem_statement: str
    submission: SubmissionOut
    rubric: RubricOut
    evaluation_a: EvaluationOut | None
    evaluation_b: EvaluationOut | None
    # Advisory third opinion (OD-34): shown to the judge, never part of the decision.
    evaluation_c: EvaluationOut | None = None
    advisory_provider_name: str | None = None
    verification: VerificationOut | None
    injection_findings: list[dict[str, Any]]
    reviewer_name: str | None
    human_scores: list[HumanScoreOut]
    final_score: FinalScore | None
    justification: str | None
    finalized_at: datetime | None


class HumanScoreIn(RequestModel):
    criterion_key: str
    score: Annotated[Decimal, Field(ge=0, multiple_of=Decimal("0.5"))]


class ReviewFinalizeRequest(RequestModel):
    """No reviewer, time or total here: they come from the server."""

    criterion_scores: list[HumanScoreIn]
    justification: Annotated[str, text_field(30, 5000)]


class ReviewFinalizedOut(ResponseModel):
    review_id: uuid.UUID
    status: ReviewStatus
    final_score: FinalScore
    submission_status: SubmissionStatus
    finalized_at: datetime


# --- Reports -------------------------------------------------------------------


class SubmissionRow(ResponseModel):
    submission_id: uuid.UUID
    team_name: str
    anonymous_code: str
    project_title: str
    status: SubmissionStatus
    total_a: Score | None
    total_b: Score | None
    difference: Score | None
    decision: VerificationDecision | None
    reasons: list[str]
    final_score: FinalScore | None
    source: FinalSource | None
    review_id: uuid.UUID | None


class HackathonReport(ResponseModel):
    hackathon_id: uuid.UUID
    total_submissions: int
    draft: int
    awaiting_evaluations: int
    evaluating: int
    awaiting_verification: int
    auto_finalized: int
    manual_review_required: int
    manually_finalized: int
    failed: int
    evaluations_failed: int
    evaluations_validation_failed: int
    submissions: list[SubmissionRow]


class FinalCriterionOut(ResponseModel):
    criterion_key: str
    name: str
    max_score: Score
    final_score: Score


class StudentReport(ResponseModel):
    """What a team sees after the release (OD-16). No internal data."""

    project_title: str
    final_score_display: str
    criteria: list[FinalCriterionOut]
    strengths: list[str]
    recommendations: list[str]


class SubmissionReport(ResponseModel):
    submission: SubmissionOut
    rubric: RubricOut | None
    evaluation_a: EvaluationOut | None
    evaluation_b: EvaluationOut | None
    evaluation_c: EvaluationOut | None = None
    verification: VerificationOut | None
    final_result: FinalResultOut | None
    final_criteria: list[FinalCriterionOut]
    reviewer_name: str | None
    justification: str | None


# --- Audit ---------------------------------------------------------------------


class AuditOut(ResponseModel):
    sequence_no: int
    actor_id: uuid.UUID | None
    actor_type: str
    actor_name: str | None
    action: str
    entity_type: str
    entity_id: uuid.UUID
    hackathon_id: uuid.UUID | None
    details: dict[str, Any]
    prev_hash: str | None
    record_hash: str
    created_at: datetime


class ChainReportOut(ResponseModel):
    ok: bool
    records_checked: int
    first_broken_sequence_no: int | None


# --- Similarity (OD-37): organizers and admins only, for investigation, not proof -------


class SimilaritySide(ResponseModel):
    submission_id: uuid.UUID
    project_title: str
    team_name: str
    anonymous_code: str


class SimilarityPair(ResponseModel):
    submission_a: SimilaritySide
    submission_b: SimilaritySide
    document_similarity: float
    document_level: str  # high, medium, low
    code_similarity: float | None  # None when one of them has no repository snapshot
    code_level: str  # high, medium, low, none
    shared_passages: list[str]


class SimilarityReport(ResponseModel):
    hackathon_id: uuid.UUID
    submissions_compared: int
    repositories_compared: int
    pairs: list[SimilarityPair]
    method: str
    notice: str
