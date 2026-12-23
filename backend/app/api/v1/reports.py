import uuid

from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Db
from app.api.v1.submissions import submission_out
from app.models.workspace import Certificate, Workspace, WorkspaceEvent
from app.models import FinalResult, Hackathon, ManualReview, Rubric, User
from app.models.enums import UserRole
from app.schemas.evaluations import HackathonReport, StudentReport, SubmissionReport
from app.schemas.hackathons import RubricOut
from app.security.permissions import CurrentUser, StudentUser, get_team_submission, get_owned_hackathon, get_visible_hackathon, get_visible_submission
from app.services import report_service
from app.services.evaluation_views import (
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


@router.get("/submissions/{submission_id}")
def submission_report(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> SubmissionReport | StudentReport:
    """Students get the short released version, everyone else the full internal report."""
    submission = get_visible_submission(db, user, submission_id)
    if user.role == UserRole.STUDENT:
        return report_service.student_report(db, submission)

    evaluation_a, evaluation_b = evaluation_pair(latest_job(db, submission))
    rubric = db.get(Rubric, submission.rubric_id) if submission.rubric_id else None
    review = db.scalar(select(ManualReview).where(ManualReview.submission_id == submission.id))
    reviewer = db.get(User, review.reviewer_id) if review and review.reviewer_id else None
    return SubmissionReport(
        submission=submission_out(submission, user.role.value == "evaluator"),
        rubric=RubricOut.model_validate(rubric) if rubric else None,
        evaluation_a=evaluation_out(evaluation_a),
        evaluation_b=evaluation_out(evaluation_b),
        verification=verification_out(db, submission),
        final_result=final_result_out(db, submission),
        final_criteria=report_service.final_criteria(db, submission),
        reviewer_name=reviewer.full_name if reviewer else None,
        justification=review.justification if review else None,
    )


@router.get("/hackathons/{hackathon_id}/metrics")
def metrics(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    return report_service.event_metrics(db, _get_reportable_hackathon(db, user, hackathon_id))


@router.get("/hackathons/{hackathon_id}/similarity")
def similarity(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> list[dict]:
    from app.services.similarity import compare_event
    return compare_event(db, _get_reportable_hackathon(db, user, hackathon_id))


@router.post("/submissions/{submission_id}/certificate")
def issue_certificate(submission_id: uuid.UUID, user: StudentUser, db: Db) -> dict:
    from app.services import audit_service
    from app.utils.errors import InvalidStateError

    submission = get_team_submission(db, user, submission_id)
    event = submission.hackathon
    if not event.results_released_at or not db.scalar(
        select(FinalResult.id).where(FinalResult.submission_id == submission_id)
    ):
        raise InvalidStateError("Certificates require a released final result.")
    existing = db.scalar(select(Certificate).where(
        Certificate.submission_id == submission_id, Certificate.user_id == user.id))
    if existing:
        return {"id": existing.id}
    organization = db.scalar(select(Workspace.name).join(WorkspaceEvent)
                             .where(WorkspaceEvent.hackathon_id == event.id))
    certificate = Certificate(user_id=user.id, submission_id=submission_id, recipient=user.full_name,
                              event=event.title, organization=organization)
    db.add(certificate)
    db.flush()
    audit_service.record(db, "CERTIFICATE_ISSUED", "submission", submission_id, actor=user, hackathon_id=event.id)
    db.commit()
    return {"id": certificate.id}


@router.get("/certificates/{certificate_id}")
def verify_certificate(certificate_id: uuid.UUID, db: Db, response: Response) -> dict:
    from app.utils.errors import NotFoundError

    response.headers["Cache-Control"] = "no-store"
    certificate = db.get(Certificate, certificate_id)
    if not certificate:
        raise NotFoundError("Certificate not found.")
    return {"recipient": certificate.recipient, "event": certificate.event,
            "organization": certificate.organization, "issued": certificate.created_at}
