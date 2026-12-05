import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAt, UpdatedAt
from app.database.types import enum_type
from app.models.enums import UserRole


class User(CreatedAt, UpdatedAt, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("length(full_name) BETWEEN 1 AND 120", name="full_name_length"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[UserRole] = mapped_column(enum_type(UserRole, "user_role"), default=UserRole.STUDENT)
    is_active: Mapped[bool] = mapped_column(default=True)


class PrototypeCredential(Base):
    """PROTOTYPE ONLY: password hashes. Supabase Auth replaces this table."""

    __tablename__ = "prototype_credentials"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(Text)
