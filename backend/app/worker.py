"""Optional single-worker PostgreSQL queue. Run with python -m app.worker."""
from threading import Event

from sqlalchemy import select, text

from app.config import get_settings
from app.database.session import get_database, read_session
from app.models import EvaluationJob
from app.models.enums import JobStatus
from app.services.evaluation_orchestrator import close_interrupted_job, run_jobs

LOCK = 498320461


def pending(status: JobStatus, limit: int | None = None) -> list:
    with read_session() as db:
        query = select(EvaluationJob.id).where(EvaluationJob.status == status).order_by(EvaluationJob.created_at)
        return list(db.scalars(query.limit(limit)))


def run_batch() -> bool:
    ids = pending(JobStatus.QUEUED, max(1, get_settings().evaluation_concurrency))
    if ids:
        run_jobs(ids)
    return bool(ids)


def main() -> None:
    settings = get_settings()
    settings.check_deployment()
    if settings.is_sqlite or settings.job_mode != "worker":
        raise RuntimeError("Use PostgreSQL and JOB_MODE=worker on both server and worker.")
    with get_database().engine.connect() as lease:
        if not lease.scalar(text("SELECT pg_try_advisory_lock(:lock)"), {"lock": LOCK}):
            raise RuntimeError("An evaluation worker is already active.")
        lease.commit()
        try:
            for job_id in pending(JobStatus.RUNNING):
                close_interrupted_job(job_id)
            stop = Event()
            while not stop.is_set():
                lease.execute(text("SELECT 1"))
                lease.commit()
                if not run_batch():
                    stop.wait(2)
        finally:
            lease.execute(text("SELECT pg_advisory_unlock(:lock)"), {"lock": LOCK})
            lease.commit()


if __name__ == "__main__":
    main()
