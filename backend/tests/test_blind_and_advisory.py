"""Blind evaluation (OD-30) and the advisory third opinion of Evaluator C (OD-34)."""

import asyncio
import json
import uuid

import pytest
from sqlalchemy import select

from app.ai.advisory_evaluator import AdvisoryEvaluator, is_third_company
from app.ai.base import EvaluatorSettings
from app.ai.factory import build_advisory_evaluator
from app.ai.mock_provider import register_scripts
from app.ai.mock_scripts import MockScript, scores
from app.ai.prompts import build_messages
from app.config import get_settings
from app.database.session import read_session, write_session
from app.demo.documents import make_pdf
from app.models import EvaluationJob, FinalResult
from app.models.enums import AIProvider, UserRole
from app.services import evaluation_orchestrator
from app.services.redaction import Redactor, _pattern, build_terms
from tests.helpers import REPORT_PAGES, World, make_package, ok


def redact(text: str, team: str, members: list[tuple[str, str]], institutions: list[str] = []) -> str:
    terms = build_terms(team, members, institutions)
    return Redactor(tuple((_pattern(term, case), tag) for term, tag, case in terms)).apply(text)


# --- Blind evaluation: the redaction itself --------------------------------------------


def test_names_emails_ids_team_and_institution_are_replaced() -> None:
    text = (
        "Team Deep Spark: Kiran Kumar Reddy (2300031522@kluniversity.in, roll no. 2300031522) "
        "studies at KL University. Reddy built the backend."
    )
    result = redact(text, "Deep Spark", [("Kiran Kumar Reddy", "2300031522@kluniversity.in")], ["KL University"])
    assert result == (
        "Team [TEAM]: [MEMBER_1] ([MEMBER_1_EMAIL], roll no. [MEMBER_1_ID]) "
        "studies at [INSTITUTION]. [MEMBER_1] built the backend."
    )


def test_a_name_broken_over_two_lines_is_still_found() -> None:
    assert redact("Built by Asha\nVerma.", "T1", [("Asha Verma", "asha@example.org")]) == "Built by [MEMBER_1]."


def test_single_name_parts_match_only_as_written() -> None:
    """A part such as "Grace" is also a normal word, so "grace" in lower case stays."""
    members = [("Grace Hopper", "grace@example.org")]
    assert redact("Grace wrote it with grace.", "Team X", members) == "[MEMBER_1] wrote it with grace."


def test_words_inside_other_words_and_short_parts_stay() -> None:
    members = [("Li Wei", "li.wei@example.org")]  # both parts shorter than 4 letters
    assert redact("Lightweight client by Li Wei.", "Team X", members) == "Lightweight client by [MEMBER_1]."
    # An e-mail user part without digits is a name, not a roll number, and stays a normal word.
    assert redact("The student portal.", "Team X", [("Demo Student", "student@example.org")]) == "The student portal."


def test_every_member_gets_a_numbered_placeholder() -> None:
    members = [("Asha Verma", "a1@x.org"), ("Ravi Teja", "r2@x.org")]
    assert redact("Asha Verma and Ravi Teja", "Team X", members) == "[MEMBER_1] and [MEMBER_2]"


# --- Blind evaluation: through the API -------------------------------------------------


def blind_submission(world: World) -> tuple[str, str]:
    hackathon_id = world.open_hackathon()
    ok(world.client.patch(
        f"/api/v1/hackathons/{hackathon_id}", json={"blind_terms": ["Example Institute of Technology", "x"]},
        headers=world.organizer,
    ))
    submission_id = world.draft(hackathon_id, "Blind Project")
    pages = (*REPORT_PAGES, "Built by Team Blind Project with Test student at Example Institute of Technology.")
    ok(world.upload(submission_id, make_pdf("Blind Project", pages)), 201)
    ok(world.submit(submission_id))
    ok(world.set_status(hackathon_id, "closed"))
    return hackathon_id, submission_id


def test_the_models_never_see_known_names(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    hackathon_id, submission_id = blind_submission(world)
    hackathon = ok(world.client.get(f"/api/v1/hackathons/{hackathon_id}", headers=world.organizer))
    assert hackathon["blind_terms"] == ["Example Institute of Technology"]  # "x" is too short to hide

    seen: list[str] = []
    original = AdvisoryEvaluator._call_mock

    async def spy(self, package, attempt):  # type: ignore[no-untyped-def]
        seen.append(build_messages(package)[1])
        return await original(self, package, attempt)

    for adapter in ("app.ai.openai_evaluator.OpenAIEvaluator", "app.ai.claude_evaluator.ClaudeEvaluator"):
        monkeypatch.setattr(f"{adapter}._call_mock", spy)
    ok(world.evaluate(submission_id), 202)

    assert len(seen) == 2 and seen[0] == seen[1]  # both evaluators get exactly the same text
    text = " ".join(seen[0].split())
    # Team "Team Blind Project", member "Test student", and the listed institution.
    assert "Built by [TEAM] with [MEMBER_1] at [INSTITUTION]." in text
    assert "Example Institute" not in text and "Blind Project with" not in text
    assert world.verification(submission_id)["decision"] == "auto_finalize_eligible"  # quotes still match


def test_judges_see_an_anonymous_code_and_organizers_the_team(world: World) -> None:
    hackathon_id = world.open_hackathon()
    first = world.draft(hackathon_id, "First")
    second = world.draft(hackathon_id, "Second", world.add_user(UserRole.STUDENT, "second@test.example"))
    for_judge = ok(world.client.get(f"/api/v1/submissions/{first}", headers=world.evaluator))
    for_owner = ok(world.client.get(f"/api/v1/submissions/{first}", headers=world.organizer))
    assert (for_judge["team_name"], for_judge["identity_hidden"]) == ("DL-01", True)
    assert (for_owner["team_name"], for_owner["identity_hidden"]) == ("Team First", False)
    assert for_owner["anonymous_code"] == "DL-01"
    assert world.submission(second)["anonymous_code"] == "DL-02"


# --- Evaluator C: advisory third opinion -----------------------------------------------


def advisory_of(world: World, submission_id: str) -> dict | None:
    path = f"/api/v1/reports/submissions/{submission_id}"
    return ok(world.client.get(path, headers=world.organizer))["evaluation_c"]


def test_third_opinion_is_added_after_the_decision_and_changes_nothing(world: World) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    verification = world.verification(submission_id)
    assert verification["decision"] == "manual_review_required"
    assert verification["reasons"] == ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"]
    assert verification["final_result"] is None

    review = ok(world.client.get(f"/api/v1/reviews/{world.pending_review()['review_id']}", headers=world.evaluator))
    third = review["evaluation_c"]
    assert (third["slot"], third["provider"], third["status"], third["calculated_total"]) == (
        "C", "advisory", "valid", "81.50"
    )
    with read_session() as db:
        job = db.scalars(select(EvaluationJob)).one()
        evaluation_c = next(e for e in job.evaluations if e.provider == AIProvider.ADVISORY)
        assert evaluation_c.input_package_hash == job.input_package_hash  # the same frozen package
        assert evaluation_c.created_at >= job.completed_at  # started only after the decision
    # The human still decides alone.
    result = ok(world.finalize(world.pending_review()["review_id"]))
    assert result["final_score"] == "80.500"


def test_agreeing_submissions_get_no_third_opinion(world: World) -> None:
    submission_id = world.evaluated("Smart Campus Energy Monitor")
    assert world.verification(submission_id)["decision"] == "auto_finalize_eligible"
    assert advisory_of(world, submission_id) is None


def test_a_failing_third_opinion_harms_nothing(world: World) -> None:
    register_scripts(
        "Third fails", MockScript(scores("10", "10", "10", "10", "5", "5")),
        MockScript(scores("15", "15", "15", "10", "5", "5")), MockScript(failure="not_json"),
    )
    submission_id = world.evaluated("Third fails")
    assert world.verification(submission_id)["reasons"] == ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"]
    assert advisory_of(world, submission_id)["status"] == "validation_failed"
    ok(world.finalize(world.pending_review()["review_id"]))
    with read_session() as db:
        assert len(db.scalars(select(FinalResult)).all()) == 1


def test_third_opinion_can_be_switched_off(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORY_ENABLED", "false")
    get_settings.cache_clear()
    submission_id = world.evaluated("Crop Disease Scanner")
    assert advisory_of(world, submission_id) is None


def test_evaluator_c_must_be_a_third_company(monkeypatch: pytest.MonkeyPatch) -> None:
    assert is_third_company("https://generativelanguage.googleapis.com/v1beta/openai/")
    assert is_third_company("https://api.mistral.ai/v1")
    for url in ("https://api.openai.com/v1", "https://eu.api.openai.com/v1", "https://api.anthropic.com/v1",
                "http://api.mistral.ai/v1", ""):
        assert not is_third_company(url), url

    monkeypatch.setenv("AI_MODE", "real")
    monkeypatch.setenv("ADVISORY_API_KEY", "key")
    monkeypatch.setenv("ADVISORY_MODEL_ID", "some-model")
    monkeypatch.setenv("ADVISORY_BASE_URL", "https://api.openai.com/v1")
    get_settings.cache_clear()
    assert build_advisory_evaluator(get_settings()) is None
    monkeypatch.setenv("ADVISORY_BASE_URL", "https://api.mistral.ai/v1")
    get_settings.cache_clear()
    assert build_advisory_evaluator(get_settings()).settings.model_id == "some-model"
    monkeypatch.delenv("ADVISORY_API_KEY")
    get_settings.cache_clear()
    assert build_advisory_evaluator(get_settings()) is None  # not configured: simply no third opinion


def test_advisory_request_holds_only_the_frozen_package() -> None:
    package = make_package()
    evaluator = AdvisoryEvaluator(EvaluatorSettings(model_id="m", api_key="k"), base_url="https://x.example/v1")
    request = evaluator._build_request(package)
    system_message, user_message = build_messages(package)
    assert request["messages"] == [
        {"role": "system", "content": system_message}, {"role": "user", "content": user_message},
    ]
    assert request["response_format"]["json_schema"]["strict"] is True


def test_restart_closes_an_unfinished_third_opinion(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    async def server_stops(job_id: uuid.UUID, package: object) -> None:
        """Evaluator C was created, then the server stopped before it answered."""
        evaluator = build_advisory_evaluator(get_settings())
        with write_session() as db:
            evaluation_orchestrator._create_evaluation(db, db.get_one(EvaluationJob, job_id), evaluator)
            db.commit()

    monkeypatch.setattr(evaluation_orchestrator, "run_advisory", server_stops)
    submission_id = world.evaluated("Crop Disease Scanner")
    assert advisory_of(world, submission_id)["status"] == "pending"
    evaluation_orchestrator.recover_interrupted_jobs()
    third = advisory_of(world, submission_id)
    assert (third["status"], third["error_code"]) == ("failed", "PROCESS_INTERRUPTED")
    assert world.submission(submission_id)["status"] == "manual_review_required"


def test_mock_answer_of_c_is_marked_as_mock() -> None:
    from app.ai.mock_provider import mock_reply

    reply = asyncio.run(mock_reply(AIProvider.ADVISORY, make_package(title=str(uuid.uuid4())), 0, 0))
    output = json.loads(reply.output_text)
    assert all(item["feedback"].startswith("[Mock output]") for item in output["criteria"])
