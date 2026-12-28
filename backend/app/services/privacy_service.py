"""Privacy: the notice, a copy of the own data, and deleting the own account."""

import uuid
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    FinalResult,
    Hackathon,
    HackathonEvaluator,
    PrototypeCredential,
    Submission,
    TeamMember,
    User,
)
from app.models.enums import UserRole
from app.models.submission import SubmissionConsent
from app.models.workspace import Certificate, Invitation, OrganizerRequest, StudentProfile
from app.security import sessions
from app.services import audit_service
from app.utils.errors import InvalidStateError
from app.utils.time import utc_now

# Change this whenever the text on the privacy page changes. Teams must then accept it again.
NOTICE_VERSION = "2026-12-27b"
DELETED_NAME = "Deleted user"
DELETED_ADDRESS = "@deleted.invalid"


def notice() -> dict[str, Any]:
    settings = get_settings()
    return {
        "version": NOTICE_VERSION,
        "institution": settings.institution_name or None,
        "contact": settings.privacy_contact or None,
        "retention_days": settings.retention_days,
        "ai_mode": settings.ai_mode,
    }


def export_data(db: Session, user: User) -> dict[str, Any]:
    """Account, teams, projects, agreements, certificates and invitations of one person. Results only after their release.

    The audit log is not part of it.
    """
    profile = db.get(StudentProfile, user.id)
    memberships = db.scalars(select(TeamMember).where(TeamMember.user_id == user.id)).all()
    return {
        "exported_at": utc_now(),
        "account": {
            "id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role,
            "created_at": user.created_at,
        },
        "student_profile": {
            "institution": profile.institution, "department": profile.department,
            "roll_number": profile.roll_number, "year": profile.year,
        } if profile else None,
        "teams": [_export_team(db, membership) for membership in memberships],
        "accepted_privacy_notices": [
            {"submission_id": row.submission_id, "version": row.notice_version, "at": row.created_at}
            for row in db.scalars(select(SubmissionConsent).where(SubmissionConsent.user_id == user.id))
        ],
        "certificates": [
            {"id": row.id, "event": row.event, "issued": row.created_at}
            for row in db.scalars(select(Certificate).where(Certificate.user_id == user.id))
        ],
        "judge_invitations": [
            {"hackathon_id": row.hackathon_id, "at": row.created_at, "accepted": row.accepted_by is not None}
            for row in db.scalars(select(Invitation).where(Invitation.email == user.email))
        ],
    }


def _export_team(db: Session, membership: TeamMember) -> dict[str, Any]:
    submission = db.scalar(select(Submission).where(Submission.team_id == membership.team_id))
    hackathon = db.get_one(Hackathon, membership.hackathon_id)
    data: dict[str, Any] = {"hackathon": hackathon.title, "role": membership.member_role, "joined_at": membership.created_at}
    if submission is None:
        return data
    data["project"] = {
        "title": submission.project_title, "description": submission.project_description,
        "problem": submission.problem_statement, "solution": submission.proposed_solution,
        "tech_stack": submission.tech_stack, "github_url": submission.github_url, "demo_url": submission.demo_url,
        "status": submission.status, "submitted_at": submission.submitted_at,
        "files": [
            {"name": file.original_filename, "size_bytes": file.size_bytes, "uploaded_at": file.created_at,
             "deleted_at": file.purged_at}
            for file in submission.active_files
        ],
    }
    if hackathon.results_released_at:
        final = db.scalar(select(FinalResult.final_score).where(FinalResult.submission_id == submission.id))
        data["project"]["final_score"] = str(final) if final is not None else None
    return data


def is_deleted(user: User) -> bool:
    return user.email.endswith(DELETED_ADDRESS)


def running_events(db: Session, user: User) -> int:
    """Hackathons without released results in which this person still has a part."""
    as_member = select(TeamMember.hackathon_id).where(TeamMember.user_id == user.id)
    as_judge = select(HackathonEvaluator.hackathon_id).where(HackathonEvaluator.user_id == user.id)
    return db.scalar(
        select(func.count()).select_from(Hackathon).where(
            Hackathon.results_released_at.is_(None),
            or_(Hackathon.id.in_(as_member), Hackathon.id.in_(as_judge), Hackathon.created_by == user.id),
        )
    ) or 0


def delete_account(db: Session, user: User) -> None:
    """Remove the person, keep the results. The row stays without name and e-mail, because
    scores, reviews and the audit log point to it and must never change."""
    if user.role == UserRole.ADMIN:
        raise InvalidStateError("An admin account cannot delete itself. Ask another admin to change your role first.")
    if running := running_events(db, user):
        raise InvalidStateError(
            "You are part of a hackathon whose results are not released yet. Delete your account after the release.",
            {"running_hackathons": running},
        )
    email = user.email
    hosted = get_settings().auth_mode == "supabase"
    own_tables = [StudentProfile, OrganizerRequest, Certificate]
    if not hosted:  # the database role of a hosted server cannot even open the table of the demo passwords
        own_tables.append(PrototypeCredential)
    for table in own_tables:
        db.execute(delete(table).where(table.user_id == user.id))
    sessions.end(db, user.id)
    hidden = f"deleted-{uuid.uuid4().hex}{DELETED_ADDRESS}"
    db.execute(update(Invitation).where(Invitation.email == email).values(email=hidden))
    user.email, user.full_name, user.is_active = hidden, DELETED_NAME, False
    db.flush()
    audit_service.record(db, "ACCOUNT_DELETED", "user", user.id, actor=user)
    if hosted:
        from app.security.hosted import delete_login

        delete_login(user.id)  # an error here leaves everything unchanged
    db.commit()
