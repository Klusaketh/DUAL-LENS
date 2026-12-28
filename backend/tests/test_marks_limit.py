"""The limit of 5 marks is an approved rule. Nothing outside the code can change it."""

import json
import uuid
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from pydantic import ValidationError
from sqlalchemy import select, text

from app.ai.mock_provider import register_scripts
from app.ai.mock_scripts import MockScript, scores
from app.config import Settings, get_settings
from app.database.session import read_session, write_session
from app.main import app
from app.models import EvaluationJob, FinalResult, VerificationResult
from app.models.enums import JobStatus
from app.services import verification_engine
from app.services.evaluation_orchestrator import recover_interrupted_jobs
from tests.fake_providers import claude_reply, http_error, install, openai_reply
from tests.helpers import HUMAN_SCORES, World, error_code, good_output, idempotency, make_package
from tests.postgres import owner_session

API = "/api/v1"
# Six criteria with at most 20, 25, 20, 15, 10 and 10 marks.
SCORES = {
    78: scores("16", "20", "16", "11", "8", "7"),
    79.5: scores("16", "20", "16", "12", "8", "7.5"),
    80: scores("16", "20", "16", "12", "8", "8"),
    85: scores("17", "21", "17", "13", "8.5", "8.5"),
    90: scores("18", "22.5", "18", "13.5", "9", "9"),
}


def evaluated_with(world: World, total_a: float, total_b: float) -> str:
    title = f"Totals {total_a} and {total_b}"
    register_scripts(title, MockScript(SCORES[total_a]), MockScript(SCORES[total_b]))
    return world.evaluated(title)


@pytest.mark.parametrize(
    ("total_a", "total_b", "final"),
    [(80, 85, "82.500"), (85, 80, "82.500"), (90, 90, "90.000"), (79.5, 85, None), (78, 85, None)],
)
def test_the_approved_rule_through_the_whole_program(
    world: World, total_a: float, total_b: float, final: str | None
) -> None:
    submission_id = evaluated_with(world, total_a, total_b)
    result = world.verification(submission_id)
    assert (Decimal(result["total_a"]), Decimal(result["total_b"]), result["threshold"]) == (total_a, total_b, "5.00")
    if final is None:
        assert (result["decision"], result["final_result"]) == ("manual_review_required", None)
        assert result["reasons"] == ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"]
        return
    assert (result["decision"], result["reasons"]) == ("auto_finalize_eligible", [])
    assert result["final_result"]["final_score"] == final
    with read_session() as db:
        stored = db.scalars(select(FinalResult.final_score)).one()
        assert isinstance(stored, Decimal) and stored == Decimal(final)


# --- The seven cases that every release must pass (docs/SECURITY_TEST_PLAN.md, section 6) ---------------


def answer(total: float, criteria: int = 6) -> str:
    """What a model writes for these totals, with quotes from the real documents."""
    output = good_output(make_package())
    for criterion, score in zip(output["criteria"], SCORES[total].values(), strict=True):
        criterion["score"] = float(score)
    return json.dumps({**output, "criteria": output["criteria"][:criteria], "total_score": total})


def cut_off_a() -> httpx2.Response:
    return openai_reply(answer(80)[:200], status="incomplete", incomplete_details={"reason": "max_output_tokens"})


@pytest.mark.parametrize(("answer_a", "answer_b", "final", "reasons"), [
    pytest.param(80, 85, "82.500", [], id="80-85"),
    pytest.param(85, 80, "82.500", [], id="85-80"),
    pytest.param(78, 85, None, ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"], id="78-85"),
    pytest.param(90, 90, "90.000", [], id="90-90"),
    pytest.param(85, http_error(400), None, ["EVALUATION_B_FAILED"], id="valid-failed"),
    pytest.param("not JSON", 85, None, ["EVALUATION_A_INVALID"], id="invalid-valid"),
    pytest.param(cut_off_a(), claude_reply("{", stop_reason="max_tokens"), None,
                 ["EVALUATION_A_FAILED", "EVALUATION_B_FAILED"], id="incomplete-incomplete"),
])
def test_the_seven_mandatory_cases_with_the_real_adapters(
    world: World, monkeypatch: pytest.MonkeyPatch, answer_a: Any, answer_b: Any, final: str | None, reasons: list[str]
) -> None:
    monkeypatch.setenv("AI_MODE", "real")
    get_settings.cache_clear()
    for server, reply, value in zip(install(monkeypatch), (openai_reply, claude_reply), (answer_a, answer_b), strict=True):
        text = answer(value) if isinstance(value, int) else value
        server.answers = [reply(text) if isinstance(text, str) else text]
    submission_id = world.evaluated("Mandatory case")
    result = world.verification(submission_id)
    assert result["reasons"] == reasons
    if final is None:
        assert result["decision"] == "manual_review_required" and result["final_result"] is None
        assert world.submission(submission_id)["status"] == "manual_review_required"
    else:
        assert result["decision"] == "auto_finalize_eligible" and result["final_result"]["final_score"] == final
        assert world.submission(submission_id)["status"] == "auto_finalized"


@pytest.mark.parametrize(("answer_a", "reason"), [
    pytest.param(answer(85, criteria=5), "EVALUATION_A_INVALID", id="one-criterion-missing"),
    pytest.param(answer(85).replace("timetable", "calendar"), "EVALUATION_A_INVALID", id="invented-quotes"),
    pytest.param(openai_reply(answer(85), status="incomplete", incomplete_details={"reason": "max_output_tokens"}),
                 "EVALUATION_A_FAILED", id="marked-as-incomplete"),
    pytest.param(openai_reply(answer(85), model="another-model"), "EVALUATION_A_INVALID", id="another-model"),
    pytest.param(openai_reply(answer(79.5)), "SCORE_DIFFERENCE_EXCEEDS_THRESHOLD", id="5.5-marks-apart"),
])
def test_a_total_in_the_answer_is_not_enough(
    world: World, monkeypatch: pytest.MonkeyPatch, answer_a: Any, reason: str
) -> None:
    """Every answer names a total. B gives 85, so all but the last one would agree if only the numbers counted."""
    monkeypatch.setenv("AI_MODE", "real")
    get_settings.cache_clear()
    server_a, server_b = install(monkeypatch)
    server_a.answers = [openai_reply(answer_a) if isinstance(answer_a, str) else answer_a]
    server_b.answers = [claude_reply(answer(85))]
    submission_id = world.evaluated("Only a total")
    result = world.verification(submission_id)
    assert (result["decision"], result["reasons"], result["final_result"]) == ("manual_review_required", [reason], None)
    assert world.submission(submission_id)["status"] == "manual_review_required"
    with read_session() as db:
        assert db.scalars(select(FinalResult)).all() == []


@pytest.mark.parametrize("value", ["50", "7", "4.99", "0", "-5", "5.01", "NaN", "Infinity", "five"])
@pytest.mark.parametrize("name", ["SCORE_THRESHOLD", "score_threshold"])
def test_a_server_with_another_limit_does_not_start(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings()


def test_an_old_settings_file_with_the_approved_value_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCORE_THRESHOLD", "5")
    assert Settings().score_threshold == 5


def test_changing_the_setting_of_a_running_server_changes_no_decision(world: World) -> None:
    get_settings().score_threshold = Decimal("50")  # the engine never reads it
    result = world.verification(evaluated_with(world, 78, 85))
    assert (result["decision"], result["threshold"]) == ("manual_review_required", "5.00")
    assert result["reasons"] == ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"]


def test_a_changed_constant_is_refused_at_the_start_and_by_the_database(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(verification_engine, "THRESHOLD", Decimal("50"))
        with pytest.raises(RuntimeError, match="limit of 5 marks"):
            verification_engine.check_rule()
        evaluated_with(world, 78, 85)  # the job stops, because the database refuses such a row
        assert "could not be closed. An admin must look at it" in caplog.text
        with read_session() as db:
            assert db.scalars(select(EvaluationJob.status)).all() == [JobStatus.RUNNING]  # nothing was decided
            assert db.scalars(select(VerificationResult)).all() == [] and db.scalars(select(FinalResult)).all() == []
    recover_interrupted_jobs()  # the next start, with the approved limit again
    reasons = world.pending_review()["reasons"]
    assert reasons == ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD", "JOB_INTERRUPTED"]


def test_a_float_is_not_accepted_as_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(verification_engine, "THRESHOLD", 5.0)
    with pytest.raises(RuntimeError):
        verification_engine.check_rule()


def test_no_request_can_carry_another_limit(world: World) -> None:
    submission_id = evaluated_with(world, 78, 85)
    review = world.pending_review()["review_id"]
    body = {"criterion_scores": [{"criterion_key": key, "score": score} for key, score in HUMAN_SCORES.items()],
            "justification": "x" * 30, "threshold": "50"}
    finalize = world.client.post(f"{API}/reviews/{review}/finalize", json=body,
                                 headers={**world.evaluator, **idempotency()})
    assert error_code(finalize, 422) == "VALIDATION_ERROR"
    hackathon = f"{API}/hackathons/{world.submission(submission_id)['hackathon_id']}"
    assert error_code(world.client.patch(hackathon, json={"threshold": 50}, headers=world.organizer), 422)
    # And no endpoint offers it: the word appears only in answers.
    schemas = app.openapi()["components"]["schemas"]
    assert [name for name, schema in schemas.items() if "threshold" in json.dumps(schema)] == ["VerificationOut"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"threshold": "50.00"}, "limit"),
        ({"difference": "4.00"}, "difference_is_exact"),
        ({"total_b": "85.01", "difference": "5.01"}, "eligible_is_possible"),
    ],
)
def test_the_database_repeats_the_rule(world: World, changes: dict[str, str], message: str) -> None:
    """The row of a correct decision, copied with one wrong number into another job."""
    submission_id = evaluated_with(world, 80, 85)
    with write_session() as db:
        row = db.scalars(select(VerificationResult).where(VerificationResult.submission_id == uuid.UUID(submission_id))).one()
        values = {column.key: getattr(row, column.key) for column in VerificationResult.__table__.columns}
    values |= {"id": uuid.uuid4()} | {name: Decimal(value) for name, value in changes.items()}
    with owner_session() as db, pytest.raises(Exception, match=message):
        db.add(VerificationResult(**values))
        db.flush()


@pytest.mark.parametrize("score", ["99.000", "82.501"])
def test_the_database_refuses_a_result_that_does_not_match_the_decision(world: World, score: str) -> None:
    submission_id = evaluated_with(world, 78, 85)  # not eligible: a judge must decide
    with owner_session() as db:
        verification = db.scalars(select(VerificationResult)).one()
        with pytest.raises(Exception, match="eligible verification"):
            db.execute(text(
                "INSERT INTO final_results (id, submission_id, source, final_score, aggregation_method, "
                "verification_result_id, finalized_at, created_at) VALUES (:id, :submission, 'auto', :score, 'x', "
                ":verification, '2026-12-27 00:00:00', '2026-12-27 00:00:00')"),
                {"id": _id(db, uuid.uuid4()), "submission": _id(db, uuid.UUID(submission_id)),
                 "score": score if db.get_bind().dialect.name == "sqlite" else Decimal(score),
                 "verification": _id(db, verification.id)})


def _id(db, value: uuid.UUID) -> str | uuid.UUID:
    return value.hex if db.get_bind().dialect.name == "sqlite" else value
