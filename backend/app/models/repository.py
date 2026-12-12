"""Read-only snapshots of public GitHub repositories (OD-28).

One snapshot = the text files of one repository at one fixed commit. Nothing is ever
cloned to disk or executed. The content is untrusted student data, like documents.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt
from app.database.types import JsonType, UtcDateTime, enum_type
from app.models.enums import RepositoryStatus


class RepositorySnapshot(CreatedAt, Base):
    __tablename__ = "repository_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    source_url: Mapped[str | None] = mapped_column(String(500))
    owner: Mapped[str | None] = mapped_column(String(100))
    name: Mapped[str | None] = mapped_column(String(100))
    default_branch: Mapped[str | None] = mapped_column(String(255))
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[RepositoryStatus] = mapped_column(enum_type(RepositoryStatus, "repository_status"))
    detail: Mapped[str | None] = mapped_column(Text)
    files_total: Mapped[int] = mapped_column(default=0)  # text files with an allowed extension
    files_read: Mapped[int] = mapped_column(default=0)
    bytes_read: Mapped[int] = mapped_column(default=0)
    truncated: Mapped[bool] = mapped_column(default=False)
    languages: Mapped[dict[str, int]] = mapped_column(JsonType, default=dict)  # extension -> files
    # One reachability check of the demo link: reachable never means "working".
    demo_check: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    is_demo_fixture: Mapped[bool] = mapped_column(default=False)
    captured_at: Mapped[datetime] = mapped_column(UtcDateTime)

    files: Mapped[list["RepositoryFile"]] = relationship(order_by="RepositoryFile.position")


class RepositoryFile(CreatedAt, Base):
    __tablename__ = "repository_files"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repository_snapshots.id"), index=True)
    position: Mapped[int]
    path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
