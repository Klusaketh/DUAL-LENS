"""The decision rule of Dual Lens. Plain deterministic Python: no AI, no database, no network.

Auto-finalization is allowed only when BOTH evaluations are valid AND
abs(total_A - total_B) <= 5 (inclusive). Everything else goes to a human.

The limit of 5 marks is an approved rule of the competition, not a setting. It is a constant in
the code and a check in the database. No variable, request or admin page can change it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.config import MARKS_LIMIT
from app.models.enums import AIProvider, EvaluationStatus, VerificationDecision

ENGINE_VERSION = "2.1.0"
THRESHOLD = MARKS_LIMIT
CRITERION_FLAG_SHARE = Decimal("0.25")  # OD-09


@dataclass(frozen=True)
class CriterionSnapshot:
    criterion_key: str
    score: Decimal
    max_score: Decimal


@dataclass(frozen=True)
class EvalSnapshot:
    """The facts about one stored evaluation that matter for the decision."""

    provider: AIProvider
    status: EvaluationStatus
    rubric_id: UUID
    input_package_hash: str
    calculated_total: Decimal | None
    criteria: tuple[CriterionSnapshot, ...] = ()
    insufficient_evidence: bool = False


@dataclass(frozen=True)
class JobSnapshot:
    rubric_id: UUID
    input_package_hash: str
    repository_unverified: bool = False
    injection_suspected: bool = False
    interrupted: bool = False  # the server stopped during the job
    sanitization_failed: bool = False  # secrets could not be removed, so nothing was sent
    file_held: bool = False  # the virus check found something in a document, so nothing was sent


@dataclass(frozen=True)
class VerificationOutcome:
    decision: VerificationDecision
    reasons: list[str]
    total_a: Decimal | None
    total_b: Decimal | None
    difference: Decimal | None
    threshold: Decimal
    criterion_differences: list[dict[str, Any]]
    engine_version: str = ENGINE_VERSION


def check_rule() -> None:
    """Called when a program starts. A server with another limit must not run."""
    if not isinstance(THRESHOLD, Decimal) or THRESHOLD != Decimal("5"):
        raise RuntimeError("The limit of 5 marks was changed. It is an approved rule of the competition.")


def _problem_with(
    slot: str, evaluation: EvalSnapshot | None, expected: AIProvider, job: JobSnapshot
) -> str | None:
    """The reason why this evaluation cannot be used, or None when it is fine."""
    if evaluation is None:
        return f"EVALUATION_{slot}_MISSING"
    if evaluation.status == EvaluationStatus.FAILED:
        return f"EVALUATION_{slot}_FAILED"
    if evaluation.status != EvaluationStatus.VALID or evaluation.calculated_total is None:
        return f"EVALUATION_{slot}_INVALID"
    if evaluation.provider != expected:
        return f"EVALUATION_{slot}_PROVIDER_MISMATCH"
    if evaluation.rubric_id != job.rubric_id or evaluation.input_package_hash != job.input_package_hash:
        return f"EVALUATION_{slot}_INPUT_MISMATCH"
    return None


def verify(
    eval_a: EvalSnapshot | None, eval_b: EvalSnapshot | None, job: JobSnapshot
) -> VerificationOutcome:
    problems = (
        _problem_with("A", eval_a, AIProvider.OPENAI, job),
        _problem_with("B", eval_b, AIProvider.ANTHROPIC, job),
    )
    reasons = [problem for problem in problems if problem]

    total_a = eval_a.calculated_total if eval_a and not problems[0] else None
    total_b = eval_b.calculated_total if eval_b and not problems[1] else None
    difference: Decimal | None = None
    criterion_differences: list[dict[str, Any]] = []

    if eval_a and eval_b and total_a is not None and total_b is not None:
        difference = abs(total_a - total_b)  # exact, because both are Decimal
        criterion_differences = compare_criteria(eval_a.criteria, eval_b.criteria)
        if difference > THRESHOLD:
            reasons.append("SCORE_DIFFERENCE_EXCEEDS_THRESHOLD")
    if any(item and item.insufficient_evidence for item in (eval_a, eval_b)):
        reasons.append("INSUFFICIENT_EVIDENCE")
    if job.repository_unverified:
        reasons.append("REPOSITORY_UNVERIFIED")
    if job.injection_suspected:
        reasons.append("SUSPECTED_PROMPT_INJECTION")
    if job.interrupted:
        reasons.append("JOB_INTERRUPTED")
    if job.sanitization_failed:
        reasons.append("SANITIZATION_FAILED")
    if job.file_held:
        reasons.append("FILE_HELD")

    # The safe answer is the default. Every condition must hold to leave it.
    decision = VerificationDecision.MANUAL_REVIEW_REQUIRED
    if not reasons and difference is not None and difference <= THRESHOLD:
        decision = VerificationDecision.AUTO_FINALIZE_ELIGIBLE
    return VerificationOutcome(
        decision, reasons, total_a, total_b, difference, THRESHOLD, criterion_differences
    )


def compare_criteria(
    criteria_a: Sequence[CriterionSnapshot], criteria_b: Sequence[CriterionSnapshot]
) -> list[dict[str, Any]]:
    """Shows where A and B disagree. For visibility only: it never changes the decision."""
    scores_b = {criterion.criterion_key: criterion.score for criterion in criteria_b}
    differences = []
    for criterion in criteria_a:
        score_b = scores_b.get(criterion.criterion_key)
        if score_b is None:
            continue
        difference = abs(criterion.score - score_b)
        differences.append({
            "criterion_key": criterion.criterion_key,
            "score_a": f"{criterion.score:.2f}",
            "score_b": f"{score_b:.2f}",
            "difference": f"{difference:.2f}",
            "flagged": difference > CRITERION_FLAG_SHARE * criterion.max_score,
        })
    return differences
