"""Checks one model output against the rubric and the extracted text (LLD section 8.1).

Runs separately for A and B. It never sees the other evaluator's result.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from pydantic import ValidationError
from rapidfuzz import fuzz

from app.ai.base import ProviderResult
from app.ai.input_package import EvaluationInputPackage, SourceSegment
from app.ai.schemas import CriterionResult, EvidenceItem, ModelEvaluationOutput
from app.models.enums import AIProvider

SCORE_STEP = Decimal("0.5")
MIN_MATCH_RATIO = 90.0  # percent (OD-08)
_SNAPSHOT_DATE = re.compile(r"-(\d{8}|\d{4}-\d{2}-\d{2})$")


@dataclass(frozen=True)
class EvidenceCheck:
    evidence: EvidenceItem
    is_verified: bool
    match_ratio: Decimal
    file_id: UUID | None = None
    matched_segment_id: UUID | None = None
    note: str | None = None  # LOCATION_MISMATCH: found in the file, but at another place


@dataclass
class CheckedCriterion:
    """A criterion result that belongs to the rubric and has a score inside the allowed range."""

    criterion_id: UUID
    criterion_key: str
    score: Decimal
    max_score: Decimal
    feedback: str
    evidence: list[EvidenceCheck]


@dataclass
class ValidationOutcome:
    errors: list[dict[str, str]] = field(default_factory=list)
    output: ModelEvaluationOutput | None = None
    criteria: list[CheckedCriterion] = field(default_factory=list)
    calculated_total: Decimal | None = None  # set only when there are no errors

    @property
    def valid(self) -> bool:
        return not self.errors

    def add_error(self, code: str, field_name: str, message: str) -> None:
        self.errors.append({"code": code, "field": field_name, "message": message})


# --- Evidence ------------------------------------------------------------------


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip().casefold()


def _similarity(excerpt: str, source: str) -> float:
    """How well the excerpt appears inside the source text, from 0 to 100."""
    if not excerpt or not source:
        return 0.0
    if excerpt in source:
        return 100.0
    if len(source) < len(excerpt):
        # partial_ratio would now search the short source inside the excerpt, so a tiny
        # segment such as "Team" would "confirm" any long excerpt that contains the word.
        return fuzz.ratio(excerpt, source)
    return fuzz.partial_ratio(excerpt, source)


class EvidenceChecker:
    """Looks for quotes in the text that was really sent to the models."""

    def __init__(self, segments: tuple[SourceSegment, ...]):
        self._files: dict[str, list[tuple[SourceSegment, str]]] = {}
        for segment in segments:
            entry = (segment, _normalise(segment.text))
            self._files.setdefault(_normalise(segment.file_name), []).append(entry)

    def check(self, evidence: EvidenceItem) -> EvidenceCheck:
        entries = self._files.get(_normalise(evidence.source_file))
        if not entries:
            return EvidenceCheck(evidence, False, Decimal("0.00"))
        excerpt = _normalise(evidence.excerpt)

        cited = [entry for entry in entries if entry[0].number == evidence.location]
        best, ratio = self._best_match(excerpt, cited)
        if ratio >= MIN_MATCH_RATIO:
            return self._found(evidence, best, ratio)

        best_elsewhere, ratio_elsewhere = self._best_match(excerpt, entries)
        if ratio_elsewhere >= MIN_MATCH_RATIO:
            return self._found(evidence, best_elsewhere, ratio_elsewhere, "LOCATION_MISMATCH")

        # A quote may run over several short paragraphs, so also try the whole file.
        whole_file = " ".join(text for _, text in entries)
        ratio_whole = _similarity(excerpt, whole_file)
        if ratio_whole >= MIN_MATCH_RATIO:
            return self._found(evidence, cited[0][0] if cited else entries[0][0], ratio_whole)

        best_ratio = max(ratio, ratio_elsewhere, ratio_whole)
        return EvidenceCheck(evidence, False, _percent(best_ratio), file_id=entries[0][0].file_id)

    @staticmethod
    def _best_match(
        excerpt: str, entries: list[tuple[SourceSegment, str]]
    ) -> tuple[SourceSegment | None, float]:
        best, best_ratio = None, 0.0
        for segment, text in entries:
            ratio = _similarity(excerpt, text)
            if ratio > best_ratio:
                best, best_ratio = segment, ratio
        return best, best_ratio

    @staticmethod
    def _found(
        evidence: EvidenceItem, segment: SourceSegment | None, ratio: float, note: str | None = None
    ) -> EvidenceCheck:
        assert segment is not None
        return EvidenceCheck(evidence, True, _percent(ratio), segment.file_id, segment.segment_id, note)


def _percent(ratio: float) -> Decimal:
    return Decimal(f"{ratio:.2f}")


# --- Validation ----------------------------------------------------------------


def is_same_model(configured: str, answered_by: str) -> bool:
    """For the name "model-5" a provider may answer with the exact version "model-5-2026-10-01"."""
    if _SNAPSHOT_DATE.search(configured):
        return configured == answered_by
    return configured.removesuffix("-latest") == _SNAPSHOT_DATE.sub("", answered_by)


def validate(
    result: ProviderResult, package: EvaluationInputPackage, expected_provider: AIProvider
) -> ValidationOutcome:
    """Collects all problems, not only the first one."""
    outcome = ValidationOutcome()
    if result.provider != expected_provider:
        outcome.add_error(
            "PROVIDER_MISMATCH", "provider", f"Expected {expected_provider}, got {result.provider}."
        )
    if result.answered_by is not None and not is_same_model(result.model_id, result.answered_by):
        # Without the names, because judges read this message and must not know the evaluators.
        outcome.add_error("MODEL_MISMATCH", "model", "The answer came from a different model than the configured one.")
    return validate_text(result.output_text or "", package, outcome)


def validate_text(text: str, package: EvaluationInputPackage, outcome: ValidationOutcome) -> ValidationOutcome:
    """Check rubric, evidence, precision and sum independently of the provider transport."""
    try:
        outcome.output = ModelEvaluationOutput.model_validate_json(text)
    except ValidationError as error:
        for item in error.errors(include_url=False, include_input=False):
            place = ".".join(str(part) for part in item["loc"]) or "output"
            outcome.add_error("SCHEMA_INVALID", place, item["msg"])
        return outcome

    output = outcome.output
    if output.rubric_version != package.rubric_version:
        outcome.add_error(
            "RUBRIC_VERSION_MISMATCH", "rubric_version",
            f"Expected version {package.rubric_version}, got {output.rubric_version}.",
        )
    _check_criteria(outcome, output, package)

    total = sum((criterion.score for criterion in output.criteria), Decimal(0))
    if output.total_score != total:
        outcome.add_error(
            "TOTAL_MISMATCH", "total_score",
            f"The model wrote {output.total_score}, but its criterion scores add up to {total}.",
        )
    if outcome.valid:
        outcome.calculated_total = total
    return outcome


def _check_criteria(
    outcome: ValidationOutcome, output: ModelEvaluationOutput, package: EvaluationInputPackage
) -> None:
    rubric = {criterion.criterion_key: criterion for criterion in package.criteria}
    checker = EvidenceChecker(package.segments)
    seen: set[str] = set()

    for result in output.criteria:
        key = result.criterion_id
        if key not in rubric:
            outcome.add_error("CRITERION_UNKNOWN", key, "This criterion is not in the rubric.")
            continue
        if key in seen:
            outcome.add_error("CRITERION_DUPLICATE", key, "This criterion appears more than once.")
            continue
        seen.add(key)

        maximum = rubric[key].max_score
        score_in_range = _check_score(outcome, result, maximum)
        evidence = _check_evidence(outcome, result, checker)
        if score_in_range:
            outcome.criteria.append(
                CheckedCriterion(rubric[key].criterion_id, key, result.score, maximum, result.feedback, evidence)
            )

    for key in rubric:
        if key not in seen:
            outcome.add_error("CRITERION_MISSING", key, "The model did not score this criterion.")


def _check_score(outcome: ValidationOutcome, result: CriterionResult, maximum: Decimal) -> bool:
    """Returns True when the score is inside the range and can be stored."""
    if result.maximum_score != maximum:
        outcome.add_error(
            "MAX_SCORE_MISMATCH", result.criterion_id,
            f"The rubric maximum is {maximum}, the model wrote {result.maximum_score}.",
        )
    if not 0 <= result.score <= maximum:
        outcome.add_error(
            "SCORE_OUT_OF_RANGE", result.criterion_id, f"{result.score} is not between 0 and {maximum}."
        )
        return False
    if result.score % SCORE_STEP != 0:
        outcome.add_error(
            "SCORE_STEP_INVALID", result.criterion_id, f"{result.score} is not a multiple of {SCORE_STEP}."
        )
        return False
    return True


def _check_evidence(
    outcome: ValidationOutcome, result: CriterionResult, checker: EvidenceChecker
) -> list[EvidenceCheck]:
    if not result.evidence and result.score != 0:
        outcome.add_error("EVIDENCE_MISSING", result.criterion_id, "No quote was given for this criterion.")
    checks = [checker.check(item) for item in result.evidence]
    for check in checks:
        if not check.is_verified:
            outcome.add_error(
                "EVIDENCE_NOT_FOUND", result.criterion_id,
                f"The quote was not found in the submitted documents (best match {check.match_ratio}%).",
            )
    return checks
