from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.database.types import UtcDateTime


class WorkerStatus(Base):
    """The last sign of life of the evaluation worker. One row, overwritten again and again."""

    __tablename__ = "worker_status"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    last_seen_at: Mapped[datetime] = mapped_column(UtcDateTime)
    busy_since: Mapped[datetime | None] = mapped_column(UtcDateTime)  # while it evaluates
    stopped_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # stopped in an orderly way
    jobs_finished: Mapped[int] = mapped_column(default=0, server_default="0")  # since the start
