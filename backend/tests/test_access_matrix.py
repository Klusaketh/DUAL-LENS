"""docs/ACCESS_CONTROL_MATRIX.md, the API and these tests must say the same."""

import re
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from app.config import BACKEND_DIR, get_settings
from app.database.base import Base
from app.demo.documents import make_pdf
from app.main import app
from app.models.enums import UserRole
from app.seed import EXAMPLE_RUBRIC
from tests.helpers import HUMAN_SCORES, JUSTIFICATION, REPORT_PAGES, World, idempotency, ok
from tests.postgres import owner_session

API = "/api/v1"
MATRIX = BACKEND_DIR.parent / "docs" / "ACCESS_CONTROL_MATRIX.md"
PEOPLE = ("nobody", "team", "student", "organizer", "other_organizer", "judge", "other_judge", "admin")
REFUSED = (401, 403, 404)


def read_matrix() -> dict[tuple[str, str], tuple[str, ...]]:
    rows = re.findall(r"^\| `(\w+) (/\S*)` \| (.+) \|$", MATRIX.read_text(encoding="utf-8"), re.MULTILINE)
    return {(method, path): tuple(cell.strip() for cell in cells.split("|")) for method, path, cells in rows}


def test_every_endpoint_has_a_line_and_every_line_an_endpoint() -> None:
    api = {(method.upper(), path.removeprefix(API)) for path, methods in app.openapi()["paths"].items() for method in methods}
    matrix = read_matrix()
    assert set(matrix) == api
    assert {len(cells) for cells in matrix.values()} == {len(PEOPLE)}
    assert {cell for cells in matrix.values() for cell in cells} == {"yes", "401", "403", "404"}


@pytest.fixture
def event(world: World) -> dict[str, Any]:
    """A finished hackathon with everything in it: teams, files, evaluations, a review, a certificate and an invitation."""
    client = world.client
    hackathon = world.open_hackathon()
    submission = world.submitted(hackathon, "Crop Disease Scanner")
    other_student = world.add_user(UserRole.STUDENT, "second@test.example")
    second = world.submitted(hackathon, "Rural Telehealth Connect", other_student)
    ok(world.set_status(hackathon, "closed"))
    ok(client.post(f"{API}/hackathons/{hackathon}/evaluate", headers={**world.organizer, **idempotency()}), 202)
    review = world.pending_review()["review_id"]
    ok(world.finalize(review))
    ok(client.post(f"{API}/hackathons/{hackathon}/release-results", headers=world.organizer))

    applicant = world.add_user(UserRole.STUDENT, "applicant@test.example")
    ok(client.post(f"{API}/workspaces/requests", headers=applicant, json={"name": "Campus"}))
    space = ok(client.post(f"{API}/workspaces", headers=world.organizer, json={"name": "Campus"}))["id"]
    next_event = world.create_hackathon(title="Next event")
    invitation = ok(client.post(f"{API}/workspaces/{space}/invite", headers=world.organizer,
                                json={"hackathon_id": next_event, "email": "invited@test.example"}))["id"]
    report = ok(client.get(f"{API}/reports/submissions/{submission}", headers=world.admin))
    team = next(team for team in ok(client.get(f"{API}/hackathons/{hackathon}/teams", headers=world.admin))
                if team["id"] == report["submission"]["team_id"])
    certificate = ok(client.post(f"{API}/reports/submissions/{submission}/certificate", headers=world.student))["id"]
    return {
        "people": {"nobody": {}, "team": world.student, "student": other_student, "organizer": world.organizer,
                   "other_organizer": world.add_user(UserRole.ORGANIZER, "organizer2@test.example"),
                   "judge": world.evaluator, "other_judge": world.add_user(UserRole.EVALUATOR, "judge2@test.example"),
                   "admin": world.admin},
        "ids": {"hackathon_id": hackathon, "event_id": hackathon, "submission_id": submission, "team_id": team["id"],
                "file_id": report["submission"]["files"][0]["id"], "rubric_id": report["rubric"]["id"], "review_id": review,
                "evaluation_id": report["evaluation_a"]["id"], "certificate_id": certificate, "space_id": space,
                "invite_id": invitation, "user_id": world.user_id(applicant), "decision": "decline",
                "first_id": submission, "second_id": second},
        "judge_id": world.user_id(world.evaluator), "member_id": team["members"][0]["user_id"],
    }


def request_for(method: str, path: str, event: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """A complete request, so that only the permission decides. For somebody who is allowed it may still
    be too late (409) or incomplete on purpose (422): the hackathon is over, and nobody deletes the account."""
    ids = dict(event["ids"])
    if path.endswith("/members/{user_id}"):
        ids["user_id"] = event["member_id"]
    url = API + path.format(**ids)
    rubric = EXAMPLE_RUBRIC.model_dump(mode="json")
    project = {"project_title": "Changed", "project_description": "Changed"}
    bodies: dict[str, Any] = {
        "PUT /studies/events/{event_id}": {"model_a": "mock-openai", "model_b": "mock-claude"},
        "POST /studies/prices": {"slot": "A", "model": "mock-openai", "incoming": "1", "outgoing": "2"},
        "POST /auth/login": {"email": "x@test.example", "password": ""},
        "POST /auth/logout": {"everywhere": "perhaps"},
        "PATCH /users/me": {"full_name": "Test person"},
        "POST /users/me/delete": {"email": "wrong@test.example"},
        "PATCH /users/{user_id}/role": {"role": "student"},
        "PATCH /users/{user_id}/status": {"is_active": True},
        "POST /workspaces/profile": {"full_name": "A B", "institution": "College", "department": "CS", "roll_number": "1", "year": 1},
        "POST /workspaces/judge-profile": {"full_name": "A B"},
        "POST /workspaces/requests": {"name": "Campus"},
        "POST /workspaces": {"name": "Campus"},
        "POST /workspaces/{space_id}/invite": {"hackathon_id": ids["hackathon_id"], "email": "new@test.example"},
        "POST /hackathons": {"title": "New", "problem_statement": "x", "submission_deadline": "2099-01-01T00:00:00Z"},
        "PATCH /hackathons/{hackathon_id}": {"title": "Changed"},
        "POST /hackathons/{hackathon_id}/evaluators": {"user_id": event["judge_id"]},
        "POST /hackathons/{hackathon_id}/teams": {"name": "Late team"},
        "POST /teams/{team_id}/members": {"email": "second@test.example"},
        "POST /hackathons/{hackathon_id}/rubrics": rubric,
        "PATCH /rubrics/{rubric_id}": rubric,
        "POST /submissions": {"hackathon_id": ids["hackathon_id"], **project},
        "PATCH /submissions/{submission_id}": project,
        "PATCH /submissions/{submission_id}/files/{file_id}": {"category": "supporting"},
        "POST /submissions/{submission_id}/submit": {"accept_privacy_notice": True, "notice_version": "old"},
        "POST /submissions/{submission_id}/appeal": {"message": "Please look at page two again."},
        "PUT /reports/hackathons/{hackathon_id}/similarity/{first_id}/{second_id}/review": {"status": "no_concern"},
        "PUT /reports/hackathons/{hackathon_id}/starter-project": {"url": "no repository"},
        "POST /reviews/{review_id}/finalize": {
            "criterion_scores": [{"criterion_key": key, "score": score} for key, score in HUMAN_SCORES.items()],
            "justification": JUSTIFICATION},
    }
    options: dict[str, Any] = {}
    if f"{method} {path}" in bodies:
        options["json"] = bodies[f"{method} {path}"]
    if path.endswith("/files"):
        options["files"] = {"file": ("report.pdf", make_pdf("Late", REPORT_PAGES))}
    if path == "/audit-logs":
        options["params"] = {"hackathon_id": ids["hackathon_id"]}
    return url, options


def test_the_api_answers_as_the_matrix_says(world: World, event: dict[str, Any]) -> None:
    wrong = []
    for (method, path), cells in read_matrix().items():
        url, options = request_for(method, path, event)
        # The refused people first: somebody who is allowed may change something.
        for person, cell in sorted(zip(PEOPLE, cells, strict=True), key=lambda item: item[1] == "yes"):
            headers = {**event["people"][person], **idempotency()}
            status = world.client.request(method, url, headers=headers, **options).status_code
            if (status in REFUSED or status >= 500) if cell == "yes" else status != int(cell):
                wrong.append(f"{method} {path} as {person}: expected {cell}, got {status}")
    assert wrong == []


def everything() -> tuple[dict[str, list[str]], list[str]]:
    """All rows of all tables and all stored files. Without the audit log: it notes every refusal."""
    with owner_session() as db:
        rows = {table.name: sorted(repr(tuple(row)) for row in db.execute(select(table)))
                for table in Base.metadata.sorted_tables if table.name != "audit_logs"}
    return rows, sorted(str(path) for path in Path(get_settings().upload_dir).rglob("*"))


def test_refused_requests_change_nothing(world: World, event: dict[str, Any]) -> None:
    before, refused = everything(), 0
    for (method, path), cells in read_matrix().items():
        url, options = request_for(method, path, event)
        for person, cell in zip(PEOPLE, cells, strict=True):
            if cell != "yes":
                headers = {**event["people"][person], **idempotency()}
                refused += world.client.request(method, url, headers=headers, **options).status_code in REFUSED
    assert refused > 300 and len(before[0]) > 30
    assert everything() == before


def test_an_unknown_id_and_a_foreign_object_give_the_same_answer(world: World, event: dict[str, Any]) -> None:
    """Otherwise somebody could find out by trying which objects exist."""
    checked = 0
    for (method, path), cells in read_matrix().items():
        last_id = re.findall(r"\{(\w+)\}", path)[-1:]
        for person, cell in zip(PEOPLE, cells, strict=True):
            if cell != "404" or not last_id or last_id == ["decision"]:
                continue
            headers = {**event["people"][person], **idempotency()}
            url, options = request_for(method, path, event)
            invented, _ = request_for(method, path, {**event, "ids": {
                name: str(uuid.uuid4()) if name.endswith("_id") else value for name, value in event["ids"].items()},
                "member_id": str(uuid.uuid4())})
            real, fake = (world.client.request(method, address, headers=headers, **options) for address in (url, invented))
            assert (real.status_code, real.json()["error"]["message"]) == (
                fake.status_code, fake.json()["error"]["message"]), f"{method} {path} as {person}"
            checked += 1
    assert checked > 50


def test_a_certificate_shows_only_public_facts(world: World, event: dict[str, Any]) -> None:
    public = ok(world.client.get(f"{API}/reports/certificates/{event['ids']['certificate_id']}"))
    assert set(public) == {"recipient", "event", "organization", "issued"}
    assert world.client.get(f"{API}/reports/certificates/{uuid.uuid4()}").status_code == 404


def test_nobody_can_choose_a_role(world: World) -> None:
    for path, body in (("users/me", {"full_name": "X", "role": "admin"}), ("users/me", {"full_name": "X", "is_active": True})):
        answer = world.client.patch(f"{API}/{path}", json=body, headers=world.student)
        assert answer.status_code == 422
    assert ok(world.client.get(f"{API}/users/me", headers=world.student))["role"] == "student"


def test_organizers_see_only_judges_they_work_with(world: World) -> None:
    hackathon = world.open_hackathon()  # its organizer has assigned the judge
    mine = world.create_hackathon(title="My next event")
    stranger = world.add_user(UserRole.ORGANIZER, "stranger@test.example")
    foreign = world.create_hackathon(stranger, "Another event")

    def judges(headers: dict[str, str], event_id: str) -> tuple[list[str], list[str]]:
        found = ok(world.client.get(f"{API}/hackathons/{event_id}/evaluators", headers=headers))
        return [person["email"] for person in found["assigned"]], [person["email"] for person in found["available"]]

    assert judges(world.organizer, hackathon) == (["evaluator@test.example"], [])
    assert judges(world.organizer, mine) == ([], ["evaluator@test.example"])
    assert judges(stranger, foreign) == ([], [])


def test_a_role_does_not_change_in_the_middle_of_a_hackathon(world: World) -> None:
    submission = world.evaluated("Smart Campus Energy Monitor")
    people = {"student": world.student, "evaluator": world.evaluator, "organizer": world.organizer}
    paths = {role: f"{API}/users/{world.user_id(headers)}/role" for role, headers in people.items()}
    for role, path in paths.items():
        answer = world.client.patch(path, json={"role": "admin"}, headers=world.admin)
        assert (answer.status_code, answer.json()["error"]["details"]) == (409, {"running_hackathons": 1}), role
    ok(world.client.post(f"{API}/hackathons/{world.submission(submission)['hackathon_id']}/release-results", headers=world.organizer))
    for path in paths.values():
        ok(world.client.patch(path, json={"role": "admin"}, headers=world.admin))
