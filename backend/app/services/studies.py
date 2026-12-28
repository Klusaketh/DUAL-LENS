"""Opt-in local experiments after verification. No writes to official results or evaluations."""
import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import advisory
from app.ai.factory import build_evaluators
from app.ai.input_package import EvaluationInputPackage
from app.config import get_settings
from app.files.release import has_held_file
from app.models import EvidencePackage, EvaluationJob, ModelStudy, Rubric, Submission, User, VerificationResult
from app.models.enums import AIProvider, JobStatus, SubmissionStatus
from app.schemas.common import display_score
from app.services import audit_service, output_validator
from app.services.evaluation_views import latest_job
from app.services.model_options import for_job
from app.services.package_builder import build_package
from app.utils.errors import InvalidStateError


def advisory_eligible(check: VerificationResult | None) -> bool:
    return bool(check and check.difference is not None and (
        check.difference > check.threshold or any(item["flagged"] for item in check.criterion_differences)
    ))


def _frozen(db: Session, sub: Submission, job: EvaluationJob) -> EvaluationInputPackage:
    stored = db.get(EvidencePackage, job.id)
    if not stored or stored.purged_at or has_held_file(sub):
        raise InvalidStateError("The original evidence is unavailable.")
    package = build_package(db, sub, db.get_one(Rubric, job.rubric_id), job.id).package
    if package.sha256() != job.input_package_hash or stored.markdown != package.markdown:
        raise InvalidStateError("The original evidence cannot be reproduced.")
    return package


def _reading(slot: str, outcome: output_validator.ValidationOutcome | None) -> dict:
    if outcome is None or not outcome.valid or outcome.calculated_total is None or any(
        not row.evidence for row in outcome.criteria
    ):
        return {"slot": slot, "total": None, "criteria": []}
    return {"slot": slot, "total": display_score(outcome.calculated_total),
            "criteria": [{"criterion": row.criterion_key, "score": display_score(row.score)}
                         for row in outcome.criteria]}


async def _repeat(settings, package: EvaluationInputPackage) -> list[dict]:
    if settings.ai_mode != "mock":
        raise InvalidStateError("Only scripted comparisons are enabled.")
    a, b = build_evaluators(settings)
    replies = await asyncio.gather(a.evaluate(package), b.evaluate(package))
    return [
        _reading(slot, output_validator.validate(reply, package, expected) if reply.ok else None)
        for slot, reply, expected in zip(("A", "B"), replies, (AIProvider.OPENAI, AIProvider.ANTHROPIC), strict=True)
    ]


def history(db: Session, submission_id: UUID) -> list[ModelStudy]:
    return list(db.scalars(select(ModelStudy).where(ModelStudy.submission_id == submission_id)
                           .order_by(ModelStudy.trial)))


def run(db: Session, user: User, sub: Submission, key: UUID, *, third: bool = False) -> list[dict]:
    if get_settings().ai_mode != "mock" or get_settings().deployment_mode != "local":
        raise InvalidStateError("Live studies are disabled until provider and cost approval.")
    sub = db.get_one(Submission, sub.id, with_for_update=True, populate_existing=True)
    if third and sub.status != SubmissionStatus.MANUAL_REVIEW_REQUIRED:
        raise InvalidStateError("This review is no longer open.")
    job = latest_job(db, sub)
    if not job or job.status != JobStatus.COMPLETED:
        raise InvalidStateError("Complete verification before running a study.")
    check = db.scalar(select(VerificationResult).where(VerificationResult.job_id == job.id))
    if not check or (third and not advisory_eligible(check)):
        raise InvalidStateError("This decision does not qualify for a study.")
    records = history(db, sub.id)
    for record in records:
        if (record.trial == 0) == third and (third or record.request_key == key):
            return record.readings
    trial = 0 if third else 1 + sum(record.trial > 0 for record in records)
    if trial > 5:
        raise InvalidStateError("The five repeat limit has been reached.")
    package = _frozen(db, sub, job)
    if third:
        answer = advisory.scripted_opinion(package)
        readings = [_reading("C", output_validator.validate_text(
            answer, package, output_validator.ValidationOutcome()))]
    else:
        readings = asyncio.run(_repeat(for_job(db, job), package))
    db.add(ModelStudy(submission_id=sub.id, job_id=job.id, performed_by=user.id,
                      request_key=key, trial=trial, readings=readings))
    audit_service.record(db, "ADVISORY_REQUESTED" if third else "CONSISTENCY_CHECKED",
                         "submission", sub.id, actor=user, hackathon_id=sub.hackathon_id,
                         details={"job_id": str(job.id), "trial": trial, "mode": "mock"})
    db.commit()
    return readings
