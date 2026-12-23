"""TC-VER-01 to TC-VER-16 (LLD 17.1): the decision rule, as a pure function."""

import uuid
from decimal import Decimal

import pytest

from app.models.enums import AIProvider, EvaluationStatus, VerificationDecision
from app.services.scoring_engine import auto_final_score
from app.services.verification_engine import CriterionSnapshot, EvalSnapshot, JobSnapshot, verify

ELIGIBLE = VerificationDecision.AUTO_FINALIZE_ELIGIBLE
MANUAL = VerificationDecision.MANUAL_REVIEW_REQUIRED
RUBRIC_ID = uuid.uuid4()
PACKAGE_HASH = "a" * 64
JOB = JobSnapshot(rubric_id=RUBRIC_ID, input_package_hash=PACKAGE_HASH)


def result_a(total: str | None, **changes: object) -> EvalSnapshot:
    return _snapshot(AIProvider.OPENAI, total, changes)


def result_b(total: str | None, **changes: object) -> EvalSnapshot:
    return _snapshot(AIProvider.ANTHROPIC, total, changes)


def _snapshot(provider: AIProvider, total: str | None, changes: dict) -> EvalSnapshot:
    fields = {
        "provider": provider,
        "status": EvaluationStatus.VALID,
        "rubric_id": RUBRIC_ID,
        "input_package_hash": PACKAGE_HASH,
        "calculated_total": None if total is None else Decimal(total),
    }
    return EvalSnapshot(**{**fields, **changes})


@pytest.mark.parametrize(
    ("total_a", "total_b", "decision", "difference", "final_score"),
    [
        pytest.param("90", "90", ELIGIBLE, "0", "90", id="TC-VER-01"),
        pytest.param("82", "85", ELIGIBLE, "3", "83.5", id="TC-VER-02"),
        pytest.param("80", "85", ELIGIBLE, "5", "82.5", id="TC-VER-03-exactly-5-is-allowed"),
        pytest.param("79", "85", MANUAL, "6", None, id="TC-VER-04"),
        pytest.param("78", "85", MANUAL, "7", None, id="TC-VER-05"),
        pytest.param("0", "85", MANUAL, "85", None, id="TC-VER-06"),
        pytest.param("85.0", "80.0", ELIGIBLE, "5.0", "82.5", id="TC-VER-07-A-higher-than-B"),
        pytest.param("80.5", "85.5", ELIGIBLE, "5.0", "83", id="TC-VER-08"),
        pytest.param("80", "85.5", MANUAL, "5.5", None, id="TC-VER-09"),
    ],
)
def test_difference_rule(
    total_a: str, total_b: str, decision: VerificationDecision, difference: str, final_score: str | None
) -> None:
    outcome = verify(result_a(total_a), result_b(total_b), JOB)

    assert outcome.decision == decision
    assert outcome.difference == Decimal(difference)
    assert outcome.threshold == Decimal("5")
    if decision == ELIGIBLE:
        assert outcome.reasons == []
        assert auto_final_score(outcome.total_a, outcome.total_b) == Decimal(final_score)
    else:
        assert outcome.reasons == ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"]


@pytest.mark.parametrize(
    ("evaluation_a", "evaluation_b", "reasons"),
    [
        pytest.param(None, result_b("85"), ["EVALUATION_A_MISSING"], id="TC-VER-10"),
        pytest.param(
            result_a("80"), result_b(None, status=EvaluationStatus.FAILED), ["EVALUATION_B_FAILED"], id="TC-VER-11"
        ),
        pytest.param(
            result_a(None, status=EvaluationStatus.VALIDATION_FAILED), result_b("85"),
            ["EVALUATION_A_INVALID"], id="TC-VER-12",
        ),
        pytest.param(
            result_a(None, status=EvaluationStatus.FAILED), result_b(None, status=EvaluationStatus.FAILED),
            ["EVALUATION_A_FAILED", "EVALUATION_B_FAILED"], id="TC-VER-13",
        ),
        pytest.param(
            result_a("85", provider=AIProvider.ANTHROPIC), result_b("85"),
            ["EVALUATION_A_PROVIDER_MISMATCH"], id="TC-VER-14",
        ),
        pytest.param(
            result_a("85"), result_b("85", rubric_id=uuid.uuid4()), ["EVALUATION_B_INPUT_MISMATCH"], id="TC-VER-15"
        ),
        pytest.param(
            result_a("85", input_package_hash="b" * 64), result_b("85"),
            ["EVALUATION_A_INPUT_MISMATCH"], id="different-input-package",
        ),
        pytest.param(
            result_a("85"), result_b("85", status=EvaluationStatus.RUNNING),
            ["EVALUATION_B_INVALID"], id="still-running",
        ),
        pytest.param(result_a(None), result_b("85"), ["EVALUATION_A_INVALID"], id="valid-but-no-total"),
    ],
)
def test_unusable_evaluations_are_never_finalized(
    evaluation_a: EvalSnapshot | None, evaluation_b: EvalSnapshot | None, reasons: list[str]
) -> None:
    outcome = verify(evaluation_a, evaluation_b, JOB)

    assert outcome.decision == MANUAL
    assert outcome.reasons == reasons
    assert outcome.difference is None
    assert outcome.criterion_differences == []


def test_tc_ver_16_criterion_flag_does_not_change_the_decision() -> None:
    evaluation_a = result_a("82", criteria=(
        CriterionSnapshot("innovation", Decimal("10"), Decimal("20")),
        CriterionSnapshot("technical_implementation", Decimal("22.5"), Decimal("25")),
    ))
    evaluation_b = result_b("85", criteria=(
        CriterionSnapshot("innovation", Decimal("20"), Decimal("20")),
        CriterionSnapshot("technical_implementation", Decimal("16.5"), Decimal("25")),
    ))

    outcome = verify(evaluation_a, evaluation_b, JOB)

    assert outcome.decision == ELIGIBLE
    assert outcome.criterion_differences == [
        {"criterion_key": "innovation", "score_a": "10.00", "score_b": "20.00",
         "difference": "10.00", "flagged": True},
        {"criterion_key": "technical_implementation", "score_a": "22.50", "score_b": "16.50",
         "difference": "6.00", "flagged": False},  # 6 is not more than 25% of 25 (6.25)
    ]


def test_suspected_prompt_injection_goes_to_a_human_even_when_scores_agree() -> None:
    job = JobSnapshot(RUBRIC_ID, PACKAGE_HASH, injection_suspected=True)
    outcome = verify(result_a("90"), result_b("90"), job)
    assert outcome.decision == MANUAL
    assert outcome.reasons == ["SUSPECTED_PROMPT_INJECTION"]


def test_interrupted_job_is_never_finalized() -> None:
    job = JobSnapshot(RUBRIC_ID, PACKAGE_HASH, interrupted=True)
    outcome = verify(result_a("90"), result_b("90"), job)
    assert outcome.decision == MANUAL
    assert outcome.reasons == ["JOB_INTERRUPTED"]


def test_rule_holds_for_every_possible_pair_of_totals() -> None:
    """All totals from 0 to 100 in steps of 0.5: eligible exactly when the difference is at most 5."""
    steps = range(0, 201)
    for half_a in steps:
        for half_b in steps:
            outcome = verify(result_a(str(Decimal(half_a) / 2)), result_b(str(Decimal(half_b) / 2)), JOB)
            assert (outcome.decision == ELIGIBLE) == (abs(half_a - half_b) <= 10)


def test_insufficient_evidence_prevents_finalize():
    outcome = verify(result_a("80", insufficient_evidence=True), result_b("80"), JOB)
    assert outcome.decision == MANUAL
    assert "INSUFFICIENT_EVIDENCE" in outcome.reasons


def test_provider_b_absent():
    assert verify(result_a("80"), None, JOB).reasons == ["EVALUATION_B_MISSING"]


def test_no_repository_evidence_requires_review():
    job = JobSnapshot(RUBRIC_ID, PACKAGE_HASH, repository_unverified=True)
    outcome = verify(result_a("86"), result_b("86"), job)
    assert outcome.decision == MANUAL and outcome.reasons == ["REPOSITORY_UNVERIFIED"]
