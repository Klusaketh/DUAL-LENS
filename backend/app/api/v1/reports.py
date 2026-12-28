import uuid

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Db
from app.api.v1.submissions import submission_out
from app.models.workspace import Certificate, Workspace, WorkspaceEvent
from app.models import FinalResult, Hackathon, ManualReview, Rubric, StarterProject, User
from app.models.enums import UserRole
from app.schemas.evaluations import HackathonReport, StudentReport, StudentFeedback, SubmissionReport
from app.schemas.hackathons import RubricOut
from app.schemas.similarity import PairDetails, SimilarityReport, SimilarityReviewIn, StarterProjectIn, StarterProjectOut
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    StudentUser,
    get_owned_hackathon,
    get_team_submission,
    get_visible_hackathon,
    get_visible_submission,
    limited_by,
)
from app.security.rate_limit import capture_limiter, comparison_limiter, export_limiter, public_limiter
from app.security.refusals import client_address
from app.services import audit_service, report_service
from app.services.evaluation_views import (
    evaluation_out,
    evaluation_pair,
    final_result_out,
    latest_job,
    verification_out,
)
from app.similarity import records
from app.similarity.pair import pair_details
from app.similarity.report import as_csv, similarity_report
from app.utils.errors import PermissionDeniedError

router = APIRouter(prefix="/reports", tags=["Reports"])


def _get_reportable_hackathon(db: Session, user: User, hackathon_id: uuid.UUID) -> Hackathon:
    if user.role == UserRole.ADMIN:
        return get_visible_hackathon(db, user, hackathon_id)
    if user.role != UserRole.ORGANIZER:
        raise PermissionDeniedError("Your role is not allowed to do this.", reason="role")
    return get_owned_hackathon(db, user, hackathon_id)


@router.get("/hackathons/{hackathon_id}")
def hackathon_report(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> HackathonReport:
    return report_service.hackathon_report(db, _get_reportable_hackathon(db, user, hackathon_id))


@router.get("/hackathons/{hackathon_id}/export.csv", dependencies=[limited_by(export_limiter)])
def export_csv(hackathon_id: uuid.UUID, user: CurrentUser, db: Db,
               project: list[uuid.UUID] | None = Query(None, min_length=1, max_length=50)) -> Response:
    hackathon = _get_reportable_hackathon(db, user, hackathon_id)
    selected = set(project) if project is not None else None
    content = report_service.hackathon_csv(db, hackathon, selected)
    audit_service.record_now("RESULTS_EXPORTED", "hackathon", hackathon.id, actor=user, hackathon_id=hackathon.id,
                             details={"selected_count": len(selected)} if selected else {})
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="hackathon-{hackathon.id}.csv"'},
    )


@router.get("/submissions/{submission_id}")
def submission_report(submission_id: uuid.UUID, user: CurrentUser, db: Db, include_feedback: bool = False) -> SubmissionReport | StudentFeedback | StudentReport:
    """Students get the short released version, everyone else the full internal report."""
    submission = get_visible_submission(db, user, submission_id)
    if user.role == UserRole.STUDENT:
        return report_service.student_report(db, submission, include_feedback)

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


# --- Similar projects: the owner of the hackathon and admins read, only the owner writes. Never part of a score ---


@router.get("/hackathons/{hackathon_id}/similarity", dependencies=[limited_by(comparison_limiter)])
def similarity(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> SimilarityReport:
    return similarity_report(db, _get_reportable_hackathon(db, user, hackathon_id))


@router.get("/hackathons/{hackathon_id}/similarity.csv", dependencies=[limited_by(comparison_limiter)])
def similarity_csv(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    hackathon = _get_reportable_hackathon(db, user, hackathon_id)
    content = as_csv(similarity_report(db, hackathon))
    audit_service.record_now("SIMILARITY_EXPORTED", "hackathon", hackathon.id, actor=user, hackathon_id=hackathon.id)
    return Response(content, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="similarity-{hackathon.id}.csv"'})


@router.get("/hackathons/{hackathon_id}/similarity/{first_id}/{second_id}", dependencies=[limited_by(comparison_limiter)])
def similarity_of_two(
    hackathon_id: uuid.UUID, first_id: uuid.UUID, second_id: uuid.UUID, user: CurrentUser, db: Db
) -> PairDetails:
    """The equal passages and the equal code of two projects, without secrets."""
    hackathon = _get_reportable_hackathon(db, user, hackathon_id)
    details = pair_details(db, hackathon, first_id, second_id)
    audit_service.record_now("PROJECTS_COMPARED", "hackathon", hackathon.id, actor=user, hackathon_id=hackathon.id,
                             details={"projects": [str(details.pair.first.id), str(details.pair.second.id)]})
    return details


@router.put("/hackathons/{hackathon_id}/similarity/{first_id}/{second_id}/review", status_code=204)
def review_similarity(
    hackathon_id: uuid.UUID, first_id: uuid.UUID, second_id: uuid.UUID, data: SimilarityReviewIn, user: OrganizerUser, db: Db
) -> None:
    records.save_review(db, user, get_owned_hackathon(db, user, hackathon_id), first_id, second_id, data)


@router.get("/hackathons/{hackathon_id}/starter-project")
def starter_project(hackathon_id: uuid.UUID, user: CurrentUser, db: Db) -> StarterProjectOut | None:
    return _starter_out(db.get(StarterProject, _get_reportable_hackathon(db, user, hackathon_id).id))


@router.put("/hackathons/{hackathon_id}/starter-project", dependencies=[limited_by(capture_limiter)])
def set_starter_project(hackathon_id: uuid.UUID, data: StarterProjectIn, user: OrganizerUser, db: Db) -> StarterProjectOut | None:
    return _starter_out(records.set_starter_project(db, user, get_owned_hackathon(db, user, hackathon_id), data.url))


@router.delete("/hackathons/{hackathon_id}/starter-project", status_code=204)
def remove_starter_project(hackathon_id: uuid.UUID, user: OrganizerUser, db: Db) -> None:
    records.remove_starter_project(db, user, get_owned_hackathon(db, user, hackathon_id))


def _starter_out(starter: StarterProject | None) -> StarterProjectOut | None:
    return StarterProjectOut(url=starter.url, revision=starter.revision, files=len(starter.sources),
                             created_at=starter.created_at) if starter else None


@router.post("/submissions/{submission_id}/certificate")
def issue_certificate(submission_id: uuid.UUID, user: StudentUser, db: Db) -> dict:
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
def verify_certificate(certificate_id: uuid.UUID, db: Db, request: Request) -> dict:
    """Public on purpose: whoever has the certificate can check it. Never scores or contact details."""
    from app.utils.errors import NotFoundError

    public_limiter.check(client_address(request))
    certificate = db.get(Certificate, certificate_id)
    if not certificate:
        raise NotFoundError("Certificate not found.")
    return {"recipient": certificate.recipient, "event": certificate.event,
            "organization": certificate.organization, "issued": certificate.created_at}
