import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAt
from app.database.types import UtcDateTime


class Workspace(Base, CreatedAt):
    __tablename__ = "workspaces"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120))
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class Invitation(Base, CreatedAt):
    __tablename__ = "workspace_invitations"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"))
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"))
    email: Mapped[str] = mapped_column(String(320))
    expires: Mapped[datetime] = mapped_column(UtcDateTime)
    accepted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class WorkspaceEvent(Base):
    __tablename__ = "workspace_events"
    hackathon_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hackathons.id"), primary_key=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"))


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    __table_args__ = (UniqueConstraint("institution", "roll_number"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    institution: Mapped[str] = mapped_column(String(160))
    roll_number: Mapped[str] = mapped_column(String(60))
    department: Mapped[str] = mapped_column(String(120))
    year: Mapped[int]


class OrganizerRequest(Base, CreatedAt):
    __tablename__ = "organizer_requests"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    organization: Mapped[str] = mapped_column(String(120))


class Certificate(CreatedAt, Base):
    __tablename__ = "certificates"
    __table_args__ = (UniqueConstraint("submission_id", "user_id"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    recipient: Mapped[str] = mapped_column(String(120))
    event: Mapped[str] = mapped_column(String(200))
    organization: Mapped[str | None] = mapped_column(String(120))
