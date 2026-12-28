"""Optional studies are separate from official evaluations and final results."""
import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAt
from app.database.types import ExactDecimal, JsonType


class ModelRate(CreatedAt, Base):
    __tablename__ = "model_rates"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slot: Mapped[str] = mapped_column(String(1))
    model: Mapped[str] = mapped_column(String(120))
    incoming: Mapped[Decimal] = mapped_column(ExactDecimal(14, 6))
    outgoing: Mapped[Decimal] = mapped_column(ExactDecimal(14, 6))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class EventModels(CreatedAt, Base):
    __tablename__ = "event_models"
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"), primary_key=True)
    model_a: Mapped[str] = mapped_column(String(120))
    model_b: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(8))


class ModelStudy(CreatedAt, Base):
    __tablename__ = "model_studies"
    __table_args__ = (
        UniqueConstraint("submission_id", "trial"),
        UniqueConstraint("request_key"),
        CheckConstraint("trial BETWEEN 0 AND 5", name="trial_range"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"))
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_jobs.id"))
    performed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    request_key: Mapped[uuid.UUID] = mapped_column(Uuid)
    trial: Mapped[int]  # zero is advisory C, 1 to 5 are isolated consistency runs
    readings: Mapped[list[dict]] = mapped_column(JsonType)  # numbers and state only, no submission text
