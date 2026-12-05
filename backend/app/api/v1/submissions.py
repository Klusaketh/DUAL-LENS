import uuid

from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import Db, Paging
from app.models import Hackathon, HackathonEvaluator, Submission, SubmissionFile, TeamMember
from app.models.enums import SubmissionStatus, UserRole
from app.schemas.common import Page
from app.schemas.submissions import FileOut, SubmissionCreate, SubmissionFields, SubmissionOut
from app.security.permissions import (
    CurrentUser,
    StudentUser,
    get_team_submission,
    get_visible_hackathon,
    get_visible_submission,
)
from app.services import file_storage, submission_service
from app.utils.errors import NotFoundError

router = APIRouter(prefix="/submissions", tags=["Submissions"])


def submission_out(submission: Submission) -> SubmissionOut:
    return SubmissionOut(
        id=submission.id,
        hackathon_id=submission.hackathon_id,
        hackathon_title=submission.hackathon.title,
        team_id=submission.team_id,
        team_name=submission.team.name,
        project_title=submission.project_title,
        project_description=submission.project_description,
        github_url=submission.github_url,
        demo_url=submission.demo_url,
        additional_info=submission.additional_info,
        status=submission.status,
        submitted_at=submission.submitted_at,
        results_released=submission.hackathon.results_released_at is not None,
        files=[FileOut.model_validate(file) for file in submission.active_files],
    )


@router.post("", status_code=201)
def create_submission(data: SubmissionCreate, user: StudentUser, db: Db) -> SubmissionOut:
    hackathon = get_visible_hackathon(db, user, data.hackathon_id)
    return submission_out(submission_service.create_submission(db, user, hackathon, data))


@router.get("")
def list_submissions(
    user: CurrentUser, db: Db, paging: Paging,
    hackathon_id: uuid.UUID | None = None, status: SubmissionStatus | None = None,
) -> Page[SubmissionOut]:
    query = select(Submission).order_by(Submission.created_at)
    if user.role == UserRole.STUDENT:
        own_teams = select(TeamMember.team_id).where(TeamMember.user_id == user.id)
        query = query.where(Submission.team_id.in_(own_teams))
    elif user.role == UserRole.ORGANIZER:
        own_hackathons = select(Hackathon.id).where(Hackathon.created_by == user.id)
        query = query.where(Submission.hackathon_id.in_(own_hackathons))
    elif user.role == UserRole.EVALUATOR:
        assigned = select(HackathonEvaluator.hackathon_id).where(HackathonEvaluator.user_id == user.id)
        query = query.where(Submission.hackathon_id.in_(assigned))
    if hackathon_id:
        query = query.where(Submission.hackathon_id == hackathon_id)
    if status:
        query = query.where(Submission.status == status)
    submissions, next_cursor = paging.fetch(db, query)
    return Page(items=[submission_out(item) for item in submissions], next_cursor=next_cursor)


@router.get("/{submission_id}")
def get_submission(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> SubmissionOut:
    return submission_out(get_visible_submission(db, user, submission_id))


@router.patch("/{submission_id}")
def update_submission(submission_id: uuid.UUID, data: SubmissionFields, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.update_submission(db, user, submission, data))


@router.post("/{submission_id}/files", status_code=201, response_model=FileOut)
def upload_file(submission_id: uuid.UUID, file: UploadFile, user: StudentUser, db: Db) -> SubmissionFile:
    return submission_service.upload_file(db, user, submission_id, file.filename, file.file)


@router.get("/{submission_id}/files/{file_id}/download")
def download_file(submission_id: uuid.UUID, file_id: uuid.UUID, user: CurrentUser, db: Db) -> FileResponse:
    submission = get_visible_submission(db, user, submission_id)
    file = next((item for item in submission.active_files if item.id == file_id), None)
    if file is None:
        raise NotFoundError("File not found.")
    # "attachment": the browser saves the file and never opens it inside our site.
    return FileResponse(
        file_storage.local_path(file.storage_path),
        media_type=file.detected_mime_type,
        filename=file.original_filename,
        content_disposition_type="attachment",
    )


@router.delete("/{submission_id}/files/{file_id}", status_code=204)
def remove_file(submission_id: uuid.UUID, file_id: uuid.UUID, user: StudentUser, db: Db) -> None:
    submission_service.remove_file(db, user, get_team_submission(db, user, submission_id), file_id)


@router.post("/{submission_id}/submit")
def submit(submission_id: uuid.UUID, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.submit(db, user, submission))


@router.post("/{submission_id}/reopen")
def reopen(submission_id: uuid.UUID, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.reopen(db, user, submission))
