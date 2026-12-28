"""Who may see and do what (TC-SEC-01 to TC-SEC-08 and login rules)."""

import json
import re
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import jwt
import pytest
from sqlalchemy import text, update

from app.ai.prompts import START_MARKER, SYSTEM_PROMPT
from app.config import get_settings
from app.database.session import write_session
from app.demo.documents import make_pdf
from app.main import app
from app.models import User
from app.models.enums import UserRole
from app.security.auth import ALGORITHM, AUDIENCE, ISSUER, create_access_token
from app.seed import create_user
from app.utils.time import utc_now
from tests.fake_providers import http_error, install, openai_reply
from tests.helpers import REPORT_PAGES, World, error_code, good_output, idempotency, make_package, ok
from tests.postgres import owner_session

API = "/api/v1"
ANY_ID = str(uuid.uuid4())
SUBMISSION_BODY = {"project_title": "Changed", "project_description": "Changed"}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- Login ---------------------------------------------------------------------------


def test_every_endpoint_except_the_public_ones_needs_a_login(world: World) -> None:
    # A certificate is public on purpose: anyone who has its random link can verify it.
    open_endpoints = {
        f"{API}/health", f"{API}/ready", f"{API}/auth/login", f"{API}/privacy", f"{API}/reports/certificates/{{certificate_id}}",
    }
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if path not in open_endpoints:
                url = re.sub(r"\{[^}]+\}", ANY_ID, path)
                assert error_code(world.client.request(method, url), 401) == "UNAUTHENTICATED", f"{method} {path}"
                checked += 1
    assert checked > 35


def test_forged_and_expired_tokens_are_refused(world: World) -> None:
    secret = get_settings().jwt_secret.get_secret_value()
    claims: dict[str, Any] = {
        "sub": world.user_id(world.admin), "aud": AUDIENCE, "iss": ISSUER, "exp": utc_now() + timedelta(hours=1),
        "sid": jwt.decode(world.admin["Authorization"].removeprefix("Bearer "),
                          options={"verify_signature": False})["sid"],
    }

    def status(changes: dict[str, Any], key: str = secret, algorithm: str = ALGORITHM) -> int:
        content = {name: value for name, value in {**claims, **changes}.items() if value is not None}
        token = jwt.encode(content, key, algorithm=algorithm)
        return world.client.get(f"{API}/users/me", headers=bearer(token)).status_code

    assert status({}) == 200
    assert status({}, key="another-secret-that-is-long-enough-0123456789") == 401
    assert status({}, key="", algorithm="none") == 401
    assert status({"exp": utc_now() - timedelta(minutes=1)}) == 401
    assert status({"exp": None}) == 401
    assert status({"aud": "another-service"}) == 401
    assert status({"sub": ANY_ID}) == 401  # no such user
    assert status({"sid": None}) == 401
    assert status({"sid": ANY_ID}) == 401  # a login that the server does not know
    assert status({"sub": world.user_id(world.student)}) == 401  # the login of another person


def test_role_and_active_flag_are_read_from_the_database_every_time(world: World) -> None:
    student_id = world.user_id(world.student)
    role_path = f"{API}/users/{student_id}/role"
    assert error_code(world.client.patch(role_path, json={"role": "admin"}, headers=world.student), 403) == "FORBIDDEN"
    own_role = world.client.patch(f"{API}/users/me", json={"full_name": "X", "role": "admin"}, headers=world.student)
    assert error_code(own_role, 422) == "VALIDATION_ERROR"

    assert world.client.get(f"{API}/reviews/pending", headers=world.student).status_code == 403
    ok(world.client.patch(role_path, json={"role": "evaluator"}, headers=world.admin))
    assert world.client.get(f"{API}/reviews/pending", headers=world.student).status_code == 200  # same token
    with write_session() as db:
        db.execute(update(User).where(User.id == uuid.UUID(student_id)).values(is_active=False))
        db.commit()
    assert world.client.get(f"{API}/reviews/pending", headers=world.student).status_code == 401


def test_login_hides_which_emails_exist_and_is_limited(world: World) -> None:
    with write_session() as db:
        create_user(db, "login@test.example", "Login", UserRole.STUDENT, "correct-password")

    def login(email: str, password: str) -> Any:
        return world.client.post(f"{API}/auth/login", json={"email": email, "password": password})

    assert ok(login("Login@Test.example", "correct-password"))["user"]["role"] == "student"
    wrong, unknown = login("login@test.example", "wrong"), login("nobody@test.example", "wrong")
    assert error_code(wrong, 401) == error_code(unknown, 401)
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    for _ in range(8):
        login("login@test.example", "wrong")
    assert error_code(login("login@test.example", "correct-password"), 429) == "RATE_LIMITED"


def test_validation_errors_never_repeat_the_input(world: World) -> None:
    body = {"email": "a@test.example", "password": {"nested": "my-secret-password"}}
    response = world.client.post(f"{API}/auth/login", json=body)
    assert error_code(response, 422) == "VALIDATION_ERROR"
    assert "my-secret-password" not in response.text


# --- Ownership -------------------------------------------------------------------------


def test_tc_sec_01_student_cannot_reach_another_teams_submission(world: World) -> None:
    hackathon_id = world.open_hackathon()
    path = f"{API}/submissions/{world.draft(hackathon_id, 'Private project')}"
    file_id = ok(world.client.post(f"{path}/files", files={"file": ("r.pdf", make_pdf("T", REPORT_PAGES))},
                                   headers=world.student), 201)["id"]
    other = world.add_user(UserRole.STUDENT, "other@test.example")
    world.draft(hackathon_id, "Own project", other)

    call = world.client.request
    responses = [
        call("GET", path, headers=other),
        call("PATCH", path, json=SUBMISSION_BODY, headers=other),
        call("POST", f"{path}/files", files={"file": ("r.pdf", b"%PDF-")}, headers=other),
        call("GET", f"{path}/files/{file_id}/download", headers=other),
        call("DELETE", f"{path}/files/{file_id}", headers=other),
        world.submit(path.rsplit("/", 1)[1], other),
        call("POST", f"{path}/reopen", headers=other),
        call("GET", f"{path}/evaluations", headers=other),
        call("GET", f"{path}/verification", headers=other),
        call("GET", path.replace("/submissions/", "/reports/submissions/"), headers=other),
    ]
    assert [error_code(response, 404) for response in responses] == ["NOT_FOUND"] * len(responses)
    visible = ok(world.client.get(f"{API}/submissions", headers=other))["items"]
    assert [item["project_title"] for item in visible] == ["Own project"]
    assert world.client.get(f"{path}/files/{file_id}/download", headers=world.student).status_code == 200


def test_tc_sec_02_only_evaluators_can_finalize(world: World) -> None:
    world.evaluated("Crop Disease Scanner")
    review_id = world.pending_review()["review_id"]
    for user in (world.student, world.organizer, world.admin):
        assert error_code(world.finalize(review_id, user), 403) == "FORBIDDEN"


def test_tc_sec_03_evaluator_must_be_assigned(world: World) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    review_id = world.pending_review()["review_id"]
    stranger = world.add_user(UserRole.EVALUATOR, "stranger@test.example")
    assert ok(world.client.get(f"{API}/reviews/pending", headers=stranger))["items"] == []
    assert error_code(world.finalize(review_id, stranger), 404) == "NOT_FOUND"
    for path in (f"reviews/{review_id}", f"submissions/{submission_id}", f"submissions/{submission_id}/evaluations",
                 f"reports/submissions/{submission_id}"):
        assert error_code(world.client.get(f"{API}/{path}", headers=stranger), 404) == "NOT_FOUND"


def test_organizers_see_only_their_own_hackathons(world: World) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    other = world.add_user(UserRole.ORGANIZER, "other-organizer@test.example")
    for path in (f"hackathons/{hackathon_id}", f"hackathons/{hackathon_id}/evaluators", f"submissions/{submission_id}",
                 f"reports/hackathons/{hackathon_id}", f"reports/hackathons/{hackathon_id}/export.csv",
                 f"audit-logs?hackathon_id={hackathon_id}"):
        assert error_code(world.client.get(f"{API}/{path}", headers=other), 404) == "NOT_FOUND"
    headers = {**other, **idempotency()}
    for path in (f"hackathons/{hackathon_id}/evaluate", f"submissions/{submission_id}/evaluate",
                 f"submissions/{submission_id}/send-to-review", f"hackathons/{hackathon_id}/release-results"):
        assert error_code(world.client.post(f"{API}/{path}", headers=headers), 404) == "NOT_FOUND"
    assert ok(world.client.get(f"{API}/hackathons", headers=other))["items"] == []


@pytest.mark.parametrize(
    ("method", "path", "allowed"),
    [
        ("POST", "hackathons", "organizer"),
        ("POST", f"hackathons/{ANY_ID}/rubrics", "organizer"),
        ("POST", f"rubrics/{ANY_ID}/approve", "organizer"),
        ("POST", f"hackathons/{ANY_ID}/evaluate", "organizer"),
        ("POST", f"submissions/{ANY_ID}/evaluate", "organizer"),
        ("POST", f"hackathons/{ANY_ID}/release-results", "organizer"),
        ("POST", f"hackathons/{ANY_ID}/teams", "student"),
        ("POST", "submissions", "student"),
        ("POST", f"submissions/{ANY_ID}/submit", "student"),
        ("GET", "reviews/pending", "evaluator"),
        ("POST", f"reviews/{ANY_ID}/finalize", "evaluator"),
        ("GET", "users", "admin"),
        ("PATCH", f"users/{ANY_ID}/role", "admin"),
        ("GET", "audit-logs/verify", "admin"),
    ],
)
def test_role_matrix(world: World, method: str, path: str, allowed: str) -> None:
    for role in ("student", "organizer", "evaluator", "admin"):
        status = world.client.request(method, f"{API}/{path}", headers=getattr(world, role)).status_code
        assert (status == 403) == (role != allowed), f"{role}: {status}"


def test_team_members_cannot_judge_their_own_hackathon(world: World) -> None:
    """Conflict of interest (OD-23), also when the role or the team changed later."""
    submission_id = world.evaluated("Crop Disease Scanner")
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    path = f"{API}/users/{world.user_id(world.student)}/role"
    change = world.client.patch(path, json={"role": "evaluator"}, headers=world.admin)
    assert error_code(change, 409) == "INVALID_STATE"  # not while the own team is still in the race
    with write_session() as db:
        db.execute(update(User).where(User.id == uuid.UUID(world.user_id(world.student))).values(role=UserRole.EVALUATOR))
        db.commit()
    assert error_code(world.assign(hackathon_id, world.student), 422) == "VALIDATION_ERROR"

    with write_session() as db:  # even if the assignment exists somehow
        ids = {"h": uuid.UUID(hackathon_id).hex, "u": uuid.UUID(world.user_id(world.student)).hex,
               "o": uuid.UUID(world.user_id(world.organizer)).hex, "now": utc_now().replace(tzinfo=None)}
        db.execute(text("INSERT INTO hackathon_evaluators (hackathon_id, user_id, assigned_by, created_at) "
                        "VALUES (:h, :u, :o, :now)"), ids)
        db.commit()
    assert error_code(world.finalize(world.pending_review()["review_id"], world.student), 403) == "FORBIDDEN"


# --- Stored results and files ----------------------------------------------------------------


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE final_results SET final_score = '99.000'",
        "DELETE FROM final_results",
        "UPDATE evaluations SET calculated_total = '99.00'",
        "DELETE FROM evaluations",
        "UPDATE criterion_scores SET score = '1.00'",
        "DELETE FROM evidence_references",
        "UPDATE verification_results SET decision = 'auto_finalize_eligible'",
        "UPDATE manual_reviews SET justification = 'changed afterwards, long enough to pass'",
        "UPDATE manual_review_scores SET score = '1.00'",
        "UPDATE rubric_criteria SET max_score = '99.00'",
        "UPDATE rubrics SET title = 'changed'",
        "UPDATE audit_logs SET action = 'NOTHING'",
        "DELETE FROM audit_logs",
    ],
)
def test_tc_sec_04_the_database_refuses_to_change_results(world: World, statement: str) -> None:
    world.evaluated("Crop Disease Scanner")
    ok(world.finalize(world.pending_review()["review_id"]))
    with write_session() as db, pytest.raises(Exception, match="append-only|cannot be|immutable|permission denied"):
        db.execute(text(statement))
    with owner_session() as db, pytest.raises(Exception, match="append-only|cannot be|immutable"):
        db.execute(text(statement))  # not even the owner of the database, unless the protection is removed first


def test_tc_sec_05_program_renamed_to_pdf_is_rejected(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Malware")
    response = world.upload(submission_id, b"MZ\x90\x00" + b"\x00" * 500, "report.pdf")
    assert error_code(response, 400) == "FILE_REJECTED"
    assert world.submission(submission_id)["files"] == []
    assert not [path for path in Path(get_settings().upload_dir).rglob("*") if path.is_file()]


def test_tc_sec_06_large_files_are_rejected(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Large")
    limit = get_settings().max_file_bytes
    for size in (limit + 1, 16 * 1024 * 1024, 20 * 1024 * 1024):
        assert error_code(world.upload(submission_id, b"%PDF-" + b"0" * (size - 5)), 413) == "FILE_TOO_LARGE"


def test_uploads_use_generated_names_outside_any_public_folder(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Path attack")
    file = ok(world.upload(submission_id, make_pdf("T", REPORT_PAGES), "../../../evil.pdf"), 201)
    assert file["original_filename"] == "evil.pdf"
    stored = [path for path in Path(get_settings().upload_dir).rglob("*") if path.is_file()]
    assert [path.name for path in stored] == [f"{file['id']}.pdf"]
    for path in ("/uploads", f"/{stored[0].name}", f"{API}/uploads/{stored[0].name}"):
        assert world.client.get(path).status_code == 404


# --- What leaves the API ------------------------------------------------------------------------


def test_tc_sec_07_students_see_nothing_before_the_release(world: World) -> None:
    submission_id = world.evaluated("Smart Campus Energy Monitor")
    report = f"{API}/reports/submissions/{submission_id}"
    assert error_code(world.client.get(report, headers=world.student), 404) == "NOT_FOUND"
    for path in ("evaluations", "verification"):
        response = world.client.get(f"{API}/submissions/{submission_id}/{path}", headers=world.student)
        assert error_code(response, 404) == "NOT_FOUND"
    own = world.client.get(f"{API}/submissions/{submission_id}", headers=world.student)
    assert ok(own)["results_released"] is False
    assert not [word for word in ("83.5", "82.00", "total", "score") if word in own.text]

    hackathon_id = world.submission(submission_id)["hackathon_id"]
    ok(world.client.post(f"{API}/hackathons/{hackathon_id}/release-results", headers=world.organizer))
    result = ok(world.client.get(report, headers=world.student))
    assert result["final_score_display"] == "83.50"
    assert set(result) == {"project_title", "final_score_display", "criteria", "strengths", "recommendations"}


def test_tc_sec_08_responses_contain_no_prompts_and_no_keys(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_MODE", "real")
    get_settings.cache_clear()
    server_a, server_b = install(monkeypatch)
    server_a.answers = [openai_reply(json.dumps(good_output(make_package())))]
    server_b.answers = [http_error(401)]  # providers sometimes repeat a part of the key in such errors
    submission_id = world.evaluated("No secrets")
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    jobs = ok(world.client.get(f"{API}/submissions/{submission_id}/evaluations", headers=world.admin))["items"]

    paths = [
        "health", "users", "hackathons", "submissions", f"submissions/{submission_id}/evaluations",
        f"submissions/{submission_id}/verification", f"reports/submissions/{submission_id}",
        f"reports/hackathons/{hackathon_id}", f"reviews/{world.pending_review()['review_id']}", "audit-logs?limit=100",
        *(f"evaluations/{item['id']}?include_raw=true" for item in jobs[0]["evaluations"]),
    ]
    secrets = ["test-openai-key", "test-anthropic-key", "test-secret", get_settings().jwt_secret.get_secret_value(),
               SYSTEM_PROMPT[:50], "Support every score with at least one quote", START_MARKER]
    for path in paths:
        response = world.client.get(f"{API}/{path}", headers=world.admin)
        ok(response)
        assert not [secret for secret in secrets if secret in response.text], path


def test_unexpected_errors_show_no_details(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def crash(*_: Any) -> None:
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr("app.services.hackathon_service.create_hackathon", crash)
    body = {"title": "Crash", "problem_statement": "x", "submission_deadline": "2099-01-01T00:00:00Z"}
    response = world.client.post(f"{API}/hackathons", json=body, headers=world.organizer)
    assert error_code(response, 500) == "INTERNAL_ERROR"
    assert "secret internal detail" not in response.text


def test_csv_cells_cannot_start_a_formula(world: World) -> None:
    hackathon_id = world.open_hackathon()
    world.draft(hackathon_id, '=HYPERLINK("https://evil.example")')
    response = world.client.get(f"{API}/reports/hackathons/{hackathon_id}/export.csv", headers=world.organizer)
    assert response.status_code == 200
    assert "'=HYPERLINK" in response.text


def test_review_request_refuses_extra_fields(world: World) -> None:
    """The total, the reviewer and the time always come from the server."""
    world.evaluated("Crop Disease Scanner")
    path = f"{API}/reviews/{world.pending_review()['review_id']}/finalize"
    body = {"criterion_scores": [], "justification": "x" * 30, "final_score": "100"}
    response = world.client.post(path, json=body, headers={**world.evaluator, **idempotency()})
    assert error_code(response, 422) == "VALIDATION_ERROR"


def test_token_contains_only_ids_and_times() -> None:
    token = create_access_token(uuid.UUID(ANY_ID), uuid.uuid4())
    claims = jwt.decode(token, options={"verify_signature": False})
    assert set(claims) == {"sub", "sid", "aud", "iss", "iat", "exp"}
