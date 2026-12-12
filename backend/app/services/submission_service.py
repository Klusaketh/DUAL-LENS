"""Submissions of teams: create, edit, upload files, submit."""

import uuid
from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DocumentSegment, EvaluationJob, Hackathon, Submission, SubmissionFile, TeamMember, User
from app.models.enums import ExtractionStatus, SubmissionStatus
from app.schemas.submissions import SubmissionCreate, SubmissionFields
from app.security.permissions import get_team_submission
from app.services import audit_service, document_processor, file_storage
from app.services.hackathon_service import ensure_submissions_open
from app.services.state_machine import transition
from app.utils.errors import ConflictError, FileTooLargeError, InvalidStateError, NotFoundError
from app.utils.filenames import make_unique, sanitise_filename
from app.utils.hashing import sha256_bytes
from app.utils.time import utc_now


def has_usable_text(submission: Submission) -> bool:
    return any(file.extraction_status == ExtractionStatus.EXTRACTED for file in submission.active_files)


def _ensure_editable(submission: Submission) -> None:
    ensure_submissions_open(submission.hackathon)
    if submission.status != SubmissionStatus.DRAFT:
        raise InvalidStateError(
            "Only a draft can be changed. Reopen the submission first.",
            {"current_status": submission.status.value},
        )


def _audit(db: Session, action: str, submission: Submission, actor: User, **details: object) -> None:
    audit_service.record(
        db, action, "submission", submission.id,
        actor=actor, hackathon_id=submission.hackathon_id, details=details,
    )


def create_submission(db: Session, student: User, hackathon: Hackathon, data: SubmissionCreate) -> Submission:
    ensure_submissions_open(hackathon)
    membership = db.scalar(
        select(TeamMember).where(TeamMember.hackathon_id == hackathon.id, TeamMember.user_id == student.id)
    )
    if membership is None:
        raise InvalidStateError("Create or join a team for this hackathon first.")
    if db.scalar(select(Submission).where(Submission.team_id == membership.team_id)):
        raise ConflictError("Your team already has a submission for this hackathon.")
    submission = Submission(
        id=uuid.uuid4(), team_id=membership.team_id,
        anonymous_code=_next_anonymous_code(db, hackathon), **data.model_dump(),
    )
    db.add(submission)
    db.flush()
    _audit(db, "SUBMISSION_CREATED", submission, student, project_title=submission.project_title)
    db.commit()
    return submission


def _next_anonymous_code(db: Session, hackathon: Hackathon) -> str:
    """DL-01, DL-02, ... in the order the teams started their submissions."""
    count = db.scalar(select(func.count()).select_from(Submission).where(Submission.hackathon_id == hackathon.id))
    return f"DL-{(count or 0) + 1:02d}"


def update_submission(db: Session, student: User, submission: Submission, data: SubmissionFields) -> Submission:
    _ensure_editable(submission)
    for name, value in data.model_dump().items():
        setattr(submission, name, value)
    db.flush()
    _audit(db, "SUBMISSION_UPDATED", submission, student)
    db.commit()
    return submission


def upload_file(
    db: Session, student: User, submission_id: uuid.UUID, filename: str | None, stream: BinaryIO
) -> SubmissionFile:
    settings = get_settings()
    submission = get_team_submission(db, student, submission_id)
    _check_upload_allowed(submission)
    db.commit()  # release the database while the file is being read

    content = stream.read(settings.max_file_bytes + 1)
    if len(content) > settings.max_file_bytes:
        limit_mb = settings.max_file_bytes // (1024 * 1024)
        raise FileTooLargeError(f"The file is larger than {limit_mb} MB.")
    document_type = document_processor.detect_type(content)
    extraction = document_processor.extract(content, document_type)

    # Check again: something may have changed while we were reading.
    db.expire_all()
    submission = get_team_submission(db, student, submission_id)
    _check_upload_allowed(submission)

    file_id = uuid.uuid4()
    names_in_use = {file.original_filename for file in submission.active_files}
    record = SubmissionFile(
        id=file_id,
        submission_id=submission.id,
        storage_path=file_storage.build_path(
            submission.hackathon_id, submission.id, file_id, document_type.extension
        ),
        original_filename=make_unique(sanitise_filename(filename), names_in_use),
        detected_mime_type=document_type.mime_type,
        size_bytes=len(content),
        sha256=sha256_bytes(content),
        extraction_status=extraction.status,
        extraction_error=extraction.error,
        page_count=extraction.page_count,
        uploaded_by=student.id,
        segments=[
            DocumentSegment(
                segment_type=segment.segment_type, segment_number=segment.number,
                position=position, content=segment.text,
            )
            for position, segment in enumerate(extraction.segments, start=1)
        ],
    )
    file_storage.save(record.storage_path, content)
    try:
        submission.files.append(record)
        db.flush()
        _audit(
            db, "FILE_UPLOADED", submission, student, file_id=str(record.id), sha256=record.sha256,
            size_bytes=record.size_bytes, extraction_status=record.extraction_status.value,
        )
        db.commit()
    except Exception:
        file_storage.delete(record.storage_path)  # no stored file without a database row
        raise
    return record


def _check_upload_allowed(submission: Submission) -> None:
    _ensure_editable(submission)
    limit = get_settings().max_files_per_submission
    if len(submission.active_files) >= limit:
        raise InvalidStateError(f"A submission can have at most {limit} files.")


def remove_file(db: Session, student: User, submission: Submission, file_id: uuid.UUID) -> None:
    """The file is only marked inactive, so the audit trail stays complete."""
    _ensure_editable(submission)
    file = next((item for item in submission.active_files if item.id == file_id), None)
    if file is None:
        raise NotFoundError("File not found.")
    file.is_active = False
    db.flush()
    _audit(db, "FILE_REMOVED", submission, student, file_id=str(file_id))
    db.commit()


def submit(db: Session, student: User, submission: Submission) -> Submission:
    _ensure_editable(submission)
    if not has_usable_text(submission):
        raise InvalidStateError(
            "Upload at least one document with readable text before submitting.",
            {"reason": "NO_USABLE_CONTENT"},
        )
    submission.submitted_by = student.id
    submission.submitted_at = utc_now()
    db.flush()
    transition(db, submission, SubmissionStatus.DRAFT, SubmissionStatus.AWAITING_EVALUATIONS)
    _audit(db, "SUBMISSION_SUBMITTED", submission, student)
    db.commit()
    return submission


def reopen(db: Session, student: User, submission: Submission) -> Submission:
    """Back to draft for changes, until the deadline and before any evaluation (OD-17)."""
    ensure_submissions_open(submission.hackathon)
    if db.scalar(select(EvaluationJob).where(EvaluationJob.submission_id == submission.id)):
        raise InvalidStateError("Evaluation has already started.")
    transition(db, submission, SubmissionStatus.AWAITING_EVALUATIONS, SubmissionStatus.DRAFT)
    submission.submitted_at = None
    submission.submitted_by = None
    db.flush()
    _audit(db, "SUBMISSION_REOPENED", submission, student)
    db.commit()
    return submission
