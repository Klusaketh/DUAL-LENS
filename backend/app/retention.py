"""Deletes documents some time after the results. Run: python -m app.retention [--apply]

Without --apply it only shows what would be deleted. Scores, reviews and the audit log
stay: they are the record of the decision. Short quotes inside stored AI answers stay too.
It also deletes files that a team removed from its draft, when that did not work at once.
"""

import argparse
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import write_session
from app.files import cleanup
from app.models import Hackathon, Submission, SubmissionFile
from app.services import audit_service
from app.utils.time import utc_now


def due_files(db: Session, days: int) -> list[SubmissionFile]:
    """Documents of every hackathon whose results were released more than `days` days ago."""
    limit = utc_now() - timedelta(days=days)
    return list(db.scalars(
        select(SubmissionFile).join(Submission, Submission.id == SubmissionFile.submission_id)
        .join(Hackathon, Hackathon.id == Submission.hackathon_id)
        .where(Hackathon.results_released_at < limit, SubmissionFile.purged_at.is_(None))
        .order_by(SubmissionFile.created_at)
    ))


def removed_files(db: Session) -> list[SubmissionFile]:
    """Files that a team took out of its draft, but that are still stored."""
    return list(db.scalars(
        select(SubmissionFile).where(SubmissionFile.is_active.is_(False), SubmissionFile.purged_at.is_(None))
        .order_by(SubmissionFile.created_at)
    ))


def purge(db: Session, files: list[SubmissionFile]) -> None:
    for file in files:
        cleanup.erase(db, file)
        if file.is_active:
            cleanup.erase_copies(db, file.submission_id)
        audit_service.record(
            db, "FILE_PURGED", "submission", file.submission_id,
            hackathon_id=db.get_one(Submission, file.submission_id).hackathon_id, details={"file_id": str(file.id)},
        )
        db.commit()  # one file at a time: a stop in the middle leaves no half-deleted file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="really delete")
    apply = parser.parse_args().apply
    days = get_settings().retention_days
    with write_session() as db:
        removed = removed_files(db)
        due = due_files(db, days) if days else []
        if apply:
            files = removed + [file for file in due if file not in removed]
            purge(db, files)
            audit_service.record(db, "RETENTION_RUN", "system", audit_service.NOBODY, details={"deleted_documents": len(files)})
            db.commit()
    print(f"Removed by teams: {len(removed)}. Results released more than {days} days ago: {len(due)}." if days else
          f"Removed by teams: {len(removed)}. RETENTION_DAYS is empty, so all other documents are kept.")
    print("Deleted." if apply else "Nothing was deleted yet. Add --apply to delete these documents.")


if __name__ == "__main__":
    main()
