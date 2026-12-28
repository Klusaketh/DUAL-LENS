import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAt
from app.database.types import JsonType, UtcDateTime


class StarterProject(CreatedAt, Base):
    """The code that the organizer gave to all teams. The similarity check does not count it."""

    __tablename__ = "starter_projects"

    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"), primary_key=True)
    url: Mapped[str] = mapped_column(String(500))
    revision: Mapped[str] = mapped_column(String(40))
    sources: Mapped[dict[str, str]] = mapped_column(JsonType)
    listing: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)
    added_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class SimilarityReview(Base):
    """What a person noted after looking at a pair of similar projects. It never changes a score."""

    __tablename__ = "similarity_reviews"
    __table_args__ = (
        CheckConstraint("first_id < second_id", name="ordered"),
        CheckConstraint("status IN ('open', 'no_concern', 'follow_up')", name="status"),
    )

    first_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), primary_key=True)
    second_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), primary_key=True)
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"), index=True)
    status: Mapped[str] = mapped_column(String(12))
    note: Mapped[str] = mapped_column(Text)
    reviewed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime] = mapped_column(UtcDateTime)
