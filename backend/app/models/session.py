"""Logins that the server knows. A token without an open row here is refused."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAt
from app.database.types import UtcDateTime


class UserSession(CreatedAt, Base):
    """The token itself is never stored. The ID is part of the signed token."""

    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
