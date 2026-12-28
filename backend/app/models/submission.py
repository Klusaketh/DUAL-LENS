import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, UpdatedAt
from app.database.types import JsonType, UtcDateTime, enum_type
from app.models.enums import ExtractionStatus, SubmissionStatus
from app.models.hackathon import Hackathon, Team


class Submission(CreatedAt, UpdatedAt, Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("hackathon_id", "team_id"),
        CheckConstraint("github_url IS NULL OR github_url LIKE 'https://%'", name="github_https"),
        CheckConstraint("demo_url IS NULL OR demo_url LIKE 'https://%'", name="demo_https"),
        Index("ix_submissions_hackathon_status", "hackathon_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"))
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"))
    rubric_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rubrics.id"))
    project_title: Mapped[str] = mapped_column(String(200))
    project_description: Mapped[str] = mapped_column(Text)
    github_url: Mapped[str | None] = mapped_column(String(500))
    demo_url: Mapped[str | None] = mapped_column(String(500))
    additional_info: Mapped[str | None] = mapped_column(Text)
    problem_statement: Mapped[str | None] = mapped_column(Text)
    proposed_solution: Mapped[str | None] = mapped_column(Text)
    tech_stack: Mapped[str | None] = mapped_column(String(500))
    # Change only through services/state_machine.py.
    status: Mapped[SubmissionStatus] = mapped_column(
        enum_type(SubmissionStatus, "submission_status"), default=SubmissionStatus.DRAFT
    )
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    submitted_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    hackathon: Mapped[Hackathon] = relationship()
    team: Mapped[Team] = relationship()
    files: Mapped[list["SubmissionFile"]] = relationship(order_by="SubmissionFile.created_at")

    @property
    def active_files(self) -> list["SubmissionFile"]:
        return [file for file in self.files if file.is_active]


class SubmissionFile(CreatedAt, Base):
    __tablename__ = "submission_files"
    __table_args__ = (
        CheckConstraint("size_bytes <= 15728640", name="max_15_mb"),
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
        CheckConstraint("category IN ('presentation', 'documentation', 'supporting')", name="category"),
        CheckConstraint("malware_scan IN ('skipped', 'clean')", name="malware_scan"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    storage_path: Mapped[str] = mapped_column(String(300), unique=True)
    original_filename: Mapped[str] = mapped_column(String(200))
    detected_mime_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    extraction_status: Mapped[ExtractionStatus] = mapped_column(
        enum_type(ExtractionStatus, "extraction_status"), default=ExtractionStatus.PENDING
    )
    extraction_error: Mapped[str | None] = mapped_column(Text)
    page_count: Mapped[int | None]
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    is_active: Mapped[bool] = mapped_column(default=True)
    category: Mapped[str] = mapped_column(String(20), default="supporting")
    malware_scan: Mapped[str] = mapped_column(String(10), default="skipped", server_default="skipped")
    purged_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # deleted by the retention job

    segments: Mapped[list["DocumentSegment"]] = relationship(order_by="DocumentSegment.position")
    archive: Mapped["ArchiveContent | None"] = relationship()  # only for a ZIP file


class DocumentSegment(CreatedAt, Base):
    __tablename__ = "document_segments"
    __table_args__ = (
        UniqueConstraint("file_id", "segment_type", "segment_number"),
        CheckConstraint("segment_type IN ('page', 'slide', 'paragraph', 'notes')", name="segment_type"),
        CheckConstraint("segment_number >= 1", name="segment_number_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submission_files.id"), index=True)
    segment_type: Mapped[str] = mapped_column(String(10))
    segment_number: Mapped[int]
    position: Mapped[int]  # reading order inside the file
    content: Mapped[str] = mapped_column(Text)


class ArchiveContent(CreatedAt, Base):
    """What was read from an uploaded project archive (ZIP). The archive itself is never unpacked."""

    __tablename__ = "archive_contents"

    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submission_files.id"), primary_key=True)
    sources: Mapped[dict[str, str]] = mapped_column(JsonType)  # path -> text
    listing: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)  # every file with a status and a reason


class SubmissionConsent(CreatedAt, Base):
    """Who accepted which version of the privacy notice, once for every time a project is handed in."""

    __tablename__ = "submission_consents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    notice_version: Mapped[str] = mapped_column(String(20))


class RepositorySnapshot(CreatedAt, Base):
    __tablename__ = "repository_snapshots"
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), primary_key=True)
    revision: Mapped[str | None] = mapped_column(String(40))
    sources: Mapped[dict] = mapped_column(JsonType)
    # Every file of the repository with a status and a reason. Empty for copies from before version 2.0.
    listing: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list, server_default="[]")
    demo_reachable: Mapped[bool | None]


class Appeal(CreatedAt, Base):
    __tablename__ = "appeals"
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), primary_key=True)
    reason: Mapped[str] = mapped_column(Text)
    response: Mapped[str | None] = mapped_column(Text)
