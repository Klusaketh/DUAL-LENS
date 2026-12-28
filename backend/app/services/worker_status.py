"""Signs of life of the evaluation worker, and what they mean.

The main loop itself writes them, not a second thread: a worker that hangs must not look alive.
"""

import logging
import time
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import write_session
from app.models import WorkerStatus
from app.utils.time import utc_now

NAME = "evaluation"
WRITE_EVERY_SECONDS = 15
SILENT_AFTER = timedelta(seconds=90)
State = Literal["never_started", "ready", "busy", "hanging", "silent", "stopped"]
WORKING: tuple[State, ...] = ("ready", "busy")

logger = logging.getLogger("dual_lens.worker")


class SignOfLife:
    """Used by the worker only. A failed write is logged, but it never stops an evaluation."""

    def __init__(self) -> None:
        self._last_write = 0.0
        now = utc_now()
        self._write(started_at=now, busy_since=None, stopped_at=None, jobs_finished=0)

    def waiting(self) -> None:
        if time.monotonic() - self._last_write >= WRITE_EVERY_SECONDS:
            self._write()

    def busy(self) -> None:
        self._write(busy_since=utc_now())

    def finished(self, jobs: int) -> None:
        self._write(busy_since=None, more_jobs=jobs)

    def stopped(self) -> None:
        self._write(busy_since=None, stopped_at=utc_now())

    def _write(self, more_jobs: int = 0, **changes: object) -> None:
        self._last_write = time.monotonic()
        try:
            with write_session() as db:
                row = db.get(WorkerStatus, NAME)
                if row is None:
                    row = WorkerStatus(name=NAME, jobs_finished=0, started_at=utc_now())
                    db.add(row)
                row.last_seen_at = utc_now()
                for name, value in changes.items():
                    setattr(row, name, value)
                row.jobs_finished += more_jobs
                db.commit()
        except Exception:
            logger.exception("The sign of life could not be written")


def longest_job_seconds() -> float:
    """Every attempt of an evaluator may need the full time, and there is a pause of up to 30 s between attempts."""
    settings = get_settings()
    return (settings.ai_max_retries + 1) * settings.ai_timeout_seconds + settings.ai_max_retries * 30 + 60


def state_of(row: WorkerStatus | None, now: datetime) -> State:
    if row is None:
        return "never_started"
    if row.stopped_at:
        return "stopped"
    if row.busy_since:
        limit = timedelta(seconds=longest_job_seconds()) + SILENT_AFTER
        return "hanging" if now - row.busy_since > limit else "busy"
    return "silent" if now - row.last_seen_at > SILENT_AFTER else "ready"


def current(db: Session) -> tuple[State, WorkerStatus | None]:
    row = db.get(WorkerStatus, NAME)
    return state_of(row, utc_now()), row
