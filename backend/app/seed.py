"""Fills the database with starting data.

    python -m app.seed           4 users and one open hackathon with an approved rubric
    python -m app.seed --demo    also a closed hackathon with 6 demo submissions
    python -m app.seed --reset   first deletes the local SQLite database and all uploads

Everything goes through the normal services, so checks, hashes and audit rows are real.
"""

import argparse
import io
import secrets
import shutil
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import create_tables, get_database, write_session
from app.demo.documents import MAKERS
from app.demo.projects import PROJECTS, DemoProject
from app.demo.sources import SOURCES, listing
from app.models import Hackathon, PrototypeCredential, RepositorySnapshot, User
from app.models.enums import HackathonStatus, UserRole
from app.schemas.hackathons import HackathonCreate, HackathonUpdate, RubricIn
from app.schemas.submissions import SubmissionCreate
from app.security.passwords import hash_password
from app.services.privacy_service import NOTICE_VERSION
from app.services import audit_service, hackathon_service, rubric_service, submission_service
from app.utils.time import utc_now

def demo_email() -> str:
    return f"{secrets.token_hex(12)}@example.invalid"


OPEN_HACKATHON = "Campus Innovation Sprint"
DEMO_HACKATHON = "Smart Solutions Challenge (demo data)"


def _criterion(key: str, name: str, max_score: str, description: str, guidance: str) -> dict:
    return {
        "criterion_key": key, "name": name, "max_score": max_score,
        "description": description, "evaluation_guidance": guidance,
    }


EXAMPLE_RUBRIC = RubricIn.model_validate({
    "title": "Main rubric",
    "total_max_score": "100",
    "criteria": [
        _criterion("innovation", "Innovation", "20", "Originality of the idea compared with existing solutions.",
                   "Reward ideas that clearly differ from common solutions and explain the difference."),
        _criterion("technical_implementation", "Technical Implementation", "25",
                   "Quality, completeness and correctness of the technical solution.",
                   "Look for a clear architecture, working parts, tests and honest limits."),
        _criterion("problem_relevance", "Problem Relevance", "20",
                   "How well the project fits the problem statement and a real need.",
                   "Look for evidence that the problem exists and that the project addresses it."),
        _criterion("usability", "Usability", "15", "How easily the intended users can use the solution.",
                   "Reward user tests, accessibility and simple steps."),
        _criterion("presentation", "Presentation", "10", "Clarity and structure of the submitted documents.",
                   "Reward a clear structure, helpful figures and honest statements."),
        _criterion("impact", "Impact", "10", "Expected or measured benefit for people or the environment.",
                   "Measured results count more than promises."),
    ],
})


def create_user(db: Session, email: str, full_name: str, role: UserRole, password: str) -> User:
    user = User(email=email, full_name=full_name, role=role)
    db.add(user)
    db.flush()
    db.add(PrototypeCredential(user_id=user.id, password_hash=hash_password(password)))
    audit_service.record(db, "USER_CREATED", "user", user.id, details={"role": role.value, "source": "seed"})
    db.commit()
    return user


def create_hackathon(db: Session, organizer: User, evaluator: User, title: str, problem: str) -> Hackathon:
    """Open hackathon with an approved rubric and one assigned evaluator."""
    data = HackathonCreate(
        title=title,
        description="Created by the seed command.",
        problem_statement=problem,
        submission_deadline=utc_now() + timedelta(days=14),
    )
    hackathon = hackathon_service.create_hackathon(db, organizer, data)
    rubric = rubric_service.create_rubric(db, organizer, hackathon, EXAMPLE_RUBRIC)
    rubric_service.approve_rubric(db, organizer, hackathon, rubric)
    hackathon_service.assign_evaluator(db, organizer, hackathon, evaluator.id)
    return hackathon_service.update_hackathon(
        db, organizer, hackathon, HackathonUpdate(status=HackathonStatus.OPEN)
    )


def submit_project(db: Session, student: User, hackathon: Hackathon, project: DemoProject) -> None:
    hackathon_service.create_team(db, student, hackathon, project.team)
    submission = submission_service.create_submission(
        db, student, hackathon,
        SubmissionCreate(
            hackathon_id=hackathon.id, project_title=project.title, project_description=project.description
        ),
    )
    content = MAKERS[project.file_type](project.title, project.sections)
    submission_service.upload_file(
        db, student, submission.id, f"project_report.{project.file_type}", None, io.BytesIO(content)
    )
    submission_service.submit(db, student, submission, NOTICE_VERSION)
    if project.title in SOURCES:  # as if the organizer had already read the repository of the team
        db.add(RepositorySnapshot(submission_id=submission.id, sources=SOURCES[project.title], listing=listing(project.title)))
        db.commit()


def _exists(db: Session, title: str) -> bool:
    return db.scalar(select(Hackathon).where(Hackathon.title == title)) is not None


def seed_base(db: Session, passwords: dict[UserRole, str]) -> dict[UserRole, User]:
    users = {}
    from app.models import AuditLog

    seeded = select(AuditLog.entity_id).where(
        AuditLog.action == "USER_CREATED", AuditLog.details["source"].as_string() == "seed"
    )
    for role in UserRole:
        full_name = "Demo " + role.value.title()
        existing = db.scalar(select(User).where(
            User.id.in_(seeded), User.full_name == full_name, User.role == role
        ))
        if existing:
            users[role] = existing
        else:
            passwords[role] = secrets.token_urlsafe(24)
            users[role] = create_user(db, demo_email(), full_name, role, passwords[role])
    if not _exists(db, OPEN_HACKATHON):
        create_hackathon(
            db, users[UserRole.ORGANIZER], users[UserRole.EVALUATOR], OPEN_HACKATHON,
            "Build a solution that makes daily life on a campus or in its region safer, cheaper or easier.",
        )
        print(f"Created hackathon: {OPEN_HACKATHON} (open)")
    return users


def seed_demo(db: Session, users: dict[UserRole, User]) -> None:
    if _exists(db, DEMO_HACKATHON):
        print("The demo submissions already exist. Use --reset --demo to start again.")
        return
    organizer = users[UserRole.ORGANIZER]
    hackathon = create_hackathon(
        db, organizer, users[UserRole.EVALUATOR], DEMO_HACKATHON,
        "Build a working prototype that solves a real problem of a campus, a village or a region.",
    )
    for number, project in enumerate(PROJECTS, start=1):
        student = users[UserRole.STUDENT]  # the demo student leads the first team
        if number > 1:
            student = create_user(
                db, demo_email(), f"Demo Student {number}", UserRole.STUDENT, secrets.token_urlsafe(24)
            )
        submit_project(db, student, hackathon, project)
        print(f"  submitted: {project.title} ({project.file_type})")
    hackathon_service.update_hackathon(db, organizer, hackathon, HackathonUpdate(status=HackathonStatus.CLOSED))
    print(f"Created hackathon: {DEMO_HACKATHON} (closed, ready for evaluation)")


def reset_local_data() -> None:
    """Delete the local SQLite database and the upload folder. Never touches PostgreSQL."""
    settings = get_settings()
    if not settings.is_sqlite:
        raise SystemExit("--reset works only with the local SQLite database.")
    database_file = make_url(settings.database_url).database or ""
    for suffix in ("", "-wal", "-shm"):
        try:
            Path(database_file + suffix).unlink(missing_ok=True)
        except PermissionError:
            raise SystemExit("The database is in use. Stop the backend first, then run --reset again.")
    shutil.rmtree(settings.upload_dir, ignore_errors=True)
    print("Deleted the local database and uploads.")


def main() -> None:
    if get_settings().auth_mode != "demo":
        raise RuntimeError("Demo seeding is disabled for hosted login.")
    parser = argparse.ArgumentParser(description="Create starting data for Dual Lens")
    parser.add_argument("--demo", action="store_true", help="add a hackathon with 6 demo submissions")
    parser.add_argument("--reset", action="store_true", help="delete the local SQLite data first")
    arguments = parser.parse_args()

    if arguments.reset:
        reset_local_data()
    if get_database().is_sqlite:
        create_tables()
    passwords: dict[UserRole, str] = {}
    with write_session() as db:
        users = seed_base(db, passwords)
        if arguments.demo:
            seed_demo(db, users)
        if passwords:
            print("New local accounts. Store these details privately. They are shown only once.")
            for role, password in passwords.items():
                print(f"  {role.value:<10} {users[role].email}  {password}")
        else:
            print("Existing logins unchanged.")


if __name__ == "__main__":
    main()
