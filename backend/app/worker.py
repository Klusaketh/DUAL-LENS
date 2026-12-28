"""Evaluation worker for a server with PostgreSQL. Run with: python -m app.worker

Only one worker evaluates at a time. During a deployment the new worker starts while the
old one still runs, so it waits for its turn.
"""
import logging
import signal
import uuid
from threading import Event

from sqlalchemy import Connection, select, text

from app.config import get_settings
from app.database.session import check_database, get_database, read_session
from app.models import EvaluationJob
from app.models.enums import JobStatus
from app.services import verification_engine
from app.services.evaluation_orchestrator import close_interrupted_job, run_jobs
from app.services.worker_status import SignOfLife
from app.utils import logs

LOCK = 498320461
PAUSE_SECONDS = 2
logger = logging.getLogger("dual_lens.worker")


def pending(status: JobStatus, limit: int | None = None, without: set[uuid.UUID] = frozenset()) -> list[uuid.UUID]:
    with read_session() as db:
        query = select(EvaluationJob.id).where(EvaluationJob.status == status, EvaluationJob.id.not_in(without))
        return list(db.scalars(query.order_by(EvaluationJob.created_at).limit(limit)))


def run_batch(life: SignOfLife | None = None, set_aside: set[uuid.UUID] | None = None) -> bool:
    """`set_aside`: jobs that even the error handling could not close. They must not block all others."""
    life, set_aside = life or SignOfLife(), set() if set_aside is None else set_aside
    ids = pending(JobStatus.QUEUED, max(1, get_settings().evaluation_concurrency), set_aside)
    if ids:
        life.busy()
        stuck = run_jobs(ids)
        set_aside.update(stuck)
        life.finished(len(ids) - len(stuck))
    return bool(ids)


def close_jobs_of_the_last_run(set_aside: set[uuid.UUID]) -> None:
    for job_id in pending(JobStatus.RUNNING):
        try:
            close_interrupted_job(job_id)
        except Exception:
            logger.exception("Evaluation job %s could not be closed. An admin must look at it", job_id)
            set_aside.add(job_id)


def _wait_for_turn(lease: Connection, stop: Event) -> bool:
    """True when this worker is the active one, False when it was stopped while waiting."""
    waiting = False
    while not stop.is_set():
        active = lease.scalar(text("SELECT pg_try_advisory_lock(:lock)"), {"lock": LOCK})
        lease.commit()
        if active:
            return True
        if not waiting:
            logger.info("Another worker is still active. Waiting until it stops.")
            waiting = True
        stop.wait(PAUSE_SECONDS)
    return False


def main() -> None:
    logs.configure()
    settings = get_settings()
    settings.check_deployment()
    verification_engine.check_rule()
    if settings.is_sqlite or settings.job_mode != "worker":
        raise RuntimeError("Use PostgreSQL and JOB_MODE=worker on both server and worker.")
    check_database(settings.deployment_mode)
    stop = Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())  # a running evaluation is finished first
    with get_database().engine.connect() as lease:
        if not _wait_for_turn(lease, stop):
            return
        logger.info("The evaluation worker is ready.")
        life, set_aside = SignOfLife(), set()
        try:
            close_jobs_of_the_last_run(set_aside)
            while not stop.is_set():
                lease.execute(text("SELECT 1"))
                lease.commit()
                life.waiting()
                if not run_batch(life, set_aside):
                    stop.wait(PAUSE_SECONDS)
            life.stopped()
        finally:
            lease.execute(text("SELECT pg_advisory_unlock(:lock)"), {"lock": LOCK})
            lease.commit()


if __name__ == "__main__":
    main()
