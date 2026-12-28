import json
import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Form, Response, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select

from app.api.deps import Db, Paging
from app.files import release
from app.models import (
    EvaluationJob,
    EvidencePackage,
    Hackathon,
    HackathonEvaluator,
    Submission,
    SubmissionFile,
    TeamMember,
)
from app.models.enums import FileCategory, SubmissionStatus, UserRole
from app.schemas.common import Page
from app.schemas.submissions import (
    AppealMessage,
    EvidencePackageOut,
    FileCategoryIn,
    FileOut,
    HistoryEntryOut,
    SubmissionCreate,
    SubmissionFields,
    SubmissionOut,
    SubmitRequest,
)
from app.security.permissions import (
    CurrentUser,
    OrganizerUser,
    get_owned_submission,
    StudentUser,
    get_team_submission,
    get_visible_hackathon,
    get_visible_submission,
    limited_by,
)
from app.security.rate_limit import capture_limiter, export_limiter, upload_limiter
from app.security.request_limits import MAX_UPLOAD_BYTES
from app.pipeline.build import anonymous_code, processing_manifest
from app.services import audit_service, submission_service
from app.services.redaction import redactor_for
from app.utils.errors import NotFoundError

router = APIRouter(prefix="/submissions", tags=["Submissions"])


def submission_out(submission: Submission, blind: bool = False) -> SubmissionOut:
    """`blind`: for judges. Without identities, links and secrets."""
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
        mask = redactor_for(submission).for_judge
        result.team_name = anonymous_code(submission)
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


@router.post("/{submission_id}/files", status_code=201, response_model=FileOut, max_body_size=MAX_UPLOAD_BYTES,
             form_limits={"max_files": 1, "max_fields": 5, "max_part_size": 1000}, dependencies=[limited_by(upload_limiter)])
def upload_file(
    submission_id: uuid.UUID, file: UploadFile, user: StudentUser, db: Db,
    category: Annotated[FileCategory, Form()] = FileCategory.SUPPORTING,
) -> SubmissionFile:
    return submission_service.upload_file(
        db, user, submission_id, file.filename, file.content_type, file.file, category)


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


@router.get("/{submission_id}/files/{file_id}/download", dependencies=[limited_by(export_limiter)])
def download_file(submission_id: uuid.UUID, file_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    submission = get_visible_submission(db, user, submission_id)
    file = next((item for item in submission.active_files if item.id == file_id), None)
    if file is None:
        raise NotFoundError("File not found.")
    if file.purged_at:
        raise NotFoundError("This document was deleted after the retention time.")
    content = b"" if user.role == UserRole.EVALUATOR else release.content_of(file)  # judges read only the cleaned text
    if user.role != UserRole.STUDENT:  # the team reads its own document, everybody else leaves an entry
        audit_service.record_now("FILE_DOWNLOADED", "submission", submission.id, actor=user,
                                 hackathon_id=submission.hackathon_id, details={"file_id": str(file.id)})
    if user.role == UserRole.EVALUATOR and file.archive:
        mask = redactor_for(submission).for_judge
        text = "\n\n".join(f"{mask(path)}\n{mask(source)}" for path, source in sorted(file.archive.sources.items()))
        return PlainTextResponse(text or "No readable text.", headers={"Cache-Control": "no-store"})
    if user.role == UserRole.EVALUATOR:
        contents = redactor_for(submission).for_judges(segment.content for segment in file.segments)
        text = "\n\n".join(f"{segment.segment_type} {segment.segment_number}\n{content}"
                           for segment, content in zip(file.segments, contents, strict=True))
        return PlainTextResponse(text or "No readable text.", headers={"Cache-Control": "no-store"})
    # "attachment": the browser saves the file and never opens it inside our site.
    return Response(
        content, media_type=file.detected_mime_type,
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(file.original_filename)},
    )


@router.delete("/{submission_id}/files/{file_id}", status_code=204)
def remove_file(submission_id: uuid.UUID, file_id: uuid.UUID, user: StudentUser, db: Db) -> None:
    submission_service.remove_file(db, user, get_team_submission(db, user, submission_id), file_id)


@router.post("/{submission_id}/submit")
def submit(submission_id: uuid.UUID, data: SubmitRequest, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.submit(db, user, submission, data.notice_version))


@router.post("/{submission_id}/reopen")
def reopen(submission_id: uuid.UUID, user: StudentUser, db: Db) -> SubmissionOut:
    submission = get_team_submission(db, user, submission_id)
    return submission_out(submission_service.reopen(db, user, submission))


@router.post("/{submission_id}/snapshot", dependencies=[limited_by(capture_limiter)])
def capture(submission_id: uuid.UUID, user: OrganizerUser, db: Db) -> dict:
    from app.models.submission import RepositorySnapshot
    from app.services import repository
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
    copy = repository.read_repository(github) if github else repository.RepositoryCopy(None, {}, [])
    reachable = repository.reachable(demo) if demo else None
    db.expire_all()
    item = db.get_one(Submission, submission_id, with_for_update=True)
    if (item.status != SubmissionStatus.AWAITING_EVALUATIONS or item.hackathon.created_by != user.id
            or submissions_open(item.hackathon) or (item.github_url, item.demo_url) != (github, demo)):
        raise InvalidStateError("Submission changed during capture.")
    db.add(RepositorySnapshot(submission_id=item.id, revision=copy.revision, sources=copy.sources, listing=copy.listing,
                              demo_reachable=reachable))
    result = {"revision": copy.revision, "files": len(copy.sources), "demo": reachable}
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

    item = get_internal_submission(db, user, submission_id)
    snapshot = db.get(RepositorySnapshot, submission_id)
    redactor = redactor_for(item)
    mask = redactor.for_judge
    files = [{"path": mask(path), "text": mask(text)} for path, text in sorted(snapshot.sources.items())] if snapshot else []
    terms = {word for file in files for word in re.findall(r"[a-z]{5,}", file["text"].lower())}
    slides = []
    for file in item.active_files:
        contents = redactor.for_judges(segment.content for segment in file.segments)
        for segment, content in zip(file.segments, contents, strict=True):
            if segment.segment_type != "slide":
                continue
            excerpt = content[:500]  # cut after cleaning: half a secret would not be recognized
            hits = sorted(terms.intersection(re.findall(r"[a-z]{5,}", excerpt.lower())))
            slides.append({"slide": segment.segment_number, "file": mask(file.original_filename),
                           "excerpt": excerpt, "keywords": hits[:8]})
    from app.services.claim_checker import read_claims
    from app.services.evaluation_views import latest_job

    job = latest_job(db, item)
    stored = db.get(EvidencePackage, job.id) if job else None
    return {"sources": files, "slides": slides, "demo": snapshot.demo_reachable if snapshot else None,
            "claims": read_claims(stored)}


@router.get("/{submission_id}/evidence-package")
def evidence_package(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> EvidencePackageOut:
    """What both evaluators received: numbers, limitations, and what happened to every single file."""
    package, attempt = _latest_package(db, user, submission_id)
    return EvidencePackageOut(
        attempt_number=attempt, created_at=package.created_at, sha256=package.markdown_sha256,
        purged=package.purged_at is not None, summary=package.summary, files=package.manifest,
    )


@router.get("/{submission_id}/submission.md", dependencies=[limited_by(export_limiter)])
def submission_markdown(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    """The text itself, without secrets and identities, exactly as both evaluators received it."""
    package, _ = _latest_package(db, user, submission_id)
    if package.purged_at:
        raise NotFoundError("This text was deleted after the retention time.")
    audit_service.record_now("EVIDENCE_DOWNLOADED", "submission", submission_id, actor=user,
                             hackathon_id=db.get_one(Submission, submission_id).hackathon_id,
                             details={"job_id": str(package.job_id)})
    return Response(package.markdown, media_type="text/markdown; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="submission_{submission_id.hex[:10]}.md"', "Cache-Control": "no-store"})


@router.get("/{submission_id}/processing_manifest.json", dependencies=[limited_by(export_limiter)])
def manifest_file(submission_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    """Every file of the project with its status, whether the evaluators received it, the reason and the places."""
    package, _ = _latest_package(db, user, submission_id)
    if package.purged_at:
        raise NotFoundError("This list was deleted after the retention time.")
    audit_service.record_now("EVIDENCE_DOWNLOADED", "submission", submission_id, actor=user,
                             hackathon_id=db.get_one(Submission, submission_id).hackathon_id,
                             details={"job_id": str(package.job_id), "part": "manifest"})
    return Response(json.dumps(processing_manifest(package), ensure_ascii=False, indent=2), media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="processing_manifest_{submission_id.hex[:10]}.json"', "Cache-Control": "no-store"})


def _latest_package(db: Db, user: CurrentUser, submission_id: uuid.UUID) -> tuple[EvidencePackage, int]:
    from app.security.permissions import get_internal_submission

    get_internal_submission(db, user, submission_id)  # not for students
    row = db.execute(
        select(EvidencePackage, EvaluationJob.attempt_number)
        .join(EvaluationJob, EvaluationJob.id == EvidencePackage.job_id)
        .where(EvidencePackage.submission_id == submission_id)
        .order_by(EvaluationJob.attempt_number.desc()).limit(1)
    ).first()
    if row is None:
        raise NotFoundError("There is no evidence package for this project yet.")
    return row.EvidencePackage, row.attempt_number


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
