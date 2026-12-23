"""Starting evaluations (called by the organizer)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import EvaluationJob, Hackathon, ManualReview, Rubric, Submission, User
from app.models.enums import HackathonStatus, JobStatus, RubricStatus, SubmissionStatus
from app.services import audit_service
from app.services.hackathon_service import submissions_open
from app.services.package_builder import build_package, find_injection
from app.services.state_machine import transition
from app.services.submission_service import has_usable_text
from app.utils.errors import ConflictError, InvalidStateError, RubricNotApprovedError


def _ensure_can_evaluate(db: Session, hackathon: Hackathon) -> Rubric:
    if hackathon.status in (HackathonStatus.DRAFT, HackathonStatus.COMPLETED) or submissions_open(hackathon):
        raise InvalidStateError(
            "Evaluation can start after the deadline, or after you close the submissions.",
            {"current_status": hackathon.status.value},
        )
    rubric = db.get(Rubric, hackathon.active_rubric_id) if hackathon.active_rubric_id else None
    if rubric is None or rubric.status != RubricStatus.APPROVED:
        raise RubricNotApprovedError("Approve a rubric before starting the evaluation.")
    settings = get_settings()
    missing = [name for name in ("openai", "anthropic") if not settings.provider_is_configured(name)]
    if missing:
        raise InvalidStateError("The AI providers are not configured on the server.", {"not_configured": missing})
    return rubric


def _create_job(
    db: Session, organizer: User, submission: Submission, rubric: Rubric, idempotency_key: str
) -> EvaluationJob:
    db.refresh(submission, with_for_update=True)
    if submission.status != SubmissionStatus.AWAITING_EVALUATIONS or _has_active_job(db, submission):
        raise InvalidStateError(
            "This submission is not waiting for evaluation, or its evaluation is already running.",
            {"current_status": submission.status.value},
        )
    if not has_usable_text(submission):
        raise InvalidStateError("The submission has no readable text.", {"reason": "NO_USABLE_CONTENT"})

    settings = get_settings()
    if settings.ai_mode == "real" and settings.real_job_limit is not None:
        db.get_one(Hackathon, submission.hackathon_id, with_for_update=True)
        count = db.scalar(select(func.count(EvaluationJob.id)).join(Submission)
                          .where(Submission.hackathon_id == submission.hackathon_id))
        if (count or 0) >= settings.real_job_limit:
            raise InvalidStateError("This event has reached its evaluation job limit.")
    last_attempt = db.scalar(
        select(func.max(EvaluationJob.attempt_number)).where(EvaluationJob.submission_id == submission.id)
    )
    submission.rubric_id = rubric.id  # from now on this version is fixed for the submission
    job_id = uuid.uuid4()
    package = build_package(db, submission, rubric, job_id)
    job = EvaluationJob(
        id=job_id,
        submission_id=submission.id,
        attempt_number=(last_attempt or 0) + 1,
        rubric_id=rubric.id,
        prompt_version=package.prompt_version,
        input_package_hash=package.sha256(),
        input_truncated=package.truncated,
        injection_findings=find_injection(submission),
        idempotency_key=idempotency_key,
        triggered_by=organizer.id,
    )
    db.add(job)
    db.flush()
    audit_service.record(
        db, "EVALUATION_STARTED", "submission", submission.id,
        actor=organizer, hackathon_id=submission.hackathon_id,
        details={
            "job_id": str(job.id),
            "attempt_number": job.attempt_number,
            "rubric_version": rubric.version,
            "prompt_version": job.prompt_version,
            "input_package_hash": job.input_package_hash,
            "ai_mode": get_settings().ai_mode,
        },
    )
    return job


def start_submission(
    db: Session, organizer: User, submission: Submission, key: uuid.UUID
) -> tuple[EvaluationJob, bool]:
    """Returns (job, created). The same key returns the first job instead of a new one."""
    existing = db.scalar(select(EvaluationJob).where(EvaluationJob.idempotency_key == str(key)))
    if existing:
        if existing.submission_id != submission.id:
            raise ConflictError("This Idempotency-Key was already used for another submission.")
        return existing, False
    rubric = _ensure_can_evaluate(db, submission.hackathon)
    job = _create_job(db, organizer, submission, rubric, str(key))
    submission.hackathon.status = HackathonStatus.EVALUATING
    db.commit()
    return job, True


def start_hackathon(
    db: Session, organizer: User, hackathon: Hackathon, key: uuid.UUID
) -> tuple[list[uuid.UUID], int, int]:
    """Start every waiting submission. Returns (new job IDs, jobs created, submissions skipped)."""
    submissions = list(db.scalars(select(Submission).where(Submission.hackathon_id == hackathon.id)))
    repeated = db.scalar(
        select(func.count()).select_from(EvaluationJob).where(EvaluationJob.idempotency_key.startswith(f"{key}:"))
    )
    if repeated:  # the same request again: report the first result, start nothing
        return [], repeated, len(submissions) - repeated

    rubric = _ensure_can_evaluate(db, hackathon)
    new_jobs: list[uuid.UUID] = []
    for submission in submissions:
        if submission.status == SubmissionStatus.DRAFT:
            _fail_unsubmitted(db, organizer, submission)
        elif submission.status == SubmissionStatus.AWAITING_EVALUATIONS and not _has_active_job(db, submission):
            new_jobs.append(_create_job(db, organizer, submission, rubric, f"{key}:{submission.id}").id)
    hackathon.status = HackathonStatus.EVALUATING
    db.commit()
    return new_jobs, len(new_jobs), len(submissions) - len(new_jobs)


def _has_active_job(db: Session, submission: Submission) -> bool:
    query = select(EvaluationJob.id).where(
        EvaluationJob.submission_id == submission.id,
        EvaluationJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
    )
    return db.scalar(query) is not None


def _fail_unsubmitted(db: Session, organizer: User, submission: Submission) -> None:
    """Drafts left after the deadline get no AI call and no marks (OD-12)."""
    reason = "NOT_SUBMITTED" if has_usable_text(submission) else "NO_USABLE_CONTENT"
    transition(db, submission, SubmissionStatus.DRAFT, SubmissionStatus.FAILED)
    audit_service.record(
        db, "SUBMISSION_FAILED", "submission", submission.id,
        actor=organizer, hackathon_id=submission.hackathon_id, details={"reason": reason},
    )


def send_to_review(db: Session, organizer: User, submission: Submission) -> Submission:
    """The organizer gives a failed submission to a human (OD-12)."""
    hackathon = submission.hackathon
    if hackathon.status != HackathonStatus.EVALUATING:
        raise InvalidStateError("This is possible only while the hackathon is being evaluated.")
    transition(db, submission, SubmissionStatus.FAILED, SubmissionStatus.MANUAL_REVIEW_REQUIRED)
    submission.rubric_id = submission.rubric_id or hackathon.active_rubric_id
    db.add(ManualReview(submission_id=submission.id))
    db.flush()
    audit_service.record(
        db, "SENT_TO_MANUAL_REVIEW", "submission", submission.id, actor=organizer, hackathon_id=hackathon.id
    )
    db.commit()
    return submission
