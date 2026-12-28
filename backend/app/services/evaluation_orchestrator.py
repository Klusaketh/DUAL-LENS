"""Runs evaluation jobs: one frozen package, two independent calls, then verification.

Started by FastAPI BackgroundTasks. The same functions can later be called by a Celery
worker. Database sessions are short and never stay open during an AI call.
"""

import asyncio
import logging
import time
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import BaseEvaluator, ProviderResult
from app.ai.factory import build_evaluators
from app.ai.input_package import EvaluationInputPackage
from app.config import get_settings
from app.database.session import read_session, write_session
from app.models import CriterionScore, Evaluation, EvaluationJob, EvidencePackage, EvidenceReference, Rubric
from app.models.enums import AIProvider, EvaluationStatus, JobStatus, SubmissionStatus
from app.services import audit_service, output_validator
from app.services.output_validator import ValidationOutcome
from app.services.package_builder import build_package
from app.services.redaction import RedactionError
from app.services.state_machine import transition
from app.services.verification_service import verify_and_route
from app.services.worker_status import longest_job_seconds
from app.utils import context
from app.utils.time import utc_now

logger = logging.getLogger(__name__)

UNFINISHED = (EvaluationStatus.PENDING, EvaluationStatus.RUNNING)


class AlreadyStartedError(Exception):
    """The same job was handed over a second time. The first run goes on, and nothing is asked or paid twice."""


class FileHeldError(Exception):
    """The virus check found something in a document when the job was created."""


TRUNCATION_NOTE = "TRUNCATED_INPUT: the submission was too long, so both evaluators received a shortened text."


def run_jobs(job_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Background entry point. Runs in its own thread with its own event loop.

    Returns the jobs that even the error handling could not close, normally none.
    """
    return asyncio.run(_run_all(job_ids))


async def _run_all(job_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    limit = asyncio.Semaphore(get_settings().evaluation_concurrency)
    stuck: list[uuid.UUID] = []

    async def run_limited(job_id: uuid.UUID) -> None:
        if context.request_id.get() is None:
            context.request_id.set(str(job_id))  # in the worker: all audit entries of this job have the same ID
        async with limit:
            started = time.monotonic()
            try:
                await asyncio.wait_for(run_job(job_id), longest_job_seconds())
                logger.info("Evaluation job %s ended after %.1f s", job_id, time.monotonic() - started)
            except TimeoutError:
                logger.error("Evaluation job %s took too long and was stopped", job_id)
                _close_or_report(job_id, stuck)
            except Exception:
                logger.exception("Evaluation job %s could not be closed. An admin must look at it", job_id)
                stuck.append(job_id)

    await asyncio.gather(*(run_limited(job_id) for job_id in job_ids))
    return stuck


def _close_or_report(job_id: uuid.UUID, stuck: list[uuid.UUID]) -> None:
    try:
        close_interrupted_job(job_id)
    except Exception:
        logger.exception("Evaluation job %s could not be closed. An admin must look at it", job_id)
        stuck.append(job_id)


async def run_job(job_id: uuid.UUID) -> None:
    try:
        from app.services.model_options import for_job
        from app.database.session import read_session
        with read_session() as db:
            settings = for_job(db, db.get_one(EvaluationJob, job_id))
        evaluator_a, evaluator_b = build_evaluators(settings)
        try:
            package, id_a, id_b = _begin(job_id, evaluator_a, evaluator_b)
        except AlreadyStartedError:
            logger.warning("Evaluation job %s was started before. This second start is ignored", job_id)
            return
        except (RedactionError, FileHeldError) as error:  # nothing leaves the server
            review_without_evaluation(job_id, file_held=isinstance(error, FileHeldError))
            return
        # Two independent tasks. Neither receives the other's evaluation ID, result or score.
        await asyncio.gather(
            _run_one(evaluator_a, package, id_a, AIProvider.OPENAI),
            _run_one(evaluator_b, package, id_b, AIProvider.ANTHROPIC),
        )
        with write_session() as db:
            job = db.get_one(EvaluationJob, job_id)
            transition(db, job.submission, SubmissionStatus.EVALUATING, SubmissionStatus.AWAITING_VERIFICATION)
            verify_and_route(db, job)
            db.commit()
    except Exception:
        # Nothing was finalized (the transaction was rolled back). A human takes over.
        logger.exception("Evaluation job %s stopped unexpectedly", job_id)
        close_interrupted_job(job_id)


def _begin(
    job_id: uuid.UUID, evaluator_a: BaseEvaluator, evaluator_b: BaseEvaluator
) -> tuple[EvaluationInputPackage, uuid.UUID, uuid.UUID]:
    with write_session() as db:
        job = db.get_one(EvaluationJob, job_id, with_for_update=True)
        if job.status != JobStatus.QUEUED:
            raise AlreadyStartedError
        transition(db, job.submission, SubmissionStatus.AWAITING_EVALUATIONS, SubmissionStatus.EVALUATING)
        job.status = JobStatus.RUNNING
        job.started_at = utc_now()
        if job.redaction_summary.get("status") == "failed":
            raise RedactionError("This text could not be cleaned when the job was created.")
        if job.redaction_summary.get("status") == "held":
            raise FileHeldError
        package = build_package(db, job.submission, db.get_one(Rubric, job.rubric_id), job.id).package
        stored = db.get(EvidencePackage, job.id)  # what a person can read later must be what the evaluators get now
        if package.sha256() != job.input_package_hash or (stored and stored.markdown != package.markdown):
            raise RuntimeError("The submission or rubric changed after the job was created")
        ids = [_create_evaluation(db, job, evaluator) for evaluator in (evaluator_a, evaluator_b)]
        db.commit()
        return package, ids[0], ids[1]


def review_without_evaluation(job_id: uuid.UUID, file_held: bool = False) -> None:
    """Secrets could not be removed for sure, or a document is held. No evaluator is called, and a judge decides."""
    with write_session() as db:
        job = db.get_one(EvaluationJob, job_id)
        transition(db, job.submission, SubmissionStatus.AWAITING_EVALUATIONS, SubmissionStatus.EVALUATING)
        transition(db, job.submission, SubmissionStatus.EVALUATING, SubmissionStatus.AWAITING_VERIFICATION)
        job.started_at = utc_now()
        audit_service.record(
            db, "FILE_HELD" if file_held else "SANITIZATION_FAILED", "submission", job.submission_id, outcome="failed",
            hackathon_id=job.submission.hackathon_id, details={"job_id": str(job.id)},
        )
        verify_and_route(db, job, sanitization_failed=not file_held, file_held=file_held)
        db.commit()


def _create_evaluation(db: Session, job: EvaluationJob, evaluator: BaseEvaluator) -> uuid.UUID:
    evaluation = Evaluation(
        id=uuid.uuid4(),
        job_id=job.id,
        submission_id=job.submission_id,
        provider=evaluator.provider,
        model_id=evaluator.settings.model_id,
        prompt_version=job.prompt_version,
        rubric_id=job.rubric_id,
        input_package_hash=job.input_package_hash,
    )
    db.add(evaluation)
    db.flush()
    return evaluation.id


async def _run_one(
    evaluator: BaseEvaluator,
    package: EvaluationInputPackage,
    evaluation_id: uuid.UUID,
    expected_provider: AIProvider,
) -> None:
    """One evaluator from start to stored result. A crash here must not stop the other one."""
    try:
        with write_session() as db:
            evaluation = db.get_one(Evaluation, evaluation_id)
            evaluation.status = EvaluationStatus.RUNNING
            evaluation.started_at = utc_now()
            db.commit()
        result = await evaluator.evaluate(package)
        outcome = output_validator.validate(result, package, expected_provider) if result.ok else None
        _save_result(evaluation_id, package, result, outcome)
    except Exception:
        logger.exception("Evaluation %s stopped unexpectedly", evaluation_id)
        with write_session() as db:
            _mark_interrupted(db, db.get_one(Evaluation, evaluation_id))
            db.commit()


def _save_result(
    evaluation_id: uuid.UUID,
    package: EvaluationInputPackage,
    result: ProviderResult,
    outcome: ValidationOutcome | None,
) -> None:
    with write_session() as db:
        evaluation = db.get_one(Evaluation, evaluation_id)
        evaluation.raw_response = result.raw_response  # kept even when the output is invalid
        evaluation.error_code = result.error_code
        evaluation.error_message = result.error_message
        evaluation.retry_count = result.retry_count
        evaluation.input_tokens = result.input_tokens
        evaluation.output_tokens = result.output_tokens
        evaluation.latency_ms = result.latency_ms
        evaluation.completed_at = utc_now()
        if outcome is None:
            evaluation.status = EvaluationStatus.FAILED
        else:
            evaluation.status = (
                EvaluationStatus.VALID if outcome.valid else EvaluationStatus.VALIDATION_FAILED
            )
            evaluation.validation_errors = outcome.errors
            evaluation.calculated_total = outcome.calculated_total
            _save_output(db, evaluation, package, outcome)
        db.flush()
        audit_service.record(
            db, "EVALUATION_COMPLETED", "evaluation", evaluation.id,
            hackathon_id=evaluation.job.submission.hackathon_id,
            details={
                "submission_id": str(evaluation.submission_id),
                "provider": evaluation.provider.value,
                "model_id": evaluation.model_id,
                "status": evaluation.status.value,
                "calculated_total": str(evaluation.calculated_total),
                "error_code": evaluation.error_code,
                "validation_error_codes": sorted({error["code"] for error in evaluation.validation_errors}),
                "retry_count": evaluation.retry_count,
            },
        )
        db.commit()


def _save_output(
    db: Session, evaluation: Evaluation, package: EvaluationInputPackage, outcome: ValidationOutcome
) -> None:
    """Store the readable parts. Invalid outputs are stored too, so the human can see them."""
    if outcome.output is None:
        return
    evaluation.reported_total = _storable_total(outcome.output.total_score)
    evaluation.strengths = outcome.output.strengths
    evaluation.weaknesses = outcome.output.weaknesses
    evaluation.recommendations = outcome.output.recommendations
    evaluation.limitations = outcome.output.limitations + ([TRUNCATION_NOTE] if package.truncated else [])
    for criterion in outcome.criteria:
        score_row = CriterionScore(
            evaluation_id=evaluation.id,
            criterion_id=criterion.criterion_id,
            score=criterion.score,
            max_score=criterion.max_score,
            feedback=criterion.feedback,
            evidence=[
                EvidenceReference(
                    position=position,
                    claimed_source_file=check.evidence.source_file,
                    file_id=check.file_id,
                    location_number=check.evidence.location,
                    excerpt=check.evidence.excerpt,
                    is_verified=check.is_verified,
                    match_ratio=check.match_ratio,
                    matched_segment_id=check.matched_segment_id,
                )
                for position, check in enumerate(criterion.evidence, start=1)
            ],
        )
        db.add(score_row)


def _storable_total(total: Decimal) -> Decimal | None:
    """The model may write any number. Strange ones stay only in raw_response."""
    if abs(total) < 10_000 and total == total.quantize(Decimal("0.01")):
        return total
    return None


# --- Interrupted jobs ------------------------------------------------------------


def _mark_interrupted(db: Session, evaluation: Evaluation) -> None:
    if evaluation.status in UNFINISHED:
        evaluation.status = EvaluationStatus.FAILED
        evaluation.error_code = "PROCESS_INTERRUPTED"
        evaluation.error_message = "The server stopped before this evaluation was finished."
        evaluation.completed_at = utc_now()
        db.flush()


def close_interrupted_job(job_id: uuid.UUID) -> None:
    """End a job that stopped half-way. It can never be auto-finalized."""
    with write_session() as db:
        job = db.get_one(EvaluationJob, job_id)
        if job.status not in (JobStatus.QUEUED, JobStatus.RUNNING):
            return
        if job.submission.status == SubmissionStatus.AWAITING_EVALUATIONS:
            # No AI call was made yet: close the job, and the organizer can start again.
            job.status = JobStatus.FAILED
            job.completed_at = utc_now()
            db.flush()
        else:
            for evaluation in job.evaluations:
                _mark_interrupted(db, evaluation)
            if job.submission.status == SubmissionStatus.EVALUATING:
                transition(
                    db, job.submission, SubmissionStatus.EVALUATING, SubmissionStatus.AWAITING_VERIFICATION
                )
            verify_and_route(db, job, interrupted=True)
        audit_service.record(
            db, "JOB_INTERRUPTED", "submission", job.submission_id,
            hackathon_id=job.submission.hackathon_id, details={"job_id": str(job.id)},
        )
        db.commit()


def recover_interrupted_jobs() -> None:
    """At server start, every unfinished job was left behind by the previous process."""
    with read_session() as db:
        unfinished = select(EvaluationJob.id).where(
            EvaluationJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING])
        )
        job_ids = list(db.scalars(unfinished))
    for job_id in job_ids:
        logger.warning("Closing evaluation job %s, interrupted by a server stop", job_id)
        close_interrupted_job(job_id)
