"""Reports for organizers, evaluators and students."""

import csv
import io
from uuid import UUID
from collections import Counter
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, load_only

from app.models import (
    Evaluation, FinalResult, Hackathon, ManualReview, Rubric, Submission, VerificationResult,
)
from app.models.enums import EvaluationStatus, FinalSource, SubmissionStatus
from app.models.submission import RepositorySnapshot
from app.schemas.common import display_score
from app.services.criterion_reports import criterion_report
from app.services.redaction import redactor_for
from app.schemas.evaluations import FinalCriterionOut, HackathonReport, StudentReport, StudentFeedback, SubmissionRow
from app.services.evaluation_views import evaluation_pair, latest_job, latest_verification
from app.utils.errors import NotFoundError


def _submission_rows(db: Session, hackathon: Hackathon, submissions: list[Submission]) -> list[SubmissionRow]:
    """The organizer's page asks for this every few seconds, so there is one query per table, not per project."""
    ids = select(Submission.id).where(Submission.hackathon_id == hackathon.id)
    # Oldest first: the newest verification of a project replaces the earlier ones.
    verifications = {row.submission_id: row for row in db.scalars(
        select(VerificationResult).where(VerificationResult.submission_id.in_(ids)).order_by(VerificationResult.created_at)
    )}
    finals = {row.submission_id: row for row in db.scalars(
        select(FinalResult).where(FinalResult.submission_id.in_(ids))
    )}
    reviews = {submission_id: review_id for submission_id, review_id in db.execute(
        select(ManualReview.submission_id, ManualReview.id).where(ManualReview.submission_id.in_(ids))
        .order_by(ManualReview.created_at)
    )}
    captured = set(db.scalars(select(RepositorySnapshot.submission_id).where(RepositorySnapshot.submission_id.in_(ids))))
    rows = []
    for submission in submissions:
        verification, final = verifications.get(submission.id), finals.get(submission.id)
        rows.append(SubmissionRow(
            submission_id=submission.id,
            team_name=submission.team.name,
            project_title=submission.project_title,
            status=submission.status,
            total_a=verification.total_a if verification else None,
            total_b=verification.total_b if verification else None,
            difference=verification.difference if verification else None,
            decision=verification.decision if verification else None,
            reasons=verification.reasons if verification else [],
            final_score=final.final_score if final else None,
            source=final.source if final else None,
            review_id=reviews.get(submission.id),
            has_links=bool(submission.github_url or submission.demo_url),
            links_captured=submission.id in captured,
        ))
    return rows


def hackathon_report(db: Session, hackathon: Hackathon) -> HackathonReport:
    submissions = list(
        db.scalars(
            select(Submission).where(Submission.hackathon_id == hackathon.id)
            .options(joinedload(Submission.team)).order_by(Submission.created_at)
        )
    )
    counts = Counter(submission.status for submission in submissions)

    def evaluations_with(status: EvaluationStatus) -> int:
        query = (
            select(func.count())
            .select_from(Evaluation)
            .join(Submission, Evaluation.submission_id == Submission.id)
            .where(Submission.hackathon_id == hackathon.id, Evaluation.status == status)
        )
        return db.scalar(query) or 0

    return HackathonReport(
        hackathon_id=hackathon.id,
        total_submissions=len(submissions),
        **{status.value: counts[status] for status in SubmissionStatus},
        evaluations_failed=evaluations_with(EvaluationStatus.FAILED),
        evaluations_validation_failed=evaluations_with(EvaluationStatus.VALIDATION_FAILED),
        submissions=_submission_rows(db, hackathon, submissions),
    )


def csv_safe(text: str) -> str:
    """Excel would run a cell that starts with one of these characters as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def hackathon_csv(db: Session, hackathon: Hackathon, selected: set[UUID] | None = None) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["team", "project", "status", "total_a", "total_b", "difference", "decision",
                     "final_score", "source"])
    rows = hackathon_report(db, hackathon).submissions
    if selected is not None:
        rows = [row for row in rows if row.submission_id in selected]
        if len(rows) != len(selected):
            raise NotFoundError("One or more projects are unavailable for this event.")
    for row in rows:
        numbers = [row.total_a, row.total_b, row.difference]
        writer.writerow([
            csv_safe(row.team_name), csv_safe(row.project_title), row.status,
            *("" if number is None else number for number in numbers),
            row.decision or "", "" if row.final_score is None else row.final_score, row.source or "",
        ])
    return buffer.getvalue()


def final_criteria(db: Session, submission: Submission) -> list[FinalCriterionOut]:
    """Final score per criterion: the human's scores, or the mean of A and B. Empty if not final."""
    final = db.scalar(select(FinalResult).where(FinalResult.submission_id == submission.id))
    if final is None:
        return []
    scores: dict[object, Decimal]
    if final.source == FinalSource.MANUAL:
        review = db.get_one(ManualReview, final.manual_review_id)
        scores = {row.criterion_id: row.score for row in review.scores}
    else:
        evaluation_a, evaluation_b = evaluation_pair(latest_job(db, submission))
        assert evaluation_a is not None and evaluation_b is not None
        scores_b = {row.criterion_id: row.score for row in evaluation_b.criterion_scores}
        scores = {
            row.criterion_id: (row.score + scores_b[row.criterion_id]) / 2
            for row in evaluation_a.criterion_scores
        }
    return [
        FinalCriterionOut(
            criterion_key=criterion.criterion_key,
            name=criterion.name,
            max_score=criterion.max_score,
            final_score=scores[criterion.id],
        )
        for criterion in db.get_one(Rubric, submission.rubric_id).criteria
    ]


def student_report(db: Session, submission: Submission, include_feedback: bool = False) -> StudentReport:
    """Only after the release, and without any internal data (OD-16)."""
    final = db.scalar(select(FinalResult).where(FinalResult.submission_id == submission.id))
    if submission.hackathon.results_released_at is None or final is None:
        raise NotFoundError("There is no released result for this submission.")
    valid = [
        evaluation for evaluation in evaluation_pair(latest_job(db, submission))
        if evaluation and evaluation.status == EvaluationStatus.VALID
    ]
    # dict.fromkeys removes sentences that both evaluators wrote, and keeps the order.
    clean = redactor_for(submission)
    notes = StudentReport(
        project_title=submission.project_title,
        final_score_display=display_score(final.final_score),
        criteria=final_criteria(db, submission),
        strengths=list(dict.fromkeys(clean.for_judges(text for evaluation in valid for text in evaluation.strengths))),
        recommendations=list(dict.fromkeys(clean.for_judges(text for evaluation in valid for text in evaluation.recommendations))),
    )

    if not include_feedback:
        return notes
    review = db.get(ManualReview, final.manual_review_id) if final.manual_review_id else None
    missing = {row.criterion_id: row.criterion.name for evaluation in valid
               for row in evaluation.criterion_scores if not row.evidence}
    return StudentFeedback(
        **notes.model_dump(),
        weaknesses=list(dict.fromkeys(clean.for_judges(text for e in valid for text in e.weaknesses))),
        missing_evidence=sorted(missing.values()),
        judge_feedback=review.student_feedback if review else None,
    )


def estimate_usd(provider: str, model: str, incoming: int | None, outgoing: int | None) -> str | None:
    from app.config import get_settings

    prices = get_settings().model_prices_usd.get(f"{provider}:{model}")
    if not prices or incoming is None or outgoing is None or model.startswith("mock-"):
        return None
    if any(not rate.is_finite() or rate < 0 for rate in prices):
        return None
    total = (incoming * prices[0] + outgoing * prices[1]) / Decimal(1000000)
    return f"{total:.6f}"


def event_metrics(db: Session, hackathon: Hackathon) -> dict:
    """Agreement uses comparable latest pairs. Usage includes previous attempts."""
    from app.models.submission import Appeal
    from app.models import VerificationResult

    pairs = {}
    for row in db.scalars(select(VerificationResult).join(Submission)
                          .where(Submission.hackathon_id == hackathon.id)
                          .order_by(VerificationResult.created_at)):
        pairs[row.submission_id] = row
    comparable = [row for row in pairs.values() if row.difference is not None]
    agreed = sum(row.difference <= row.threshold for row in comparable)
    usage = db.execute(
        select(Evaluation.provider, Evaluation.model_id, func.count(Evaluation.id),
               func.count(Evaluation.input_tokens), func.count(Evaluation.output_tokens),
               func.sum(Evaluation.input_tokens),
               func.sum(Evaluation.output_tokens), func.avg(Evaluation.latency_ms))
        .join(Submission, Submission.id == Evaluation.submission_id)
        .where(Submission.hackathon_id == hackathon.id).group_by(Evaluation.provider, Evaluation.model_id)
    )
    from app.services.model_options import rate_history, recorded_cost
    history = rate_history(db)
    costs = {}
    usage_rows = (select(Evaluation).options(load_only(
        Evaluation.provider, Evaluation.model_id, Evaluation.input_tokens, Evaluation.output_tokens, Evaluation.created_at
    )).join(Submission, Submission.id == Evaluation.submission_id).where(Submission.hackathon_id == hackathon.id))
    for evaluation in db.scalars(usage_rows):
        key = evaluation.provider, evaluation.model_id
        cost = recorded_cost(history, evaluation)
        previous = costs.get(key, Decimal(0))
        costs[key] = None if previous is None or cost is None else previous + cost
    appeals = db.execute(select(Appeal, Submission).join(Submission)
                         .where(Submission.hackathon_id == hackathon.id, Appeal.response.is_(None)))
    return {
        **criterion_report(db, hackathon),
        "comparable": len(comparable), "agreed": agreed,
        "agreement_percent": display_score(Decimal(agreed * 100) / len(comparable)) if comparable else None,
        "flags": dict(Counter(reason for row in pairs.values() for reason in row.reasons)),
        "models": [{"provider": provider, "model": model, "attempts": count,
                    "input": incoming if n_in == count else None, "output": outgoing if n_out == count else None,
                    "estimated_usd": f"{costs[provider, model]:.6f}" if costs.get((provider, model)) is not None else None,
                    "average_ms": int(latency) if latency is not None else None}
                   for provider, model, count, n_in, n_out, incoming, outgoing, latency in usage],
        "appeals": [{"id": item.id, "title": item.project_title, "reason": appeal.reason} for appeal, item in appeals],
    }
