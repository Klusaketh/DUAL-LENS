"""Takes the stored evaluations of a job, asks the verification engine, and stores the outcome.

The engine decides. This file only loads, saves and routes, in one transaction.
"""

import uuid

from sqlalchemy.orm import Session

from app.models.submission import RepositorySnapshot
from app.models import Evaluation, EvaluationJob, FinalResult, ManualReview, VerificationResult
from app.models.enums import AIProvider, FinalSource, JobStatus, SubmissionStatus, VerificationDecision
from app.services import audit_service, scoring_engine, verification_engine
from app.services.state_machine import transition
from app.services.verification_engine import CriterionSnapshot, EvalSnapshot, JobSnapshot
from app.utils.time import utc_now


def _snapshot(evaluation: Evaluation | None) -> EvalSnapshot | None:
    if evaluation is None:
        return None
    return EvalSnapshot(
        provider=evaluation.provider,
        status=evaluation.status,
        rubric_id=evaluation.rubric_id,
        input_package_hash=evaluation.input_package_hash,
        calculated_total=evaluation.calculated_total,
        insufficient_evidence=evaluation.status.value == "valid" and any(
            not row.evidence for row in evaluation.criterion_scores
        ),
        criteria=tuple(
            CriterionSnapshot(row.criterion.criterion_key, row.score, row.max_score)
            for row in sorted(evaluation.criterion_scores, key=lambda row: row.criterion.display_order)
        ),
    )


def verify_and_route(
    db: Session, job: EvaluationJob, *, interrupted: bool = False, sanitization_failed: bool = False,
    file_held: bool = False,
) -> VerificationResult:
    """Does not commit: the caller commits everything together or nothing."""
    by_provider = {evaluation.provider: evaluation for evaluation in job.evaluations}
    evaluation_a = by_provider.get(AIProvider.OPENAI)
    evaluation_b = by_provider.get(AIProvider.ANTHROPIC)
    snapshot = db.get(RepositorySnapshot, job.submission_id)
    outcome = verification_engine.verify(
        _snapshot(evaluation_a),
        _snapshot(evaluation_b),
        JobSnapshot(
            rubric_id=job.rubric_id,
            input_package_hash=job.input_package_hash,
            injection_suspected=bool(job.injection_findings),
            repository_unverified=bool(job.submission.github_url and not (snapshot and snapshot.sources)),
            interrupted=interrupted,
            sanitization_failed=sanitization_failed,
            file_held=file_held,
        ),
    )
    verification = VerificationResult(
        id=uuid.uuid4(),
        job_id=job.id,
        submission_id=job.submission_id,
        evaluation_a_id=evaluation_a.id if evaluation_a else None,
        evaluation_b_id=evaluation_b.id if evaluation_b else None,
        total_a=outcome.total_a,
        total_b=outcome.total_b,
        difference=outcome.difference,
        threshold=outcome.threshold,
        decision=outcome.decision,
        reasons=outcome.reasons,
        criterion_differences=outcome.criterion_differences,
        engine_version=outcome.engine_version,
    )
    db.add(verification)
    db.flush()
    audit_service.record(
        db, "VERIFICATION_DECIDED", "submission", job.submission_id,
        hackathon_id=job.submission.hackathon_id,
        details={
            "job_id": str(job.id),
            "decision": outcome.decision.value,
            "reasons": outcome.reasons,
            "total_a": str(outcome.total_a),
            "total_b": str(outcome.total_b),
            "difference": str(outcome.difference),
            "threshold": str(outcome.threshold),
        },
    )
    if outcome.decision == VerificationDecision.AUTO_FINALIZE_ELIGIBLE:
        _auto_finalize(db, job, verification)
    else:
        _send_to_review(db, job, verification)
    job.status = JobStatus.COMPLETED
    job.completed_at = utc_now()
    db.flush()
    return verification


def _auto_finalize(db: Session, job: EvaluationJob, verification: VerificationResult) -> None:
    assert verification.total_a is not None and verification.total_b is not None
    final_score = scoring_engine.auto_final_score(verification.total_a, verification.total_b)
    transition(db, job.submission, SubmissionStatus.AWAITING_VERIFICATION, SubmissionStatus.AUTO_FINALIZED)
    db.add(
        FinalResult(
            submission_id=job.submission_id,
            source=FinalSource.AUTO,
            final_score=final_score,
            aggregation_method=scoring_engine.AUTO_METHOD,
            verification_result_id=verification.id,
            finalized_at=utc_now(),
        )
    )
    db.flush()
    audit_service.record(
        db, "RESULT_FINALIZED", "submission", job.submission_id, hackathon_id=job.submission.hackathon_id,
        details={"source": "auto", "final_score": str(final_score), "method": scoring_engine.AUTO_METHOD},
    )


def _send_to_review(db: Session, job: EvaluationJob, verification: VerificationResult) -> None:
    transition(
        db, job.submission, SubmissionStatus.AWAITING_VERIFICATION, SubmissionStatus.MANUAL_REVIEW_REQUIRED
    )
    db.add(ManualReview(submission_id=job.submission_id, verification_result_id=verification.id))
    db.flush()
