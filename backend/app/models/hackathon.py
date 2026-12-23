import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, UpdatedAt
from app.database.types import UtcDateTime, enum_type
from app.models.enums import HackathonStatus
from app.models.user import User


class Hackathon(CreatedAt, UpdatedAt, Base):
    __tablename__ = "hackathons"
    __table_args__ = (
        Index("ix_hackathons_status_deadline", "status", "submission_deadline"),
        CheckConstraint(
            "registration_deadline IS NULL OR registration_deadline <= submission_deadline",
            name="registration_before_submission",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    problem_statement: Mapped[str] = mapped_column(Text)
    submission_deadline: Mapped[datetime] = mapped_column(UtcDateTime)
    # Teams are formed until then. None means "until the submission deadline".
    registration_deadline: Mapped[datetime | None] = mapped_column(UtcDateTime)
    status: Mapped[HackathonStatus] = mapped_column(
        enum_type(HackathonStatus, "hackathon_status"), default=HackathonStatus.DRAFT
    )
    # use_alter: hackathons and rubrics point at each other.
    active_rubric_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rubrics.id", use_alter=True, name="fk_hackathons_active_rubric_id")
    )
    results_released_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class HackathonEvaluator(CreatedAt, Base):
    __tablename__ = "hackathon_evaluators"

    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    assigned_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Team(CreatedAt, UpdatedAt, Base):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("hackathon_id", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"))
    name: Mapped[str] = mapped_column(String(120))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))

    members: Mapped[list["TeamMember"]] = relationship(order_by="TeamMember.created_at")


class TeamMember(CreatedAt, Base):
    __tablename__ = "team_members"
    __table_args__ = (
        # A student can be in only one team per hackathon.
        UniqueConstraint("hackathon_id", "user_id"),
        CheckConstraint("member_role IN ('leader', 'member')", name="member_role"),
    )

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"))
    member_role: Mapped[str] = mapped_column(String(10), default="member")

    user: Mapped[User] = relationship()
