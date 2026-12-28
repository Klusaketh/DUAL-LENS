import uuid
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAt
from app.database.types import JsonType


class AuditLog(CreatedAt, Base):
    """Append-only. Each row stores the hash of the row before it."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("actor_type IN ('user', 'system')", name="actor_type"),
        CheckConstraint("outcome IN ('success', 'refused', 'failed')", name="outcome"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_hackathon_created", "hackathon_id", "created_at"),
        Index("ix_audit_logs_request_id", "request_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sequence_no: Mapped[int] = mapped_column(BigInteger, unique=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    actor_type: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    hackathon_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("hackathons.id"))
    details: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    # Both are empty in entries from before version 1.2.
    outcome: Mapped[str | None] = mapped_column(String(10))
    request_id: Mapped[str | None] = mapped_column(String(36))  # the same ID as in the error message
    prev_hash: Mapped[str | None] = mapped_column(String(64))
    record_hash: Mapped[str] = mapped_column(String(64))
