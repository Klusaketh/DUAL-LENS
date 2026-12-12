import uuid

from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Db
from app.api.v1.submissions import submission_out
from app.models import Hackathon, ManualReview, Rubric, User
from app.models.enums import UserRole
from app.schemas.evaluations import HackathonReport, SimilarityReport, StudentReport, SubmissionReport
from app.schemas.hackathons import RubricOut
from app.security.permissions import CurrentUser, get_owned_hackathon, get_visible_hackathon, get_visible_submission
from app.services import report_service, similarity_service
from app.services.evaluation_views import (
    advisory_evaluation,
    evaluation_out,
    evaluation_pair,
    final_result_out,
    latest_job,
    verification_out,
)
from app.utils.errors import PermissionDeniedError

router = APIRouter(prefix="/reports", tags=["Reports"])


def _get_reportable_hackathon(db: Session, user: User, hackathon_id: uuid.UUID) -> Hackathon:
    if user.role == UserRole.ADMIN:
        return get_visible_hackathon(db, user, hackathon_id)
    if user.role != UserRole.ORGANIZER:
        raise PermissionDeniedError("Your role is not allowed to do this.")
    return get_owned_hackathon(db, user, hackathon_id)


@router.get("/hackathons/{hackathon_id}")
def hackathon_report(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> HackathonReport:
    return report_service.hackathon_report(db, _get_reportable_hackathon(db, user, hackathon_id))


@router.get("/hackathons/{hackathon_id}/export.csv")
def export_csv(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    hackathon = _get_reportable_hackathon(db, user, hackathon_id)
    return Response(
        report_service.hackathon_csv(db, hackathon),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="hackathon-{hackathon.id}.csv"'},
    )


@router.get("/hackathons/{hackathon_id}/similarity")
def similarity(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> SimilarityReport:
    """Similar documents and code inside one hackathon (OD-37). Never shown to judges or students."""
    hackathon = _get_reportable_hackathon(db, user, hackathon_id)
    return SimilarityReport.model_validate(similarity_service.similarity_report(db, hackathon))


@router.get("/submissions/{submission_id}")
def submission_report(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> SubmissionReport | StudentReport:
    """Students get the short released version, everyone else the full internal report."""
    submission = get_visible_submission(db, user, submission_id)
    if user.role == UserRole.STUDENT:
        return report_service.student_report(db, submission)

    job = latest_job(db, submission)
    evaluation_a, evaluation_b = evaluation_pair(job)
    rubric = db.get(Rubric, submission.rubric_id) if submission.rubric_id else None
    review = db.scalar(select(ManualReview).where(ManualReview.submission_id == submission.id))
    reviewer = db.get(User, review.reviewer_id) if review and review.reviewer_id else None
    return SubmissionReport(
        submission=submission_out(submission, user),
        rubric=RubricOut.model_validate(rubric) if rubric else None,
        evaluation_a=evaluation_out(evaluation_a),
        evaluation_b=evaluation_out(evaluation_b),
        evaluation_c=evaluation_out(advisory_evaluation(job)),
        verification=verification_out(db, submission),
        final_result=final_result_out(db, submission),
        final_criteria=report_service.final_criteria(db, submission),
        reviewer_name=reviewer.full_name if reviewer else None,
        justification=review.justification if review else None,
    )
