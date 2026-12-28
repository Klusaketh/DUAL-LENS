"""Starting evaluations (called by the organizer)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.prompts import PROMPT_VERSION
from app.config import get_settings
from app.files import release
from app.models import EvaluationJob, EvidencePackage, Hackathon, ManualReview, Rubric, Submission, User
from app.models.enums import HackathonStatus, JobStatus, RubricStatus, SubmissionStatus
from app.services import audit_service, claim_checker
from app.services.hackathon_service import submissions_open
from app.services.package_builder import build_package, find_injection
from app.services.redaction import REDACTION_VERSION, RedactionError
from app.services.state_machine import transition
from app.services.submission_service import has_usable_text
from app.utils.errors import ConflictError, InvalidStateError, RubricNotApprovedError
from app.utils.hashing import sha256_text

# Stored instead of a package hash when no package could be built. Such a job never calls an evaluator.
NO_PACKAGE_HASH = "0" * 64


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


def _prepare(db: Session, submission: Submission, rubric: Rubric) -> tuple[EvaluationJob, EvidencePackage | None]:
    """The new job and its frozen text, not saved yet. Cleaning a project takes about 0.1 seconds, so this is done before
    anything is locked. A change in between is noticed: the hash is compared again when the job begins."""
    job = EvaluationJob(id=uuid.uuid4(), submission_id=submission.id, rubric_id=rubric.id, prompt_version=PROMPT_VERSION)
    if release.has_held_file(submission):
        job.input_package_hash = NO_PACKAGE_HASH
        job.redaction_summary = {"status": "held", "version": REDACTION_VERSION}
        return job, None
    try:
        built = build_package(db, submission, rubric, job.id)
        job.injection_findings = find_injection(submission)
    except RedactionError:
        # Fail closed: the job exists, so the history is complete, but it goes straight to a judge.
        job.input_package_hash = NO_PACKAGE_HASH
        job.redaction_summary = {"status": "failed", "version": REDACTION_VERSION}
        return job, None
    job.input_package_hash = built.package.sha256()
    job.input_truncated = built.package.truncated
    job.redaction_summary = built.redaction
    return job, EvidencePackage(
        job_id=job.id, submission_id=submission.id, markdown=built.evidence.markdown,
        markdown_sha256=sha256_text(built.evidence.markdown), manifest=built.evidence.manifest,
        summary={**built.evidence.summary, "claim_positions": claim_checker.index_claims(built.package)
                 if get_settings().ai_mode == "mock" and get_settings().deployment_mode == "local" else []},
    )


def _ensure_waiting(db: Session, submission: Submission) -> None:
    if submission.status != SubmissionStatus.AWAITING_EVALUATIONS or _has_active_job(db, submission):
        raise InvalidStateError(
            "This submission is not waiting for evaluation, or its evaluation is already running.",
            {"current_status": submission.status.value},
        )
    if not has_usable_text(submission):
        raise InvalidStateError("The submission has no readable text.", {"reason": "NO_USABLE_CONTENT"})


def _create_job(
    db: Session, organizer: User, submission: Submission, rubric: Rubric, job: EvaluationJob,
    evidence: EvidencePackage | None, idempotency_key: str,
) -> EvaluationJob:
    db.refresh(submission, with_for_update=True)
    _ensure_waiting(db, submission)
    settings = get_settings()
    if settings.ai_mode == "real" and settings.real_job_limit is not None:
        db.get_one(Hackathon, submission.hackathon_id, with_for_update=True)
        count = db.scalar(select(func.count(EvaluationJob.id)).join(Submission)
                          .where(Submission.hackathon_id == submission.hackathon_id))
        if (count or 0) >= settings.real_job_limit:
            raise InvalidStateError("This event has reached its evaluation job limit.")
    from app.services.model_options import pick
    pick(db, submission.hackathon)
    last_attempt = db.scalar(
        select(func.max(EvaluationJob.attempt_number)).where(EvaluationJob.submission_id == submission.id)
    )
    submission.rubric_id = rubric.id  # from now on this version is fixed for the submission
    job.attempt_number = (last_attempt or 0) + 1
    job.idempotency_key = idempotency_key
    job.triggered_by = organizer.id
    db.add(job)
    db.flush()
    if evidence:
        db.add(evidence)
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
            "evidence": {"sha256": evidence.markdown_sha256, **{name: evidence.summary[name] for name in (
                "files", "files_read", "files_used", "characters", "truncated")}} if evidence else None,
            "ai_mode": get_settings().ai_mode,
            "redaction": job.redaction_summary,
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
    _ensure_waiting(db, submission)
    job = _create_job(db, organizer, submission, rubric, *_prepare(db, submission, rubric), str(key))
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
    waiting = [submission for submission in submissions
               if submission.status == SubmissionStatus.AWAITING_EVALUATIONS and not _has_active_job(db, submission)]
    prepared = {submission.id: _prepare(db, submission, rubric) for submission in waiting}
    new_jobs: list[uuid.UUID] = []
    for submission in submissions:  # from the first entry in the audit log until the commit, every other entry has to wait
        if submission.status == SubmissionStatus.DRAFT:
            _fail_unsubmitted(db, organizer, submission)
        elif submission.id in prepared:
            new_jobs.append(_create_job(db, organizer, submission, rubric, *prepared[submission.id], f"{key}:{submission.id}").id)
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
