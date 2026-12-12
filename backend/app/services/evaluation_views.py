"""Turns stored evaluation data into API responses. Reads only, never changes anything."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Evaluation, EvaluationJob, EvidenceReference, FinalResult, Submission, VerificationResult
from app.models.enums import AIProvider
from app.schemas.common import display_score
from app.schemas.evaluations import (
    CriterionScoreOut,
    EvaluationOut,
    EvaluationSummary,
    EvidenceOut,
    FinalResultOut,
    JobOut,
    VerificationOut,
)

SLOTS = {AIProvider.OPENAI: "A", AIProvider.ANTHROPIC: "B", AIProvider.ADVISORY: "C"}


def latest_job(db: Session, submission: Submission) -> EvaluationJob | None:
    query = (
        select(EvaluationJob)
        .where(EvaluationJob.submission_id == submission.id)
        .order_by(EvaluationJob.attempt_number.desc())
        .limit(1)
    )
    return db.scalar(query)


def latest_verification(db: Session, submission: Submission) -> VerificationResult | None:
    query = (
        select(VerificationResult)
        .where(VerificationResult.submission_id == submission.id)
        .order_by(VerificationResult.created_at.desc())
        .limit(1)
    )
    return db.scalar(query)


def evaluation_pair(job: EvaluationJob | None) -> tuple[Evaluation | None, Evaluation | None]:
    by_slot = {SLOTS[evaluation.provider]: evaluation for evaluation in job.evaluations} if job else {}
    return by_slot.get("A"), by_slot.get("B")


def advisory_evaluation(job: EvaluationJob | None) -> Evaluation | None:
    """Evaluator C, the advisory third opinion (OD-34). Never part of the decision."""
    if job is None:
        return None
    return next((item for item in job.evaluations if item.provider == AIProvider.ADVISORY), None)


def _summary_fields(evaluation: Evaluation) -> dict:
    return {
        "id": evaluation.id,
        "slot": SLOTS[evaluation.provider],
        "provider": evaluation.provider,
        "model_id": evaluation.model_id,
        "status": evaluation.status,
        "calculated_total": evaluation.calculated_total,
    }


def job_out(job: EvaluationJob) -> JobOut:
    return JobOut(
        job_id=job.id,
        attempt_number=job.attempt_number,
        status=job.status,
        prompt_version=job.prompt_version,
        input_package_hash=job.input_package_hash,
        input_truncated=job.input_truncated,
        injection_findings=job.injection_findings,
        started_at=job.started_at,
        completed_at=job.completed_at,
        evaluations=[
            EvaluationSummary(**_summary_fields(e)) for e in (*evaluation_pair(job), advisory_evaluation(job)) if e
        ],
    )


def _evidence_out(evidence: EvidenceReference) -> EvidenceOut:
    segment = evidence.matched_segment
    return EvidenceOut(
        claimed_source_file=evidence.claimed_source_file,
        location_number=evidence.location_number,
        excerpt=evidence.excerpt,
        is_verified=evidence.is_verified,
        match_ratio=evidence.match_ratio,
        matched_location=f"{segment.segment_type} {segment.segment_number}" if segment else None,
        location_mismatch=segment is not None and segment.segment_number != evidence.location_number,
    )


def evaluation_out(evaluation: Evaluation | None, include_raw: bool = False) -> EvaluationOut | None:
    if evaluation is None:
        return None
    rows = sorted(evaluation.criterion_scores, key=lambda row: row.criterion.display_order)
    copied = (
        "job_id", "submission_id", "prompt_version", "rubric_id", "input_package_hash", "reported_total",
        "strengths", "weaknesses", "recommendations", "limitations", "validation_errors", "error_code",
        "error_message", "retry_count", "input_tokens", "output_tokens", "latency_ms", "started_at",
        "completed_at",
    )
    return EvaluationOut(
        **_summary_fields(evaluation),
        **{name: getattr(evaluation, name) for name in copied},
        criterion_scores=[
            CriterionScoreOut(
                criterion_key=row.criterion.criterion_key,
                criterion_name=row.criterion.name,
                score=row.score,
                max_score=row.max_score,
                feedback=row.feedback,
                evidence=[_evidence_out(item) for item in row.evidence],
            )
            for row in rows
        ],
        raw_response=evaluation.raw_response if include_raw else None,
    )


def final_result_out(db: Session, submission: Submission) -> FinalResultOut | None:
    result = db.scalar(select(FinalResult).where(FinalResult.submission_id == submission.id))
    if result is None:
        return None
    return FinalResultOut(
        source=result.source,
        final_score=result.final_score,
        display_score=display_score(result.final_score),
        aggregation_method=result.aggregation_method,
        finalized_at=result.finalized_at,
    )


def verification_out(db: Session, submission: Submission) -> VerificationOut | None:
    verification = latest_verification(db, submission)
    if verification is None:
        return None
    return VerificationOut(
        job_id=verification.job_id,
        decision=verification.decision,
        total_a=verification.total_a,
        total_b=verification.total_b,
        difference=verification.difference,
        threshold=verification.threshold,
        reasons=verification.reasons,
        criterion_differences=verification.criterion_differences,
        engine_version=verification.engine_version,
        final_result=final_result_out(db, submission),
    )
