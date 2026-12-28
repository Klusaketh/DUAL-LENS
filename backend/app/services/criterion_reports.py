"""Read-only event summaries. Match each score to its own final decision, never to a later attempt."""
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CriterionScore, Evaluation, FinalResult, Hackathon, ManualReviewScore, Rubric, RubricCriterion,
    Submission, SubmissionFile, VerificationResult,
)
from app.models.enums import EvaluationStatus, FinalSource
from app.schemas.common import display_score


def _mean(values: list[Decimal]) -> str:
    return display_score(sum(values, Decimal(0)) / len(values))


def criterion_report(db: Session, event: Hackathon) -> dict:
    """Separate rubric versions and show the denominator for every average."""
    event_ids = select(Submission.id).where(Submission.hackathon_id == event.id)
    criteria = db.execute(
        select(RubricCriterion, Rubric.version).join(Rubric, RubricCriterion.rubric_id == Rubric.id)
        .where(Rubric.hackathon_id == event.id).order_by(Rubric.version, RubricCriterion.display_order)
    ).all()
    formats = defaultdict(set)
    for submission_id, mime in db.execute(
        select(SubmissionFile.submission_id, SubmissionFile.detected_mime_type)
        .where(SubmissionFile.submission_id.in_(event_ids), SubmissionFile.is_active.is_(True))
    ):
        formats[submission_id].add(mime)

    human = {(review, cid): value for review, cid, value in db.execute(
        select(ManualReviewScore.manual_review_id, ManualReviewScore.criterion_id, ManualReviewScore.score)
        .join(FinalResult, FinalResult.manual_review_id == ManualReviewScore.manual_review_id)
        .where(FinalResult.submission_id.in_(event_ids))
    )}
    scored = defaultdict(dict)
    for eid, cid, value, provider, model in db.execute(
        select(Evaluation.id, CriterionScore.criterion_id, CriterionScore.score,
               Evaluation.provider, Evaluation.model_id)
        .join(CriterionScore, CriterionScore.evaluation_id == Evaluation.id)
        .where(Evaluation.submission_id.in_(event_ids), Evaluation.status == EvaluationStatus.VALID)
    ):
        scored[eid][cid] = (value, provider.value, model)

    finals = defaultdict(list)
    gaps = defaultdict(list)
    for final, check in db.execute(
        select(FinalResult, VerificationResult)
        .outerjoin(VerificationResult, VerificationResult.id == FinalResult.verification_result_id)
        .where(FinalResult.submission_id.in_(event_ids))
    ):
        a = scored[check.evaluation_a_id] if check else {}
        b = scored[check.evaluation_b_id] if check else {}
        if final.source == FinalSource.AUTO:
            for cid in a.keys() & b.keys():
                finals[cid].append((a[cid][0] + b[cid][0]) / 2)
            continue
        types = formats[final.submission_id]
        group = "Mixed files" if len(types) > 1 else _format(next(iter(types), ""))
        for criterion, _ in criteria:
            cid = criterion.id
            judge = human.get((final.manual_review_id, cid))
            if judge is None:
                continue
            finals[cid].append(judge)
            for pair in (a, b):
                if cid in pair:
                    value, provider, model = pair[cid]
                    gaps[cid, provider, model, group].append(value - judge)

    by_id = {c.id: (c.name, version) for c, version in criteria}
    return {
        "by_criterion": [
            {"name": c.name, "version": version, "maximum": display_score(c.max_score),
             "count": len(finals[c.id]), "average": _mean(finals[c.id]),
             "lowest": display_score(min(finals[c.id])), "highest": display_score(max(finals[c.id]))}
            for c, version in criteria if finals[c.id]
        ],
        "judge_comparisons": [
            {"name": by_id[cid][0], "version": by_id[cid][1], "provider": provider, "model": model,
             "group": group, "count": len(values), "mean_difference": _mean(values),
             "mean_absolute_difference": _mean([abs(n) for n in values])}
            for (cid, provider, model, group), values in sorted(gaps.items()) if cid in by_id
        ],
    }


def _format(mime: str) -> str:
    for key, label in (("pdf", "PDF"), ("wordprocessing", "Word"), ("presentation", "Slides"), ("zip", "ZIP")):
        if key in mime:
            return label
    return "Other" if mime else "No files"
