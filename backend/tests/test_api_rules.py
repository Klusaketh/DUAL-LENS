"""Rules for hackathons, rubrics, teams, submissions and reviews."""

import copy
from typing import Any

import pytest

from app.demo.documents import make_pdf
from app.models.enums import UserRole
from app.seed import EXAMPLE_RUBRIC
from tests.helpers import HUMAN_SCORES, REPORT_PAGES, World, error_code, ok

API = "/api/v1"


def rubric_body(**changes: Any) -> dict[str, Any]:
    return {**copy.deepcopy(EXAMPLE_RUBRIC.model_dump(mode="json")), **changes}


def create_rubric(world: World, hackathon_id: str, body: dict[str, Any], status: int = 201) -> Any:
    return ok(world.client.post(f"{API}/hackathons/{hackathon_id}/rubrics", json=body, headers=world.organizer), status)


# --- Hackathons and rubrics ------------------------------------------------------------


def test_health_shows_the_mode(world: World) -> None:
    health = ok(world.client.get(f"{API}/health"))
    assert (health["status"], health["database"], health["ai_mode"]) == ("ok", "ok", "mock")


def test_hackathon_status_moves_only_forward(world: World) -> None:
    hackathon_id = world.create_hackathon()
    assert error_code(world.set_status(hackathon_id, "closed"), 409) == "INVALID_STATE"
    assert ok(world.set_status(hackathon_id, "open"))["submissions_open"] is True
    assert ok(world.set_status(hackathon_id, "closed"))["submissions_open"] is False
    for status in ("open", "draft", "evaluating", "completed"):
        assert error_code(world.set_status(hackathon_id, status), 409) == "INVALID_STATE"


def test_deadline_must_be_in_the_future(world: World) -> None:
    body = {"title": "Old", "problem_statement": "x", "submission_deadline": "2020-01-01T00:00:00Z"}
    assert error_code(world.client.post(f"{API}/hackathons", json=body, headers=world.organizer), 422)


def test_students_do_not_see_drafts(world: World) -> None:
    hackathon_id = world.create_hackathon()
    assert ok(world.client.get(f"{API}/hackathons", headers=world.student))["items"] == []
    assert error_code(world.client.get(f"{API}/hackathons/{hackathon_id}", headers=world.student), 404)


def test_rubric_must_add_up_to_100(world: World) -> None:
    body = rubric_body()
    body["criteria"][0]["max_score"] = "19.5"
    rubric = create_rubric(world, world.create_hackathon(), body)
    response = world.client.post(f"{API}/rubrics/{rubric['id']}/approve", headers=world.organizer)
    assert error_code(response, 422) == "VALIDATION_ERROR"
    assert response.json()["error"]["details"]["sum_of_criteria"] == "99.5"

    assert ok(world.client.patch(f"{API}/rubrics/{rubric['id']}", json=rubric_body(), headers=world.organizer))
    approved = ok(world.client.post(f"{API}/rubrics/{rubric['id']}/approve", headers=world.organizer))
    assert (approved["status"], len(approved["content_hash"])) == ("approved", 64)


def test_approved_rubric_is_replaced_by_a_new_version(world: World) -> None:
    hackathon_id = world.create_hackathon()
    first = world.approve_example_rubric(hackathon_id)
    change = world.client.patch(f"{API}/rubrics/{first['id']}", json=rubric_body(title="New"), headers=world.organizer)
    assert error_code(change, 409) == "INVALID_STATE"
    second = world.approve_example_rubric(hackathon_id)
    assert (first["version"], second["version"]) == (1, 2)
    rubrics = ok(world.client.get(f"{API}/hackathons/{hackathon_id}/rubrics", headers=world.organizer))
    assert [(item["version"], item["status"]) for item in rubrics] == [(2, "approved"), (1, "archived")]


@pytest.mark.parametrize(
    "changes",
    [{"max_score": "0"}, {"max_score": "10.3"}, {"max_score": "101"}, {"criterion_key": "Not Valid"}, {"name": " "}],
)
def test_bad_criteria_are_refused(world: World, changes: dict[str, str]) -> None:
    body = rubric_body()
    body["criteria"][0].update(changes)
    create = world.client.post(f"{API}/hackathons/{world.create_hackathon()}/rubrics", json=body, headers=world.organizer)
    assert error_code(create, 422) == "VALIDATION_ERROR"


def test_evaluation_needs_an_approved_rubric_and_closed_submissions(world: World) -> None:
    hackathon_id = world.create_hackathon()
    ok(world.set_status(hackathon_id, "open"))
    submission_id = world.submitted(hackathon_id, "Too early")
    assert error_code(world.evaluate(submission_id), 409) == "INVALID_STATE"  # submissions are still open
    ok(world.set_status(hackathon_id, "closed"))
    assert error_code(world.evaluate(submission_id), 409) == "RUBRIC_NOT_APPROVED"
    world.approve_example_rubric(hackathon_id)
    ok(world.evaluate(submission_id), 202)
    missing_key = world.client.post(f"{API}/submissions/{submission_id}/evaluate", headers=world.organizer)
    assert error_code(missing_key, 422) == "VALIDATION_ERROR"


# --- Teams and submissions ---------------------------------------------------------------


def test_one_team_per_student_and_one_submission_per_team(world: World) -> None:
    hackathon_id = world.open_hackathon()
    world.draft(hackathon_id, "First")
    teams = f"{API}/hackathons/{hackathon_id}/teams"
    assert error_code(world.client.post(teams, json={"name": "Second team"}, headers=world.student), 409) == "DUPLICATE"
    body = {"hackathon_id": hackathon_id, "project_title": "Second", "project_description": "x"}
    again = world.client.post(f"{API}/submissions", json=body, headers=world.student)
    assert error_code(again, 409) == "DUPLICATE"


def test_leader_adds_members_who_share_the_submission(world: World) -> None:
    hackathon_id = world.open_hackathon()
    submission_id = world.draft(hackathon_id, "Shared")
    friend = world.add_user(UserRole.STUDENT, "friend@test.example")
    team_id = ok(world.client.get(f"{API}/hackathons/{hackathon_id}/teams", headers=world.student))[0]["id"]
    members = f"{API}/teams/{team_id}/members"
    assert error_code(world.client.post(members, json={"email": "friend@test.example"}, headers=friend), 404)
    team = ok(world.client.post(members, json={"email": "Friend@test.example"}, headers=world.student), 201)
    assert [member["member_role"] for member in team["members"]] == ["leader", "member"]
    ok(world.client.get(f"{API}/submissions/{submission_id}", headers=friend))
    # A judge, an unknown address and somebody who already has a team: the answer never tells which it was.
    answers = set()
    for email in ("evaluator@test.example", "nobody@test.example", "friend@test.example"):
        response = world.client.post(members, json={"email": email}, headers=world.student)
        assert error_code(response, 409) == "CANNOT_ADD_MEMBER"
        answers.add(response.json()["error"]["message"])
    assert len(answers) == 1


@pytest.mark.parametrize(
    ("url", "allowed"),
    [
        ("https://github.com/team/project", True), ("", True), ("http://github.com/team", False),
        ("javascript:alert(1)", False), ("https://", False), ("https://a b", False),
    ],
)
def test_links_must_use_https(world: World, url: str, allowed: bool) -> None:
    path = f"{API}/submissions/{world.draft(world.open_hackathon(), 'Links')}"
    body = {"project_title": "Links", "project_description": "x", "github_url": url}
    response = world.client.patch(path, json=body, headers=world.student)
    assert response.status_code == (200 if allowed else 422)
    if allowed:
        assert response.json()["github_url"] == (url or None)


def test_at_most_five_files(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Many files")
    content = make_pdf("T", REPORT_PAGES[:1])
    files = [ok(world.upload(submission_id, content), 201) for _ in range(5)]
    assert [file["original_filename"] for file in files][:3] == ["report.pdf", "report (2).pdf", "report (3).pdf"]
    assert error_code(world.upload(submission_id, content), 409) == "INVALID_STATE"
    path = f"{API}/submissions/{submission_id}/files/{files[0]['id']}"
    assert world.client.delete(path, headers=world.student).status_code == 204
    ok(world.upload(submission_id, content), 201)


def test_submitted_project_is_locked_until_it_is_reopened(world: World) -> None:
    hackathon_id = world.open_hackathon()
    submission_id = world.submitted(hackathon_id, "Locked")
    assert error_code(world.upload(submission_id, make_pdf("T", REPORT_PAGES)), 409) == "INVALID_STATE"
    reopen = f"{API}/submissions/{submission_id}/reopen"
    assert ok(world.client.post(reopen, headers=world.student))["status"] == "draft"
    ok(world.submit(submission_id))
    ok(world.set_status(hackathon_id, "closed"))
    assert error_code(world.client.post(reopen, headers=world.student), 400) == "DEADLINE_PASSED"


# --- Human review and release ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("scores", "justification"),
    [
        ({**HUMAN_SCORES, "innovation": "20.5"}, None),  # above the maximum of 20
        ({**HUMAN_SCORES, "innovation": "-1"}, None),
        ({**HUMAN_SCORES, "innovation": "10.3"}, None),
        ({key: value for key, value in HUMAN_SCORES.items() if key != "impact"}, None),
        ({**HUMAN_SCORES, "something_else": "1"}, None),
        (HUMAN_SCORES, "Too short"),
        (HUMAN_SCORES, "short" + " " * 40),
    ],
)
def test_incomplete_human_decisions_are_refused(
    world: World, scores: dict[str, str], justification: str | None
) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    extra = {"justification": justification} if justification else {}
    response = world.finalize(world.pending_review()["review_id"], scores=scores, **extra)
    assert error_code(response, 422) == "VALIDATION_ERROR"
    assert world.submission(submission_id)["status"] == "manual_review_required"


def test_results_are_released_once_and_only_when_everything_is_final(world: World) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    release = f"{API}/hackathons/{hackathon_id}/release-results"
    assert error_code(world.client.post(release, headers=world.organizer), 409) == "INVALID_STATE"
    ok(world.finalize(world.pending_review()["review_id"]))
    assert ok(world.client.post(release, headers=world.organizer))["status"] == "completed"
    assert error_code(world.client.post(release, headers=world.organizer), 409) == "INVALID_STATE"
    student = ok(world.client.get(f"{API}/reports/submissions/{submission_id}", headers=world.student))
    assert student["final_score_display"] == "80.50"
    assert "Evaluator A" not in str(student)  # the internal justification stays internal


def test_lists_are_paged(world: World) -> None:
    for number in range(3):
        world.create_hackathon(title=f"Hackathon {number}")
    first = ok(world.client.get(f"{API}/hackathons?limit=2", headers=world.organizer))
    second = ok(world.client.get(f"{API}/hackathons?limit=2&cursor={first['next_cursor']}", headers=world.organizer))
    titles = [item["title"] for item in first["items"] + second["items"]]
    assert (sorted(titles), second["next_cursor"]) == (["Hackathon 0", "Hackathon 1", "Hackathon 2"], None)
    assert error_code(world.client.get(f"{API}/hackathons?cursor=%%%", headers=world.organizer), 422)
