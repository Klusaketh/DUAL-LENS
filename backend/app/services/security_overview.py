"""Collects what an admin needs to see at one glance: what was refused, what failed, what is missing."""

from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuditLog, Evaluation, EvaluationJob, ManualReview, VerificationResult
from app.models.enums import AIProvider, EvaluationStatus, JobStatus, ReviewStatus
from app.schemas.security import (
    AdminAction,
    BackupState,
    EvaluatorState,
    EventCount,
    Finding,
    JobState,
    ReviewState,
    SecurityOverview,
    SystemState,
    WorkerState,
)
from app.services import system_checks, worker_status
from app.utils.request_log import traffic
from app.utils.time import utc_now

DAY, WEEK = timedelta(days=1), timedelta(days=7)
EVENTS = {
    "failed_logins": ("LOGIN_FAILED",),
    "refused_access": ("ACCESS_REFUSED", "SESSION_REFUSED"),
    "limits_reached": ("LIMIT_REACHED",),
    "refused_uploads": ("UPLOAD_REFUSED",),
    "confidential_reads": ("FILE_DOWNLOADED", "EVIDENCE_DOWNLOADED", "RAW_ANSWER_READ", "RESULTS_EXPORTED",
                           "SIMILARITY_EXPORTED", "PROJECTS_COMPARED"),
}
ADMIN_ACTIONS = ("USER_ROLE_CHANGED", "ACCOUNT_BLOCKED", "ACCOUNT_UNBLOCKED", "SECOND_FACTOR_RESET", "ORGANIZER_DECISION",
                 "BACKUP_VERIFIED", "BACKUP_RESTORED")
DANGEROUS = ("MALWARE", "UNSAFE_CONTENT", "ARCHIVE_BOMB", "MACROS")
SECURITY_REASONS = {"SUSPECTED_PROMPT_INJECTION", "SANITIZATION_FAILED", "FILE_HELD"}
SLOTS = (("A", AIProvider.OPENAI), ("B", AIProvider.ANTHROPIC))

MANY_FAILED_LOGINS = 20  # in one day
WAITS_TOO_LONG = timedelta(minutes=15)
BACKUP_TOO_OLD = timedelta(days=7)
DELETION_TOO_OLD = timedelta(days=2)
ENOUGH_CALLS = 3  # before we say that an evaluator does not work


def build(db: Session, your_address: str) -> SecurityOverview:
    now = utc_now()
    overview = SecurityOverview(
        generated_at=now, findings=[], events=_events(db, now),
        passwords_checked_here=get_settings().auth_mode == "demo",
        refused_uploads=(reasons := _refused_uploads(db, now)),
        stopped_as_dangerous=sum(reasons.get(reason, 0) for reason in DANGEROUS),
        evaluators=_evaluators(db, now), jobs=_jobs(db, now), reviews=_reviews(db), worker=_worker(db),
        backup=_backup(db), admin_actions=_admin_actions(db), system=_system(db, your_address),
    )
    overview.findings = find_problems(overview)
    return overview


# --- Numbers from the audit log ----------------------------------------------------------


def _events(db: Session, now: datetime) -> list[EventCount]:
    names = [action for actions in EVENTS.values() for action in actions]

    def count_since(start: datetime) -> dict[str, int]:
        query = select(AuditLog.action, func.count()).where(AuditLog.action.in_(names), AuditLog.created_at >= start)
        return dict(db.execute(query.group_by(AuditLog.action)).tuples().all())

    day, week = count_since(now - DAY), count_since(now - WEEK)
    return [
        EventCount(kind=kind, last_day=sum(day.get(name, 0) for name in actions),
                   last_week=sum(week.get(name, 0) for name in actions))
        for kind, actions in EVENTS.items()
    ]


def _refused_uploads(db: Session, now: datetime) -> dict[str, int]:
    rows = db.scalars(select(AuditLog.details).where(
        AuditLog.action == "UPLOAD_REFUSED", AuditLog.created_at >= now - WEEK))
    return dict(Counter(str(details.get("reason", "OTHER")) for details in rows).most_common())


def _last(db: Session, action: str) -> AuditLog | None:
    return db.scalar(select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.sequence_no.desc()).limit(1))


def _backup(db: Session) -> BackupState | None:
    entry = _last(db, "BACKUP_VERIFIED")
    if entry is None:
        return None
    made_at = entry.details.get("made_at")
    return BackupState(tested_at=entry.created_at, made_at=datetime.fromisoformat(made_at) if made_at else None,
                       documents=entry.details.get("documents"), missing_documents=entry.details.get("missing_documents"),
                       test_seconds=entry.details.get("test_seconds"))


def _admin_actions(db: Session) -> list[AdminAction]:
    rows = db.scalars(select(AuditLog).where(AuditLog.action.in_(ADMIN_ACTIONS)).order_by(AuditLog.sequence_no.desc()).limit(6))
    return [AdminAction(sequence_no=row.sequence_no, action=row.action, at=row.created_at) for row in rows]


# --- Evaluations, judges, worker ---------------------------------------------------------


def _evaluators(db: Session, now: datetime) -> list[EvaluatorState]:
    rows = db.execute(
        select(Evaluation.provider, Evaluation.status, Evaluation.error_code, func.count(), func.max(Evaluation.completed_at))
        .where(Evaluation.created_at >= now - WEEK)
        .group_by(Evaluation.provider, Evaluation.status, Evaluation.error_code)
    ).all()
    states = []
    for slot, provider in SLOTS:
        own = [row for row in rows if row[0] == provider]
        numbers: Counter[EvaluationStatus] = Counter()
        for row in own:
            numbers[row[1]] += row[3]
        states.append(EvaluatorState(
            slot=slot, provider=provider, valid=numbers[EvaluationStatus.VALID],
            invalid=numbers[EvaluationStatus.VALIDATION_FAILED], failed=numbers[EvaluationStatus.FAILED],
            errors={row[2]: row[3] for row in own if row[1] == EvaluationStatus.FAILED and row[2]},
            last_valid_at=max((row[4] for row in own if row[1] == EvaluationStatus.VALID), default=None),
        ))
    return states


def _jobs(db: Session, now: datetime) -> JobState:
    numbers = dict(db.execute(select(EvaluationJob.status, func.count()).group_by(EvaluationJob.status)).tuples().all())
    waiting_since = db.scalar(select(func.min(EvaluationJob.created_at)).where(EvaluationJob.status == JobStatus.QUEUED))
    running_since = db.scalar(select(func.min(EvaluationJob.started_at)).where(EvaluationJob.status == JobStatus.RUNNING))
    interrupted = db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.action == "JOB_INTERRUPTED", AuditLog.created_at >= now - WEEK))
    return JobState(waiting=numbers.get(JobStatus.QUEUED, 0), running=numbers.get(JobStatus.RUNNING, 0),
                    waiting_since=waiting_since, running_since=running_since, interrupted=interrupted or 0)


def _reviews(db: Session) -> ReviewState:
    reasons = db.scalars(
        select(VerificationResult.reasons).select_from(ManualReview)
        .outerjoin(VerificationResult, VerificationResult.id == ManualReview.verification_result_id)
        .where(ManualReview.status == ReviewStatus.PENDING)
    ).all()
    return ReviewState(waiting=len(reasons), because_of_security=sum(bool(SECURITY_REASONS & set(item or [])) for item in reasons))


def _worker(db: Session) -> WorkerState:
    state, row = worker_status.current(db)
    return WorkerState(
        needed=get_settings().job_mode == "worker", state=state, last_seen_at=row.last_seen_at if row else None,
        busy_since=row.busy_since if row else None, jobs_finished=row.jobs_finished if row else 0,
    )


# --- The server itself -------------------------------------------------------------------


def _system(db: Session, your_address: str) -> SystemState:
    settings = get_settings()
    last_run = _last(db, "RETENTION_RUN")
    return SystemState(
        checks=system_checks.run(), hosted=settings.deployment_mode == "hosted", ai_mode=settings.ai_mode,
        virus_check=settings.malware_scan != "off",
        second_factor_roles=settings.second_factor_roles.split(",") if settings.second_factor_offered else [],
        retention_days=settings.retention_days, last_deletion_run_at=last_run.created_at if last_run else None,
        your_address=your_address, trusted_proxies=settings.trusted_proxies,
        running_since=traffic.started_at, requests=traffic.requests, server_errors=traffic.server_errors,
        slowest_ms=traffic.slowest_ms, slowest_route=traffic.slowest_route,
    )


def find_problems(overview: SecurityOverview) -> list[Finding]:
    """What somebody should look at, the serious things first. The website has a text for every code."""
    now, system, worker = overview.generated_at, overview.system, overview.worker
    problems = [f"{name}_{state}" for name, state in system.checks.items() if state not in ("ok", "almost_full")]
    if worker.needed and worker.state not in worker_status.WORKING:
        problems.append(f"worker_{worker.state}")
    if overview.jobs.waiting_since and now - overview.jobs.waiting_since > WAITS_TOO_LONG:
        problems.append("job_waits_too_long")
    longest = timedelta(seconds=worker_status.longest_job_seconds()) + worker_status.SILENT_AFTER
    if overview.jobs.running_since and now - overview.jobs.running_since > longest:
        problems.append("job_hangs")
    problems += [
        f"evaluator_{item.slot.lower()}_fails" for item in overview.evaluators
        if item.failed >= ENOUGH_CALLS and item.valid + item.invalid == 0
    ]

    warnings = []
    if system.checks.get("storage") == "almost_full":
        warnings.append("storage_almost_full")
    if system.server_errors:
        warnings.append("server_errors")
    if next(item.last_day for item in overview.events if item.kind == "failed_logins") >= MANY_FAILED_LOGINS:
        warnings.append("many_failed_logins")
    if overview.stopped_as_dangerous:
        warnings.append("dangerous_uploads")
    if overview.reviews.because_of_security:
        warnings.append("security_reviews_waiting")
    if overview.backup is None:
        warnings.append("no_backup")
    elif now - overview.backup.tested_at > BACKUP_TOO_OLD:
        warnings.append("backup_too_old")
    if system.hosted:
        if not system.virus_check:
            warnings.append("virus_check_off")
        if not system.second_factor_roles:
            warnings.append("second_factor_off")
        if system.retention_days and (
            system.last_deletion_run_at is None or now - system.last_deletion_run_at > DELETION_TOO_OLD
        ):
            warnings.append("deletion_not_running")
    return [Finding(level="problem", code=code) for code in problems] + [Finding(level="warning", code=code) for code in warnings]
