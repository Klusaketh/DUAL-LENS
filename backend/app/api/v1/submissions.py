import uuid

from fastapi import APIRouter, BackgroundTasks, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import Db, Paging
from app.models import (
    Hackathon,
    HackathonEvaluator,
    RepositoryFile,
    RepositorySnapshot,
    Submission,
    SubmissionFile,
    TeamMember,
    User,
)
from app.models.enums import SubmissionStatus, UserRole, repository_blocks_auto_finalization
from app.schemas.common import Page
from app.schemas.submissions import (
    FileOut,
    RepositoryFileContent,
    RepositoryFileOut,
    RepositorySnapshotOut,
    SubmissionCreate,
    SubmissionFields,
    SubmissionOut,
)
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    StudentUser,
    get_internal_submission,
    get_owned_submission,
    get_team_submission,
    get_visible_hackathon,
    get_visible_submission,
)
from app.services import file_storage, repository_service, submission_service
from app.services.evaluation_views import latest_job
from app.utils.errors import NotFoundError

router = APIRouter(prefix="/submissions", tags=["Submissions"])


def submission_out(submission: Submission, viewer: User) -> SubmissionOut:
    """Judges see an anonymous code instead of the team name (blind evaluation, OD-30)."""
    hide_identity = viewer.role == UserRole.EVALUATOR
    return SubmissionOut(
        id=submission.id,
        hackathon_id=submission.hackathon_id,
        hackathon_title=submission.hackathon.title,
        team_id=submission.team_id,
        team_name=submission.anonymous_code if hide_identity else submission.team.name,
        anonymous_code=submission.anonymous_code,
        identity_hidden=hide_identity,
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
    return submission_out(submission_service.create_submission(db, user, hackathon, data), user)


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
    return Page(items=[submission_out(item, user) for item in submissions], next_cursor=next_cursor)


@router.get("/{submission_id}")
def get_submission(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> SubmissionOut:
    return submission_out(get_visible_submission(db, user, submission_id), user)


@router.patch("/{submission_id}")
def update_submission(submission_id: uuid.UUID, data: SubmissionFields, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.update_submission(db, user, submission, data), user)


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
def submit(submission_id: uuid.UUID, user: StudentUser, db: Db, background: BackgroundTasks) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    response = submission_out(submission_service.submit(db, user, submission), user)
    db.close()  # free the database before the background capture starts
    if response.github_url or response.demo_url:
        # Read the repository at its newest commit and check the demo link (OD-28).
        background.add_task(repository_service.capture_for_submission, submission.id, user.id)
    return response


# --- Repository snapshot (internal: organizer, assigned judge, admin) ----------------


def _snapshot_out(snapshot: RepositorySnapshot) -> RepositorySnapshotOut:
    return RepositorySnapshotOut(
        **{name: getattr(snapshot, name) for name in (
            "id", "source_url", "owner", "name", "default_branch", "commit_sha", "detail", "files_total",
            "files_read", "bytes_read", "truncated", "languages", "demo_check", "is_demo_fixture", "captured_at",
        )},
        status=snapshot.status.value,
        blocks_auto_finalization=bool(snapshot.source_url)
        and repository_blocks_auto_finalization(snapshot.status.value),
        files=[RepositoryFileOut.model_validate(file) for file in snapshot.files],
    )


@router.get("/{submission_id}/repository")
def get_repository(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> RepositorySnapshotOut | None:
    """The snapshot used for evaluation if there is one, otherwise the newest. None: never read."""
    submission = get_internal_submission(db, user, submission_id)
    job = latest_job(db, submission)
    snapshot = None
    if job and job.repository_snapshot_id:
        snapshot = db.get(RepositorySnapshot, job.repository_snapshot_id)
    snapshot = snapshot or repository_service.latest_snapshot(db, submission.id)
    return _snapshot_out(snapshot) if snapshot else None


@router.get("/{submission_id}/repository/files/{file_id}")
def get_repository_file(
    submission_id: uuid.UUID, file_id: uuid.UUID, user: CurrentUser, db: Db
) -> RepositoryFileContent:
    submission = get_internal_submission(db, user, submission_id)
    file = db.get(RepositoryFile, file_id)
    snapshot = db.get(RepositorySnapshot, file.snapshot_id) if file else None
    if file is None or snapshot is None or snapshot.submission_id != submission.id:
        raise NotFoundError("File not found.")
    return RepositoryFileContent.model_validate(file)


@router.post("/{submission_id}/repository/capture", status_code=202)
def capture_repository(
    submission_id: uuid.UUID, user: OrganizerUser, db: Db, background: BackgroundTasks
) -> SubmissionOut:
    """Read the repository again, e.g. after GitHub was unreachable. Only before evaluation."""
    submission = get_owned_submission(db, user, submission_id)
    repository_service.ensure_can_recapture(db, submission)
    response = submission_out(submission, user)
    db.close()
    background.add_task(repository_service.capture_for_submission, submission.id, user.id)
    return response


@router.post("/{submission_id}/reopen")
def reopen(submission_id: uuid.UUID, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.reopen(db, user, submission), user)
