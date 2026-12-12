"""Repository snapshots in the database: capture, find the latest, and build AI segments.

Capturing runs in the background after a team submits (and again when an organizer asks).
The database is never held open during network calls.
"""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.input_package import SourceSegment
from app.config import get_settings
from app.database.session import read_session, write_session
from app.demo.repositories import demo_repository
from app.models import RepositoryFile, RepositorySnapshot, Submission, User
from app.models.enums import REPOSITORY_MISSING, RepositoryStatus, SubmissionStatus
from app.services import audit_service, link_checker
from app.services.repository_reader import CaptureResult, GitHubReader
from app.utils.errors import InvalidStateError
from app.utils.time import utc_now

logger = logging.getLogger(__name__)

REPO_PREFIX = "repo/"  # file names in the AI package, e.g. "repo/src/app.py"


def latest_snapshot(db: Session, submission_id: uuid.UUID) -> RepositorySnapshot | None:
    query = (
        select(RepositorySnapshot)
        .where(RepositorySnapshot.submission_id == submission_id)
        .order_by(RepositorySnapshot.captured_at.desc())
        .limit(1)
    )
    return db.scalar(query)


def status_for_job(db: Session, submission: Submission) -> tuple[RepositorySnapshot | None, str | None]:
    """The snapshot that is frozen into a new job, and the status the job records."""
    if not submission.github_url:
        return None, None
    snapshot = latest_snapshot(db, submission.id)
    if snapshot is None or snapshot.source_url != submission.github_url:
        return None, REPOSITORY_MISSING
    return snapshot, snapshot.status.value


def package_segments(snapshot: RepositorySnapshot | None) -> list[SourceSegment]:
    """Repository files as extra segments, after the documents, within their own budget."""
    if snapshot is None or snapshot.status != RepositoryStatus.CAPTURED:
        return []
    segments, remaining = [], get_settings().repository_max_characters
    for file in snapshot.files:
        if remaining <= 0:
            break
        text = file.content[:remaining]
        remaining -= len(text)
        segments.append(SourceSegment(None, None, f"{REPO_PREFIX}{file.path}", "code", 1, text))
    return segments


# --- Capturing ---------------------------------------------------------------------


def _capture(url: str | None) -> CaptureResult | None:
    if not url:
        return None
    fixture = demo_repository(url)
    if fixture is not None:
        return fixture
    mode = get_settings().repository_mode
    if mode != "real":
        return CaptureResult(RepositoryStatus.SKIPPED, f"Repository reading is in {mode} mode on this server.")
    return GitHubReader(get_settings().github_token.get_secret_value()).capture(url)


def _check_demo(url: str | None) -> dict | None:
    if not url:
        return None
    if get_settings().repository_mode != "real":
        return {"url": url, "status": "skipped", "http_status": None,
                "detail": "Link checks run only in real mode.", "checked_at": utc_now().isoformat()}
    return link_checker.check_link(url)


def capture_for_submission(submission_id: uuid.UUID, actor_id: uuid.UUID | None = None) -> None:
    """Background entry point. Never raises: a failed capture is stored as a status."""
    try:
        with read_session() as db:
            submission = db.get_one(Submission, submission_id)
            github_url, demo_url = submission.github_url, submission.demo_url
        if not github_url and not demo_url:
            return
        result = _capture(github_url)
        demo_check = _check_demo(demo_url)
        with write_session() as db:
            submission = db.get_one(Submission, submission_id)
            if (submission.github_url, submission.demo_url) != (github_url, demo_url):
                return  # the team changed the links meanwhile; their next submit captures again
            snapshot = _store(db, submission, github_url, result, demo_check)
            actor = db.get(User, actor_id) if actor_id else None
            audit_service.record(
                db, "REPOSITORY_CAPTURED", "submission", submission.id, actor=actor,
                hackathon_id=submission.hackathon_id,
                details={
                    "snapshot_id": str(snapshot.id), "status": snapshot.status.value,
                    "commit_sha": snapshot.commit_sha, "files_read": snapshot.files_read,
                    "demo_link": demo_check["status"] if demo_check else None,
                },
            )
            db.commit()
    except Exception:
        logger.exception("Capturing the repository of submission %s failed", submission_id)


def _store(
    db: Session, submission: Submission, url: str | None, result: CaptureResult | None, demo_check: dict | None
) -> RepositorySnapshot:
    result = result or CaptureResult(RepositoryStatus.SKIPPED, "No repository link was given.")
    snapshot = RepositorySnapshot(
        id=uuid.uuid4(),
        submission_id=submission.id,
        source_url=url,
        owner=result.owner,
        name=result.name,
        default_branch=result.default_branch,
        commit_sha=result.commit_sha,
        status=result.status,
        detail=result.detail,
        files_total=result.files_total,
        files_read=len(result.files),
        bytes_read=sum(len(item.content.encode()) for item in result.files),
        truncated=result.truncated,
        languages=result.languages,
        demo_check=demo_check,
        is_demo_fixture=demo_repository(url) is not None,
        captured_at=utc_now(),
        files=[
            RepositoryFile(position=position, path=item.path, size_bytes=item.size_bytes, content=item.content)
            for position, item in enumerate(result.files, start=1)
        ],
    )
    db.add(snapshot)
    db.flush()
    return snapshot


def ensure_can_recapture(db: Session, submission: Submission) -> None:
    """Organizers may refresh a snapshot only before the evaluation of the submission started."""
    if submission.status != SubmissionStatus.AWAITING_EVALUATIONS:
        raise InvalidStateError(
            "A repository can be read again only while the submission waits for evaluation.",
            {"current_status": submission.status.value},
        )
    if not submission.github_url and not submission.demo_url:
        raise InvalidStateError("This submission has no repository or demo link.")
