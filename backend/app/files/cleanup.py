"""Deletes one stored document together with the text that was read from it."""

import uuid

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.models import (
    ArchiveContent,
    DocumentSegment,
    EvidencePackage,
    RepositorySnapshot,
    SimilarityReview,
    SubmissionFile,
)
from app.services import file_storage
from app.utils.time import utc_now


def erase(db: Session, file: SubmissionFile) -> None:
    """The rows stay, because stored evidence and the history point to them. The caller commits."""
    file_storage.delete(file.storage_path)
    db.execute(update(DocumentSegment).where(DocumentSegment.file_id == file.id).values(content=""))
    db.execute(delete(ArchiveContent).where(ArchiveContent.file_id == file.id))
    file.purged_at = utc_now()
    db.flush()


def erase_copies(db: Session, submission_id: uuid.UUID) -> None:
    """After the results: the copy of the linked repository, notes about similar projects, and the text that the evaluators
    received. The hash of that text and its numbers stay, because they belong to the record of the decision. The caller commits."""
    db.execute(delete(RepositorySnapshot).where(RepositorySnapshot.submission_id == submission_id))
    db.execute(delete(SimilarityReview).where(or_(
        SimilarityReview.first_id == submission_id, SimilarityReview.second_id == submission_id)))
    for package in db.scalars(select(EvidencePackage).where(
            EvidencePackage.submission_id == submission_id, EvidencePackage.purged_at.is_(None))):
        package.markdown, package.manifest, package.purged_at = "", [], utc_now()
    db.flush()
