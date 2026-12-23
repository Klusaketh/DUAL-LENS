import uuid
from typing import Annotated

from fastapi import APIRouter, Form, Response, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy import select

from app.api.deps import Db, Paging
from app.models import Hackathon, HackathonEvaluator, Submission, SubmissionFile, TeamMember
from app.models.enums import FileCategory, SubmissionStatus, UserRole
from app.schemas.common import Page
from app.schemas.submissions import (
    AppealMessage, FileCategoryIn,
    FileOut,
    HistoryEntryOut,
    SubmissionCreate,
    SubmissionFields,
    SubmissionOut,
)
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    get_owned_submission,
    StudentUser,
    get_team_submission,
    get_visible_hackathon,
    get_visible_submission,
)
from app.services import file_storage, submission_service
from app.utils.errors import NotFoundError

router = APIRouter(prefix="/submissions", tags=["Submissions"])


def submission_out(submission: Submission, blind: bool = False) -> SubmissionOut:
    from app.services.retrieval import mask_for

    result = SubmissionOut(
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
        problem_statement=submission.problem_statement,
        proposed_solution=submission.proposed_solution,
        tech_stack=submission.tech_stack,
        status=submission.status,
        submitted_at=submission.submitted_at,
        results_released=submission.hackathon.results_released_at is not None,
        files=[FileOut.model_validate(file) for file in submission.active_files],
    )
    if blind:
        mask = mask_for(submission)
        result.team_name = "DL-" + submission.id.hex[:10].upper()
        result.github_url = result.demo_url = None
        for field in ("project_title", "project_description", "problem_statement", "proposed_solution",
                      "additional_info", "tech_stack"):
            value = getattr(result, field)
            if value:
                setattr(result, field, mask(value))
        for file in result.files:
            file.original_filename = mask(file.original_filename) + ".txt"
    return result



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
    return Page(items=[submission_out(item, user.role == UserRole.EVALUATOR) for item in submissions], next_cursor=next_cursor)


@router.get("/{submission_id}")
def get_submission(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> SubmissionOut:
    return submission_out(get_visible_submission(db, user, submission_id), user.role == UserRole.EVALUATOR)


@router.patch("/{submission_id}")
def update_submission(submission_id: uuid.UUID, data: SubmissionFields, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.update_submission(db, user, submission, data))


@router.post("/{submission_id}/files", status_code=201, response_model=FileOut)
def upload_file(
    submission_id: uuid.UUID, file: UploadFile, user: StudentUser, db: Db,
    category: Annotated[FileCategory, Form()] = FileCategory.SUPPORTING,
) -> SubmissionFile:
    return submission_service.upload_file(db, user, submission_id, file.filename, file.file, category)


@router.patch("/{submission_id}/files/{file_id}", response_model=FileOut)
def change_file_category(
    submission_id: uuid.UUID, file_id: uuid.UUID, data: FileCategoryIn, user: StudentUser, db: Db
) -> SubmissionFile:
    submission = get_team_submission(db, user, submission_id)
    return submission_service.change_file_category(db, user, submission, file_id, data.category)


@router.get("/{submission_id}/history")
def team_history(submission_id: uuid.UUID, user: StudentUser, db: Db) -> list[HistoryEntryOut]:
    """What the team did with its project, newest first. Only for members of the team."""
    return submission_service.team_history(db, get_team_submission(db, user, submission_id))


@router.get("/{submission_id}/files/{file_id}/download")
def download_file(submission_id: uuid.UUID, file_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    submission = get_visible_submission(db, user, submission_id)
    file = next((item for item in submission.active_files if item.id == file_id), None)
    if file is None:
        raise NotFoundError("File not found.")
    if user.role == UserRole.EVALUATOR:
        from app.services.retrieval import mask_for
        mask = mask_for(submission)
        text = "\n\n".join(f"{s.segment_type} {s.segment_number}\n{mask(s.content)}" for s in file.segments)
        return PlainTextResponse(text or "No readable text.", headers={"Cache-Control": "no-store"})
    if file_storage.hosted():
        from urllib.parse import quote

        return Response(file_storage.download(file.storage_path), media_type=file.detected_mime_type,
                        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(file.original_filename),
                                 "Cache-Control": "no-store"})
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


@router.post("/{submission_id}/snapshot")
def capture(submission_id: uuid.UUID, user: OrganizerUser, db: Db) -> dict:
    from app.models.submission import RepositorySnapshot
    from app.services import audit_service, repository
    from app.services.hackathon_service import submissions_open
    from app.utils.errors import InvalidStateError

    item = get_owned_submission(db, user, submission_id)
    if existing := db.get(RepositorySnapshot, submission_id):
        return {"revision": existing.revision, "files": len(existing.sources), "demo": existing.demo_reachable}
    if item.status != SubmissionStatus.AWAITING_EVALUATIONS or submissions_open(item.hackathon):
        raise InvalidStateError("Capture links after submissions close and before evaluation.")
    github, demo = item.github_url, item.demo_url
    if not github and not demo:
        raise InvalidStateError("This project has no links.")
    db.commit()
    revision, sources = repository.read_repository(github) if github else (None, {})
    reachable = repository.reachable(demo) if demo else None
    db.expire_all()
    item = db.get_one(Submission, submission_id, with_for_update=True)
    if (item.status != SubmissionStatus.AWAITING_EVALUATIONS or item.hackathon.created_by != user.id
            or submissions_open(item.hackathon) or (item.github_url, item.demo_url) != (github, demo)):
        raise InvalidStateError("Submission changed during capture.")
    db.add(RepositorySnapshot(submission_id=item.id, revision=revision, sources=sources, demo_reachable=reachable))
    result = {"revision": revision, "files": len(sources), "demo": reachable}
    audit_service.record(db, "LINKS_CAPTURED", "submission", item.id, actor=user,
                         hackathon_id=item.hackathon_id, details=result)
    db.commit()
    return result


@router.get("/{submission_id}/evidence")
def evidence(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Display only redacted source text. Matching words never prove implementation."""
    import re
    from app.models.submission import RepositorySnapshot
    from app.security.permissions import get_internal_submission
    from app.services.retrieval import mask_for

    item = get_internal_submission(db, user, submission_id)
    snapshot = db.get(RepositorySnapshot, submission_id)
    mask = mask_for(item)
    files = [{"path": mask(path), "text": mask(text)} for path, text in sorted(snapshot.sources.items())] if snapshot else []
    terms = {word for file in files for word in re.findall(r"[a-z]{5,}", file["text"].lower())}
    slides = []
    for file in item.active_files:
        for segment in file.segments:
            if segment.segment_type != "slide":
                continue
            excerpt = mask(segment.content[:500])
            hits = sorted(terms.intersection(re.findall(r"[a-z]{5,}", excerpt.lower())))
            slides.append({"slide": segment.segment_number, "file": mask(file.original_filename),
                           "excerpt": excerpt, "keywords": hits[:8]})
    return {"sources": files, "slides": slides, "demo": snapshot.demo_reachable if snapshot else None}


@router.get("/{submission_id}/appeal")
def read_appeal(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    from app.models.submission import Appeal

    if user.role == UserRole.STUDENT:
        get_team_submission(db, user, submission_id)
    elif user.role == UserRole.ORGANIZER:
        get_owned_submission(db, user, submission_id)
    else:
        raise NotFoundError("Appeal unavailable.")
    appeal = db.get(Appeal, submission_id)
    return {"reason": appeal.reason, "response": appeal.response} if appeal else {}


@router.post("/{submission_id}/appeal")
def appeal_result(submission_id: uuid.UUID, data: AppealMessage, user: CurrentUser, db: Db) -> dict:
    from app.models import FinalResult
    from app.models.submission import Appeal
    from app.services import audit_service
    from app.utils.errors import InvalidStateError

    if user.role == UserRole.STUDENT:
        submission = get_team_submission(db, user, submission_id)
        if not submission.hackathon.results_released_at or not db.scalar(
            select(FinalResult.id).where(FinalResult.submission_id == submission_id)
        ):
            raise InvalidStateError("Only released results can be appealed.")
        db.add(Appeal(submission_id=submission_id, reason=data.message))
        action = "APPEAL_OPENED"
    elif user.role == UserRole.ORGANIZER:
        submission = get_owned_submission(db, user, submission_id)
        appeal = db.get(Appeal, submission_id, with_for_update=True)
        if not appeal or appeal.response:
            raise InvalidStateError("No open appeal.")
        appeal.response = data.message
        action = "APPEAL_ANSWERED"
    else:
        raise NotFoundError("Appeal unavailable.")
    db.flush()
    audit_service.record(db, action, "submission", submission_id, actor=user, hackathon_id=submission.hackathon_id)
    db.commit()
    return {"action": action}
