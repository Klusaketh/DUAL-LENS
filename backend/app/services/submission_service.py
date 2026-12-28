"""Submissions of teams: create, edit, upload files, submit."""

import logging
import uuid
from typing import BinaryIO

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.files import cleanup, intake, policy
from app.models import (
    ArchiveContent,
    AuditLog,
    DocumentSegment,
    EvaluationJob,
    Hackathon,
    RepositorySnapshot,
    Submission,
    SubmissionFile,
    TeamMember,
    User,
)
from app.models.submission import SubmissionConsent
from app.models.enums import ExtractionStatus, FileCategory, SubmissionStatus
from app.schemas.submissions import HistoryEntryOut, SubmissionCreate, SubmissionFields
from app.security.permissions import get_team_submission
from app.services import audit_service, file_storage, privacy_service
from app.services.hackathon_service import ensure_submissions_open
from app.services.state_machine import transition
from app.utils.errors import AppError, ConflictError, InvalidStateError, NotFoundError, ServiceUnavailableError
from app.utils.filenames import make_unique, sanitise_filename
from app.utils.time import utc_now

logger = logging.getLogger(__name__)


def has_usable_text(submission: Submission) -> bool:
    """At least one readable document. Source code alone does not explain a project."""
    return any(file.extraction_status == ExtractionStatus.EXTRACTED and file.detected_mime_type != policy.ZIP.mime_type
               for file in submission.active_files)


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
    submission = Submission(id=uuid.uuid4(), team_id=membership.team_id, **data.model_dump())
    db.add(submission)
    db.flush()
    _audit(db, "SUBMISSION_CREATED", submission, student, project_title=submission.project_title)
    db.commit()
    return submission


def update_submission(db: Session, student: User, submission: Submission, data: SubmissionFields) -> Submission:
    _ensure_editable(submission)
    for name, value in data.model_dump().items():
        setattr(submission, name, value)
    db.flush()
    _audit(db, "SUBMISSION_UPDATED", submission, student)
    db.commit()
    return submission


def upload_file(
    db: Session, student: User, submission_id: uuid.UUID, filename: str | None, declared_type: str | None,
    stream: BinaryIO, category: FileCategory = FileCategory.SUPPORTING,
) -> SubmissionFile:
    submission = get_team_submission(db, student, submission_id)
    _check_upload_allowed(submission)
    db.commit()  # release the database while the file is being read

    try:
        checked = intake.check(filename, declared_type, stream)
    except AppError as error:
        _record_refused_upload(submission, student, error)
        raise

    file_id = uuid.uuid4()
    storage_path = file_storage.build_path(submission.hackathon_id, submission.id, file_id, checked.file_type.extension)
    file_storage.save(storage_path, checked.content)  # before the lock, because a hosted storage may take seconds
    try:
        submission = _lock_for_upload(db, student, submission_id)
        record = _file_record(submission, student, file_id, storage_path, filename, category, checked)
        submission.files.append(record)
        db.flush()
        _audit(
            db, "FILE_UPLOADED", submission, student, file_id=str(record.id), sha256=record.sha256,
            size_bytes=record.size_bytes, extraction_status=record.extraction_status.value,
            category=record.category,
        )
        db.commit()
    except Exception:
        db.rollback()
        _delete_quietly(storage_path)  # no stored file without a database row
        raise
    return record


def _lock_for_upload(db: Session, student: User, submission_id: uuid.UUID) -> Submission:
    """Checks again, because something may have changed while the file was being read. The project stays locked until the
    commit: files that arrive at the same moment are counted one after the other, so the limit always holds."""
    db.expire_all()
    db.execute(select(Submission.id).where(Submission.id == submission_id).with_for_update())
    submission = get_team_submission(db, student, submission_id)
    _check_upload_allowed(submission)
    return submission


def _file_record(
    submission: Submission, student: User, file_id: uuid.UUID, storage_path: str, filename: str | None,
    category: FileCategory, checked: intake.CheckedFile,
) -> SubmissionFile:
    names_in_use = {file.original_filename for file in submission.active_files}
    return SubmissionFile(
        id=file_id,
        submission_id=submission.id,
        storage_path=storage_path,
        original_filename=make_unique(sanitise_filename(filename), names_in_use),
        detected_mime_type=checked.file_type.mime_type,
        size_bytes=len(checked.content),
        sha256=checked.sha256,
        extraction_status=ExtractionStatus(checked.reading.status),
        extraction_error=checked.reading.error,
        page_count=checked.reading.page_count,
        uploaded_by=student.id,
        category=category.value,
        malware_scan=checked.malware_scan,
        segments=[
            DocumentSegment(
                segment_type=segment.segment_type, segment_number=segment.number,
                position=position, content=segment.text,
            )
            for position, segment in enumerate(checked.reading.segments, start=1)
        ],
        archive=ArchiveContent(sources=checked.reading.sources, listing=checked.reading.listing)
        if checked.file_type is policy.ZIP else None,
    )


def _delete_quietly(storage_path: str) -> None:
    """For clean-ups after an error: the first error is the one that the user must see."""
    try:
        file_storage.delete(storage_path)
    except ServiceUnavailableError:
        logger.error("A stored file without a database row could not be deleted: %s", storage_path)


def _record_refused_upload(submission: Submission, student: User, error: AppError) -> None:
    """For the security overview. Never the name or the content of the file. The upload stays refused anyway."""
    try:
        audit_service.record_now(
            "UPLOAD_REFUSED", "submission", submission.id, actor=student, hackathon_id=submission.hackathon_id,
            outcome="failed" if isinstance(error, ServiceUnavailableError) else "refused",
            details={"reason": error.details.get("reason", error.code)},
        )
    except Exception:
        logger.exception("A refused upload could not be written to the audit log")


def _check_upload_allowed(submission: Submission) -> None:
    _ensure_editable(submission)
    limit = get_settings().max_files_per_submission
    if len(submission.active_files) >= limit:
        raise InvalidStateError(f"A submission can have at most {limit} files.")


def remove_file(db: Session, student: User, submission: Submission, file_id: uuid.UUID) -> None:
    """Deletes the document and its text. The row and the audit entry stay, so the history is complete."""
    _ensure_editable(submission)
    file = next((item for item in submission.active_files if item.id == file_id), None)
    if file is None:
        raise NotFoundError("File not found.")
    file.is_active = False
    db.flush()
    _audit(db, "FILE_REMOVED", submission, student, file_id=str(file_id))
    db.commit()
    try:
        cleanup.erase(db, file)
        db.commit()
    except ServiceUnavailableError:  # already removed for everybody; "python -m app.retention" tries again
        db.rollback()


def submit(db: Session, student: User, submission: Submission, notice_version: str) -> Submission:
    _ensure_editable(submission)
    if notice_version != privacy_service.NOTICE_VERSION:
        raise InvalidStateError("The privacy notice has changed. Please read the new version and submit again.")
    if not has_usable_text(submission):
        raise InvalidStateError(
            "Upload at least one document with readable text before submitting.",
            {"reason": "NO_USABLE_CONTENT"},
        )
    submission.submitted_by = student.id
    submission.submitted_at = utc_now()
    db.flush()
    transition(db, submission, SubmissionStatus.DRAFT, SubmissionStatus.AWAITING_EVALUATIONS)
    db.add(SubmissionConsent(submission_id=submission.id, user_id=student.id, notice_version=notice_version))
    _audit(db, "SUBMISSION_SUBMITTED", submission, student, privacy_notice=notice_version)
    db.commit()
    return submission


def reopen(db: Session, student: User, submission: Submission) -> Submission:
    """Back to draft for changes, until the deadline and before any evaluation (OD-17)."""
    ensure_submissions_open(submission.hackathon)
    if db.scalar(select(EvaluationJob).where(EvaluationJob.submission_id == submission.id)):
        raise InvalidStateError("Evaluation has already started.")
    transition(db, submission, SubmissionStatus.AWAITING_EVALUATIONS, SubmissionStatus.DRAFT)
    if snapshot := db.get(RepositorySnapshot, submission.id):
        db.delete(snapshot)
    submission.submitted_at = None
    submission.submitted_by = None
    db.flush()
    _audit(db, "SUBMISSION_REOPENED", submission, student)
    db.commit()
    return submission


def change_file_category(
    db: Session, student: User, submission: Submission, file_id: uuid.UUID, category: FileCategory
) -> SubmissionFile:
    _ensure_editable(submission)
    file = next((item for item in submission.active_files if item.id == file_id), None)
    if file is None:
        raise NotFoundError("File not found.")
    file.category = category.value
    db.flush()
    _audit(db, "FILE_CATEGORY_CHANGED", submission, student, file_id=str(file_id), category=category.value)
    db.commit()
    return file


# Only what the team itself did. Evaluation, verification and review events stay internal.
TEAM_VISIBLE_ACTIONS = (
    "TEAM_CREATED", "TEAM_MEMBER_ADDED", "TEAM_MEMBER_REMOVED",
    "SUBMISSION_CREATED", "SUBMISSION_UPDATED", "SUBMISSION_SUBMITTED", "SUBMISSION_REOPENED",
    "FILE_UPLOADED", "FILE_REMOVED", "FILE_CATEGORY_CHANGED",
)


def team_history(db: Session, submission: Submission) -> list[HistoryEntryOut]:
    rows = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.action.in_(TEAM_VISIBLE_ACTIONS),
            AuditLog.entity_id.in_([submission.id, submission.team_id]),
        )
        .order_by(AuditLog.sequence_no.desc())
    ).all()
    file_names = {str(file.id): file.original_filename for file in submission.files}
    person_ids = {row.actor_id for row in rows} | {
        _uuid(row.details.get(key)) for row in rows for key in ("added_user_id", "removed_user_id")
    }
    person_ids.discard(None)
    people = {user.id: user.full_name for user in db.scalars(select(User).where(User.id.in_(person_ids)))}
    return [
        HistoryEntryOut(
            action=row.action, at=row.created_at,
            actor_name=people.get(row.actor_id) if row.actor_id else None,
            detail=_history_detail(row.details, file_names, people),
        )
        for row in rows
    ]


def _uuid(value: object) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value)) if value else None
    except ValueError:
        return None


def _history_detail(details: dict, file_names: dict[str, str], people: dict[uuid.UUID, str]) -> str | None:
    """A short, safe text: a file name or a person's name. Never hashes or internal IDs."""
    if "file_id" in details:
        return file_names.get(details["file_id"])
    for key in ("added_user_id", "removed_user_id"):
        person = _uuid(details.get(key))
        if person:
            return people.get(person)
    return details.get("name") or details.get("project_title")
