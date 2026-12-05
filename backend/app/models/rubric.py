import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, UpdatedAt
from app.database.types import ExactDecimal, JsonType, UtcDateTime, enum_type
from app.models.enums import RubricStatus

# SQLite stores exact decimals as text, so CHECK constraints cast them to compare
# them as numbers. Allowed scores are multiples of 0.5, which REAL holds exactly.


class Rubric(CreatedAt, UpdatedAt, Base):
    __tablename__ = "rubrics"
    __table_args__ = (
        UniqueConstraint("hackathon_id", "version"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("CAST(total_max_score AS REAL) = 100", name="total_is_100"),
        CheckConstraint(
            "status <> 'approved' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL "
            "AND content_hash IS NOT NULL)",
            name="approval_complete",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"))
    version: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    total_max_score: Mapped[Decimal] = mapped_column(ExactDecimal(6, 2))
    status: Mapped[RubricStatus] = mapped_column(
        enum_type(RubricStatus, "rubric_status"), default=RubricStatus.DRAFT
    )
    content_hash: Mapped[str | None] = mapped_column(String(64))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    criteria: Mapped[list["RubricCriterion"]] = relationship(
        order_by="RubricCriterion.display_order", cascade="all, delete-orphan"
    )


class RubricCriterion(CreatedAt, Base):
    __tablename__ = "rubric_criteria"
    __table_args__ = (
        UniqueConstraint("rubric_id", "criterion_key"),
        CheckConstraint("CAST(max_score AS REAL) > 0", name="max_score_positive"),
        CheckConstraint(
            "CAST(max_score AS REAL) * 2 = CAST(CAST(max_score AS REAL) * 2 AS INTEGER)",
            name="max_score_half_steps",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    rubric_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rubrics.id", ondelete="CASCADE"))
    criterion_key: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    max_score: Mapped[Decimal] = mapped_column(ExactDecimal(6, 2))
    evaluation_guidance: Mapped[str] = mapped_column(Text)
    scoring_bands: Mapped[list[dict[str, Any]] | None] = mapped_column(JsonType)
    display_order: Mapped[int]
