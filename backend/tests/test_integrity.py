"""What the database itself refuses, on SQLite and on PostgreSQL, even for its owner."""

import re
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.config import BACKEND_DIR
from app.database.triggers import STATUS_STEPS
from app.services import audit_service
from app.services.state_machine import ALLOWED_TRANSITIONS
from tests.helpers import World, error_code, idempotency, ok
from tests.postgres import owner_session

API = "/api/v1"
RULES = BACKEND_DIR.parent / "supabase" / "migrations" / "20261227091000_integrity_rules.sql"


def refused(statement: str, match: str, **values: Any) -> None:
    with owner_session() as db, pytest.raises(DBAPIError, match=match):
        db.execute(text(statement), values)


def released_event(world: World) -> tuple[str, str]:
    submission_id = world.evaluated("Smart Campus Energy Monitor")
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    ok(world.client.post(f"{API}/hackathons/{hackathon_id}/release-results", headers=world.organizer))
    return hackathon_id, submission_id


def test_program_and_both_databases_allow_the_same_status_steps() -> None:
    program = {f"{old.value}>{new.value}" for old, new in ALLOWED_TRANSITIONS}
    postgresql = set(re.findall(r"'(\w+>\w+)'", RULES.read_text(encoding="utf-8")))
    assert program == set(STATUS_STEPS) == postgresql


@pytest.mark.parametrize(
    "change",
    ["project_title = 'Better title'", "project_description = 'x'", "github_url = 'https://github.com/other/repo'",
     "demo_url = 'https://other.example'", "additional_info = 'x'", "problem_statement = 'x'", "proposed_solution = 'x'",
     "tech_stack = 'x'", "submitted_at = NULL", "submitted_by = NULL"],
)
def test_a_submitted_project_cannot_change(world: World, change: str) -> None:
    world.submitted(world.open_hackathon(), "Fixed")
    refused(f"UPDATE submissions SET {change}", "submitted projects cannot be changed")


@pytest.mark.parametrize(
    ("statement", "match"),
    [
        ("UPDATE submissions SET status = 'draft'", "status step"),
        ("UPDATE submissions SET status = 'manual_review_required'", "status step"),
        ("UPDATE submissions SET rubric_id = NULL", "rubric of an evaluated project"),
        ("DELETE FROM submissions", "cannot be deleted"),
        ("UPDATE document_segments SET content = 'better text'", "evidence"),
        ("UPDATE document_segments SET content = ''", "evidence"),  # only after the results are released
        ("DELETE FROM document_segments", "evidence"),
        ("UPDATE submission_files SET sha256 = 'x'", "evidence"),
        ("UPDATE submission_files SET is_active = false", "evidence"),
        ("DELETE FROM submission_files", "evidence"),
        ("UPDATE evaluation_jobs SET input_package_hash = 'x'", "input of an evaluation"),
        ("UPDATE evaluation_jobs SET status = 'queued'", "input of an evaluation"),
        ("DELETE FROM evaluation_jobs", "cannot be deleted"),
        ("UPDATE evidence_packages SET markdown = 'better text'", "evidence package"),
        ("UPDATE evidence_packages SET markdown_sha256 = 'x'", "evidence package"),
        # Emptying is right, but only after the results are released.
        ("UPDATE evidence_packages SET markdown = '', manifest = '[]', purged_at = created_at", "evidence package"),
        ("DELETE FROM evidence_packages", "evidence package"),
        ("UPDATE evaluations SET calculated_total = '99.00'", "cannot be changed"),
        ("UPDATE final_results SET final_score = '99.000'", "append-only"),
        ("DELETE FROM final_results", "append-only"),
        ("UPDATE audit_logs SET outcome = 'success'", "append-only"),
    ],
)
def test_nothing_changes_after_the_evaluation(world: World, statement: str, match: str) -> None:
    world.evaluated("Smart Campus Energy Monitor")  # finalized automatically
    refused(statement, match)


def test_a_released_result_stays_released(world: World) -> None:
    released_event(world)
    refused("UPDATE hackathons SET results_released_at = NULL", "cannot be taken back")
    refused("UPDATE hackathons SET status = 'evaluating'", "cannot be taken back")


def test_a_judge_result_must_be_the_sum_of_the_judges_scores(world: World) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    review_id = world.pending_review()["review_id"]
    with owner_session() as db:
        sqlite = db.get_bind().dialect.name == "sqlite"
        ids = {name: uuid.UUID(value).hex if sqlite else uuid.UUID(value) for name, value in
               {"review": review_id, "submission": submission_id, "judge": world.user_id(world.evaluator)}.items()}
        db.execute(text("UPDATE manual_reviews SET status = 'finalized', reviewer_id = :judge, final_score = '99.000', "
                        "finalized_at = '2026-12-27 00:00:00', justification = 'Written directly into the database.....' "
                        "WHERE id = :review"), {"review": ids["review"], "judge": ids["judge"]})
        with pytest.raises(DBAPIError, match="finalized review with this score"):  # there are no judge scores at all
            db.execute(text(
                "INSERT INTO final_results (id, submission_id, source, final_score, aggregation_method, manual_review_id, "
                "finalized_by, finalized_at, created_at) VALUES (:id, :submission, 'manual', '99.000', 'x', :review, :judge, "
                "'2026-12-27 00:00:00', '2026-12-27 00:00:00')"),
                {**ids, "id": uuid.uuid4().hex if sqlite else uuid.uuid4()})


def test_no_release_without_its_audit_entry(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.evaluated("Smart Campus Energy Monitor")
    path = f"{API}/hackathons/{world.submission(submission_id)['hackathon_id']}"
    with monkeypatch.context() as patch:
        patch.setattr(audit_service, "record", lambda *_, **__: 1 / 0)
        assert error_code(world.client.post(f"{path}/release-results", headers=world.organizer), 500) == "INTERNAL_ERROR"
    assert ok(world.client.get(path, headers=world.organizer))["results_released_at"] is None
    assert error_code(world.client.get(f"{API}/reports/submissions/{submission_id}", headers=world.student), 404)
    ok(world.client.post(f"{path}/release-results", headers=world.organizer))


def test_after_a_failed_start_a_second_attempt_keeps_the_first_one(world: World) -> None:
    """History: a new attempt is a new row, and a second attempt after a result is refused."""
    submission_id = world.evaluated("Smart Campus Energy Monitor")
    again = world.client.post(f"{API}/submissions/{submission_id}/evaluate", headers={**world.organizer, **idempotency()})
    assert error_code(again, 409) == "INVALID_STATE"
    jobs = ok(world.client.get(f"{API}/submissions/{submission_id}/evaluations", headers=world.admin))["items"]
    assert [job["attempt_number"] for job in jobs] == [1]


def test_a_job_from_before_the_update_is_closed_and_can_be_started_again(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its input was frozen by older rules, so the hash differs. No evaluator is called with it."""
    from app.services import evaluation_orchestrator, package_builder

    hackathon_id = world.open_hackathon()
    submission_id = world.submitted(hackathon_id, "Rural Telehealth Connect")
    ok(world.set_status(hackathon_id, "closed"))
    waiting: list[uuid.UUID] = []
    with monkeypatch.context() as patch:
        patch.setattr("app.api.v1.evaluations.run_jobs", waiting.extend)
        patch.setattr(package_builder, "REDACTION_VERSION", "older")
        ok(world.evaluate(submission_id), 202)
    evaluation_orchestrator.run_jobs(waiting)
    assert world.submission(submission_id)["status"] == "awaiting_evaluations"
    assert ok(world.evaluate(submission_id), 202)["attempt_number"] == 2
    assert world.verification(submission_id)["final_result"]["final_score"] == "82.500"
