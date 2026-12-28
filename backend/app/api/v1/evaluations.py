import uuid

from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import select

from app.config import get_settings
from app.api.deps import Db, IdempotencyKey
from app.api.v1.submissions import submission_out
from app.models import EvaluationJob
from app.schemas.evaluations import (
    EvaluationOut,
    HackathonJobsOut,
    JobsOut,
    JobStartedOut,
    VerificationOut,
)
from app.schemas.submissions import SubmissionOut
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    get_internal_evaluation,
    get_internal_submission,
    get_owned_hackathon,
    get_owned_submission,
)
from app.security.rate_limit import evaluation_limiter
from app.services import audit_service, evaluation_service, evaluation_views
from app.services.evaluation_orchestrator import run_jobs
from app.utils.errors import NotFoundError

router = APIRouter(tags=["Evaluations and verification"])


@router.post("/submissions/{submission_id}/evaluate", status_code=202)
def evaluate_submission(
    submission_id: uuid.UUID, key: IdempotencyKey, user: OrganizerUser, db: Db, background: BackgroundTasks
) -> JobStartedOut:
    evaluation_limiter.check(str(user.id))
    submission = get_owned_submission(db, user, submission_id)
    job, created = evaluation_service.start_submission(db, user, submission, key)
    response = JobStartedOut(
        job_id=job.id, attempt_number=job.attempt_number, status=job.status, submission_status=submission.status
    )
    db.close()  # free the database before the background job starts
    if created and get_settings().job_mode == "inline":
        background.add_task(run_jobs, [response.job_id])
    return response


@router.post("/hackathons/{hackathon_id}/evaluate", status_code=202)
def evaluate_hackathon(
    hackathon_id: uuid.UUID, key: IdempotencyKey, user: OrganizerUser, db: Db, background: BackgroundTasks
) -> HackathonJobsOut:
    evaluation_limiter.check(str(user.id))
    hackathon = get_owned_hackathon(db, user, hackathon_id)
    new_jobs, created, skipped = evaluation_service.start_hackathon(db, user, hackathon, key)
    db.close()
    if new_jobs and get_settings().job_mode == "inline":
        background.add_task(run_jobs, new_jobs)
    return HackathonJobsOut(jobs_created=created, skipped=skipped)


@router.post("/submissions/{submission_id}/send-to-review")
def send_to_review(submission_id: uuid.UUID, user: OrganizerUser, db: Db) -> SubmissionOut:
    submission = get_owned_submission(db, user, submission_id)
    return submission_out(evaluation_service.send_to_review(db, user, submission))


@router.get("/submissions/{submission_id}/evaluations")
def list_evaluations(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> JobsOut:
    submission = get_internal_submission(db, user, submission_id)
    jobs = db.scalars(
        select(EvaluationJob)
        .where(EvaluationJob.submission_id == submission.id)
        .order_by(EvaluationJob.attempt_number)
    )
    return JobsOut(items=[evaluation_views.job_out(job) for job in jobs])


@router.get("/evaluations/{evaluation_id}")
def get_evaluation(
    evaluation_id: uuid.UUID, user: CurrentUser, db: Db, include_raw: bool = False
) -> EvaluationOut | None:
    evaluation = get_internal_evaluation(db, user, evaluation_id)
    if include_raw:  # the complete answer of an evaluator, more than the normal pages show
        audit_service.record_now("RAW_ANSWER_READ", "evaluation", evaluation.id, actor=user,
                                 hackathon_id=evaluation.job.submission.hackathon_id)
    return evaluation_views.evaluation_out(evaluation, include_raw)


@router.get("/submissions/{submission_id}/verification")
def get_verification(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> VerificationOut:
    submission = get_internal_submission(db, user, submission_id)
    verification = evaluation_views.verification_out(db, submission)
    if verification is None:
        raise NotFoundError("This submission has not been verified yet.")
    return verification
