"""TC-VAL-01 to TC-VAL-12 (LLD 17.2): checking one model output."""

import dataclasses
import json
from decimal import Decimal
from typing import Any

import pytest

from app.ai.input_package import EvaluationInputPackage
from app.ai.schemas import EvidenceItem
from app.models.enums import AIProvider
from app.services.output_validator import EvidenceChecker, ValidationOutcome, validate
from tests.helpers import good_output, make_package, provider_result


@pytest.fixture
def package() -> EvaluationInputPackage:
    return make_package()


@pytest.fixture
def output(package: EvaluationInputPackage) -> dict[str, Any]:
    return good_output(package)


def check(output: Any, package: EvaluationInputPackage) -> ValidationOutcome:
    return validate(provider_result(output), package, AIProvider.OPENAI)


def codes(outcome: ValidationOutcome) -> set[str]:
    assert not outcome.valid
    assert outcome.calculated_total is None  # an invalid output never gets a usable total
    return {error["code"] for error in outcome.errors}


def test_good_output_is_valid_and_the_total_is_recalculated(output: dict, package: EvaluationInputPackage) -> None:
    outcome = check(output, package)
    assert outcome.errors == []
    assert outcome.calculated_total == Decimal("82")
    assert len(outcome.criteria) == 6


@pytest.mark.parametrize(
    "bad_output", ["I would give 90 points.", "", "[]", '{"total_score": 90}', '{"rubric_version": "one"}']
)
def test_tc_val_01_not_json_or_wrong_structure(bad_output: str, package: EvaluationInputPackage) -> None:
    assert codes(check(bad_output, package)) == {"SCHEMA_INVALID"}


def test_tc_val_02_missing_criterion(output: dict, package: EvaluationInputPackage) -> None:
    removed = output["criteria"].pop()
    output["total_score"] -= removed["score"]  # the total still fits, only the criterion is missing
    assert codes(check(output, package)) == {"CRITERION_MISSING"}


def test_tc_val_03_duplicate_criterion(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"].append(output["criteria"][0])
    output["total_score"] += output["criteria"][0]["score"]
    assert codes(check(output, package)) == {"CRITERION_DUPLICATE"}


def test_tc_val_04_unknown_criterion(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"].append({**output["criteria"][0], "criterion_id": "teamwork"})
    output["total_score"] += output["criteria"][0]["score"]
    assert codes(check(output, package)) == {"CRITERION_UNKNOWN"}


@pytest.mark.parametrize("score", [26, 25.5, -1, -0.5])
def test_tc_val_05_score_out_of_range(score: float, output: dict, package: EvaluationInputPackage) -> None:
    output["total_score"] += score - output["criteria"][1]["score"]
    output["criteria"][1]["score"] = score  # technical implementation, maximum 25
    assert codes(check(output, package)) == {"SCORE_OUT_OF_RANGE"}


def test_tc_val_06_score_is_not_a_half_step(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"][0]["score"] = 17.3
    output["total_score"] = 82.8
    assert codes(check(output, package)) == {"SCORE_STEP_INVALID"}


def test_tc_val_07_wrong_total(output: dict, package: EvaluationInputPackage) -> None:
    output["total_score"] = 90
    assert codes(check(output, package)) == {"TOTAL_MISMATCH"}


def test_tc_val_08_wrong_rubric_version(output: dict, package: EvaluationInputPackage) -> None:
    output["rubric_version"] = 2
    assert codes(check(output, package)) == {"RUBRIC_VERSION_MISMATCH"}


def test_tc_val_09_criterion_without_evidence(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"][2]["evidence"] = []
    assert codes(check(output, package)) == {"EVIDENCE_MISSING"}


def test_tc_val_10_invented_quote(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"][0]["evidence"][0]["excerpt"] = "A study with 12,000 users proved a success rate of 99.7 percent."
    outcome = check(output, package)
    assert codes(outcome) == {"EVIDENCE_NOT_FOUND"}
    assert outcome.criteria[0].evidence[0].is_verified is False  # kept, so the human can see it


def test_tc_val_11_right_quote_wrong_page(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"][0]["evidence"][0] = {
        "source_file": "report.pdf", "location": 4, "excerpt": package.segments[4].text[:60],
    }
    outcome = check(output, package)
    assert outcome.valid
    evidence = outcome.criteria[0].evidence[0]
    assert evidence.is_verified
    assert evidence.note == "LOCATION_MISMATCH"
    assert evidence.matched_segment_id == package.segments[4].segment_id


def test_tc_val_12_model_cannot_claim_another_provider(output: dict, package: EvaluationInputPackage) -> None:
    output["provider"] = "anthropic"
    result = provider_result(output, AIProvider.OPENAI)
    assert codes(validate(result, package, AIProvider.OPENAI)) == {"SCHEMA_INVALID"}
    assert result.provider == AIProvider.OPENAI


def test_result_from_the_wrong_adapter_is_refused(output: dict, package: EvaluationInputPackage) -> None:
    result = provider_result(output, AIProvider.ANTHROPIC)
    assert codes(validate(result, package, AIProvider.OPENAI)) == {"PROVIDER_MISMATCH"}


@pytest.mark.parametrize(("configured", "answered_by", "same"), [
    ("model-5", "model-5", True),
    ("model-5", "model-5-2026-10-01", True),  # the exact version of the configured name
    ("model-5", "model-5-20261001", True),
    ("model-5-latest", "model-5-20261001", True),
    ("model-5-20261001", "model-5-20261001", True),
    ("model-5-20261001", "model-5-20260101", False),
    ("model-5", "model-5-mini", False),
    ("model-5", "model-5-mini-2026-10-01", False),
    ("model-5", "model-4", False),
])
def test_the_answer_must_come_from_the_configured_model(
    configured: str, answered_by: str, same: bool, output: dict, package: EvaluationInputPackage
) -> None:
    result = dataclasses.replace(provider_result(output), model_id=configured, answered_by=answered_by)
    outcome = validate(result, package, AIProvider.OPENAI)
    if same:
        assert outcome.valid and outcome.calculated_total == 82
        return
    assert codes(outcome) == {"MODEL_MISMATCH"}
    message = outcome.errors[0]["message"]  # judges read it, and it must not tell them who the evaluators are
    assert configured not in message and answered_by not in message


def test_changed_maximum_score(output: dict, package: EvaluationInputPackage) -> None:
    output["criteria"][0]["maximum_score"] = 50
    assert codes(check(output, package)) == {"MAX_SCORE_MISMATCH"}


def test_all_problems_are_collected(output: dict, package: EvaluationInputPackage) -> None:
    output["rubric_version"] = 9
    output["criteria"][0]["score"] = 99
    output["criteria"][1]["evidence"] = []
    output["criteria"].pop()
    assert codes(check(output, package)) == {
        "RUBRIC_VERSION_MISMATCH", "SCORE_OUT_OF_RANGE", "EVIDENCE_MISSING", "CRITERION_MISSING", "TOTAL_MISMATCH",
    }


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e400", "true", "null", '"many"'])
def test_strange_numbers_are_refused(number: str, output: dict, package: EvaluationInputPackage) -> None:
    text = json.dumps(output).replace('"score": 16.5', f'"score": {number}')
    assert not check(text, package).valid


# --- Evidence matching ---------------------------------------------------------


def find(excerpt: str, pages: tuple[str, ...], location: int = 1, source_file: str = "report.pdf") -> bool:
    evidence = EvidenceItem(source_file=source_file, location=location, excerpt=excerpt)
    return EvidenceChecker(make_package(pages).segments).check(evidence).is_verified


def test_line_breaks_capitals_and_one_typo_do_not_matter() -> None:
    pages = ("The sensor boards publish\none reading every ten seconds over MQTT.",)
    assert find("the sensor boards publish one reading every ten seconds", pages)
    assert find("The sensor boards publish one reading evry ten seconds", pages)


def test_quote_may_run_over_several_paragraphs() -> None:
    pages = ("Our goals:", "save energy in every room", "and show the result to everyone")
    assert find("save energy in every room and show the result to everyone", pages, location=2)


def test_tiny_segment_does_not_confirm_a_long_invented_quote() -> None:
    """A page that contains only "Team" must not match every quote with the word "team"."""
    pages = ("Team", "Short text about something else entirely.")
    assert not find("Our team won three international awards for this outstanding product", pages)


def test_quote_must_come_from_the_cited_file() -> None:
    pages = ("The sensor boards publish one reading every ten seconds.",)
    assert not find("The sensor boards publish one reading", pages, source_file="other.pdf")
    assert find("The sensor boards publish one reading", pages, source_file="REPORT.PDF")


def test_zero_without_quote_is_valid_but_requires_review():
    from tests.helpers import good_output, make_package, provider_result
    from app.services.output_validator import validate
    from app.models.enums import AIProvider

    package = make_package()
    output = good_output(package)
    output["total_score"] -= output["criteria"][0]["score"]
    output["criteria"][0].update(score=0, evidence=[])
    outcome = validate(provider_result(output), package, AIProvider.OPENAI)
    assert outcome.valid, outcome.errors
    assert not outcome.criteria[0].evidence
