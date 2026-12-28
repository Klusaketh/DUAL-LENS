"""Secrets and identities are removed before anything leaves the team's own pages.

All secrets here are invented. They are put together while the test runs, so no secret scanner
finds a key in this file.
"""

import json
import logging
import time
import uuid
from collections import Counter
from typing import Any

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.database.session import read_session
from app.demo.documents import make_docx, make_pdf
from app.models import AuditLog, EvaluationJob, FinalResult
from app.services import package_builder, redaction, repository
from app.services.redaction import PART_BREAK, RedactionError, Redactor, clean_json, has_known_secret, remove_secrets
from tests.fake_providers import claude_reply, install, openai_reply
from tests.helpers import REPORT_PAGES, World, good_output, make_package, ok

API = "/api/v1"
OPENAI_KEY = "sk-" + "proj-" + "Ab12Cd34" * 5
GITHUB_TOKEN = "gh" + "p_" + "a1B2c3D4" * 5
CLOUD_KEY = "AK" + "IA" + "Q7W8E9R0T1Y2U3I4"
DATABASE_PASSWORD = "Fake-Db-Pass-9731"
DATABASE_URL = "postgresql" + "://app:" + DATABASE_PASSWORD + "@db.example.com:5432/shop"
LOGIN_PASSWORD = "Fake-Admin-4826"
KEY_LINES = ["-----BEGIN RSA " + "PRIVATE KEY-----", *(f"MIIEfake{number:02d}" + "aB3dE5fG" * 7 for number in range(20)),
             "-----END RSA " + "PRIVATE KEY-----"]
JSON_TOKEN = "ey" + "JhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiJmYWtlIn0." + "c2lnbmF0dXJlLWZha2U"
SECRETS = [OPENAI_KEY, GITHUB_TOKEN, CLOUD_KEY, DATABASE_PASSWORD, LOGIN_PASSWORD, KEY_LINES[5], KEY_LINES[-3], JSON_TOKEN]


# --- The rules ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        OPENAI_KEY, GITHUB_TOKEN, CLOUD_KEY, JSON_TOKEN, DATABASE_URL, "\n".join(KEY_LINES), "\n".join(KEY_LINES[:9]),
        "AI" + "za" + "SyFake0123456789abcdefghijklmnopqrs", "rzp" + "_live_" + "Fake0123456789",
        "xo" + "xb-" + "123456789012-fakefakefake", "Authorization: Bearer " + "abcdef0123456789abcd",
        'const apiKey = "fake1234";', '{"password": "hunter2"}', "DB_PASSWORD=my pass word 1", "Password: admin",
        "Password: admin123.", "the password is Summer2026! today", "client_secret='abc'", "config['password'] = 'geheim12'",
        "<password>abc123</password>", "SMTP_PASS=x9k", "jdbc:mysql://h/db?user=root&password=Root1", "PIN: 482913",
        "Login / Password: admin / admin123", "spring.datasource.password=Pa55", 'login(user="a", password="b1c2")',
        "GROQ_KEY=ab12cd34ef56gh78ij90", "api_key: 9f8e7d6c", 'x = "mysql -u root --password=Secret2 shop"',
    ],
)
def test_secrets_are_found(text: str) -> None:
    counts: Counter[str] = Counter()
    cleaned = remove_secrets(f"Before\n{text}\nafter", counts)
    assert sum(counts.values()) == 1 and "_REMOVED]" in cleaned
    assert cleaned.startswith("Before") and cleaned.endswith("after")
    assert not [secret for secret in SECRETS if secret in cleaned]
    assert remove_secrets(cleaned) == cleaned  # a second run changes nothing


@pytest.mark.parametrize(
    "text",
    [
        'password = request.form["password"]', "password: str", 'type="password"', "max_tokens=16000", 'token_type: "bearer"',
        "ACCESS_TOKEN_EXPIRE_MINUTES=30", "password = getpass()", "Password hashing uses Argon2id with 19 MB",
        "Password: must have 8 characters", '"password": "Enter your password"', "primary_key=True", "API_KEY=your-api-key",
        "API_KEY=${API_KEY}", 'api_key = os.getenv("API_KEY")', "password=user.password", "token: response.data.token",
        "token=session_token", "The token is valid for 60 minutes", "sk-learn is used", "time: 10:30", "key: value",
        "git clone https://github.com/team/project.git", "http://localhost:3100/login", "pass: 95%", "Tests pass: 12 of 12",
        "the password is hashed with SHA256", "criterion_key: innovation", "secret sauce: our model",
    ],
)
def test_normal_text_and_code_stay_as_they_are(text: str) -> None:
    assert remove_secrets(text) == text


def test_a_key_across_several_paragraphs_is_found_and_the_parts_stay_in_place() -> None:
    redactor = Redactor()
    parts = redactor.apply_parts(["How to start", *KEY_LINES, "The end"])
    assert parts == ["How to start", "[PRIVATE_KEY_REMOVED]", *[""] * (len(KEY_LINES) - 1), "The end"]
    assert redactor.summary()["secrets"] == {"private_key": 1}


def test_line_numbers_of_the_evidence_do_not_move() -> None:
    lines = remove_secrets("\n".join(["first", *KEY_LINES, "last"])).split("\n")
    assert len(lines) == len(KEY_LINES) + 2 and lines[-1] == "last"


def test_contact_data_is_removed_but_not_versions_and_numbers() -> None:
    redactor = Redactor()
    assert redactor.apply("Call +91 98765 43210 or write to Some.One@college.ac.in") == "Call [PHONE] or write to [EMAIL]"
    normal = "x==1.2.3, lodash@4.17.21, git@github.com:a/b, x@self.weight, 2026-12-27 10:30, 1700000000000, 3.14159265"
    assert redactor.apply(normal) == normal


@pytest.mark.parametrize(
    "piece",
    ["a", " ", "\n", "9", "password", "password: ", "-----BEGIN PRIVATE " + "KEY-----", "eyJ", "eyJaaaaaaaa.", "://a:", "sk-",
     "a=", 'token="', "+91 ", "a@a.", "bearer ", "<a>", "login/password:", "98765 "],
)
def test_no_text_makes_the_rules_slow(piece: str) -> None:
    started = time.perf_counter()
    Redactor().apply(piece * (150_000 // len(piece)))
    assert time.perf_counter() - started < 3


def test_values_under_a_secret_name_never_reach_a_log_entry() -> None:
    cleaned = clean_json({"password": "short", "user": {"api_key": "x1"}, "note": f"key {OPENAI_KEY}", "count": 3})
    assert cleaned == {"password": "[PASSWORD_REMOVED]", "user": {"api_key": "[PASSWORD_REMOVED]"},
                       "note": "key [API_KEY_REMOVED]", "count": 3}


def test_a_secret_in_a_title_does_not_reach_the_audit_log(world: World) -> None:
    hackathon_id = world.create_hackathon(title=f"Sprint {GITHUB_TOKEN}")
    path = f"{API}/audit-logs?hackathon_id={hackathon_id}"
    entry = ok(world.client.get(path, headers=world.organizer))["items"][0]
    assert entry["details"] == {"title": "Sprint [API_KEY_REMOVED]"}
    assert ok(world.client.get(f"{API}/audit-logs/verify", headers=world.admin))["ok"] is True


# --- From the upload to the evaluators ----------------------------------------------------


def project_with_secrets(world: World, monkeypatch: pytest.MonkeyPatch) -> str:
    """A submitted project of a closed hackathon, with a secret in every place a team can write to."""
    event = world.open_hackathon()
    item = world.draft(event, "Shop")
    pages = (*REPORT_PAGES, f"Database: {DATABASE_URL}", f"Admin login. Password: {LOGIN_PASSWORD}")
    ok(world.upload(item, make_pdf("Shop", pages), "report.pdf"), 201)
    ok(world.upload(item, make_docx("Setup", ["How to start", *KEY_LINES, "The end"]), "setup.docx"), 201)
    ok(world.client.patch(f"{API}/submissions/{item}", headers=world.student, json={
        "project_title": "Shop", "project_description": f"Our bot uses {GITHUB_TOKEN}.",
        "problem_statement": f"Cloud key {CLOUD_KEY}", "tech_stack": f"Token {JSON_TOKEN}",
        "github_url": "https://github.com/some-student/shop"}))
    ok(world.submit(item))
    ok(world.set_status(event, "closed"))
    code = "\n".join(["import os"] * 28 + [f'client = Client("{OPENAI_KEY}")', *KEY_LINES, "print('ready')"])
    monkeypatch.setattr(repository, "read_repository", lambda _url: repository.RepositoryCopy("a" * 40, {
        "app.py": code, ".env.sample": f"SECRET_KEY={LOGIN_PASSWORD}", "README.md": "github.com/some-student/shop"}, []))
    ok(world.client.post(f"{API}/submissions/{item}/snapshot", headers=world.organizer))
    return item


def job_of(submission_id: str) -> EvaluationJob:
    with read_session() as db:
        return db.scalars(select(EvaluationJob).where(EvaluationJob.submission_id == uuid.UUID(submission_id))).one()


def test_no_secret_reaches_an_evaluator_a_judge_or_a_log(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Real mode with fake servers inside the test: look at exactly what would leave the building."""
    monkeypatch.setenv("AI_MODE", "real")
    get_settings.cache_clear()
    server_a, server_b = install(monkeypatch)
    answer = json.dumps(good_output(make_package()))
    server_a.answers, server_b.answers = [openai_reply(answer)], [claude_reply(answer)]
    caplog.set_level(logging.DEBUG)
    item = project_with_secrets(world, monkeypatch)
    ok(world.evaluate(item), 202)

    sent_a, sent_b = server_a.requests[0].content.decode(), server_b.requests[0].content.decode()
    for secret in [*SECRETS, "some-student"]:
        assert secret not in sent_a and secret not in sent_b, secret[:12]
    assert "[PRIVATE_KEY_REMOVED]" in sent_a and "The end" in sent_a  # only the secret is gone
    assert server_a.bodies[0]["input"] == server_b.bodies[0]["messages"][0]["content"]  # the same evidence for both

    job = job_of(item)
    # Two private keys, four keys with a known format or name, two passwords and one token.
    assert job.redaction_summary["secrets"] == {"private_key": 2, "api_key": 4, "password": 2, "login_token": 1}
    assert set(job.redaction_summary["sources"]) == {"report.pdf", "setup.docx", "repo/app.py", "repo/.env.sample"}
    with read_session() as db:
        entries = [entry.details for entry in db.scalars(select(AuditLog))]
    file_ids = [file["id"] for file in world.submission(item)["files"]]
    judge_reads = [world.client.get(f"{API}/submissions/{item}{path}", headers=world.evaluator).text
                   for path in ("", "/evidence", "/evaluations", *(f"/files/{file}/download" for file in file_ids))]
    for place in (json.dumps(job.redaction_summary), json.dumps(entries), caplog.text, *judge_reads):
        assert not [secret[:12] for secret in SECRETS if secret in place]


def test_numbers_of_removed_secrets_are_shown_to_the_judge_and_the_organizer(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = project_with_secrets(world, monkeypatch)
    ok(world.evaluate(item), 202)
    job = ok(world.client.get(f"{API}/submissions/{item}/evaluations", headers=world.organizer))["items"][0]
    assert job["redaction_summary"]["status"] == "done" and job["redaction_summary"]["version"] == redaction.REDACTION_VERSION


# --- When it fails, nothing is sent -------------------------------------------------------


@pytest.mark.parametrize("moment", ["when the job is created", "when the job runs"])
def test_without_clean_text_no_evaluator_is_called_and_a_judge_decides(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, moment: str
) -> None:
    monkeypatch.setenv("AI_MODE", "real")
    get_settings.cache_clear()
    server_a, server_b = install(monkeypatch)
    item = project_with_secrets(world, monkeypatch)
    calls = {"count": 0}
    original_redactor, original_rules = package_builder.redactor_for, redaction.remove_secrets

    def crash(text: str, counts: Any = None) -> str:
        if OPENAI_KEY in text:
            raise RuntimeError(f"cannot read {OPENAI_KEY}")
        return original_rules(text, counts)

    def broken(submission: Any) -> Redactor:
        calls["count"] += 1
        # Creating the job asks twice (package and search for hidden instructions), running it once more.
        if moment == "when the job is created" or calls["count"] > 2:
            monkeypatch.setattr(redaction, "remove_secrets", crash)
        return original_redactor(submission)

    monkeypatch.setattr(package_builder, "redactor_for", broken)
    ok(world.evaluate(item), 202)

    assert (server_a.requests, server_b.requests) == ([], [])
    verification = world.verification(item)
    assert verification["decision"] == "manual_review_required"
    assert verification["reasons"] == ["EVALUATION_A_MISSING", "EVALUATION_B_MISSING", "SANITIZATION_FAILED"]
    # The rules still fail for this text. The judge can work anyway, but never sees the uncleaned text.
    review = world.pending_review()
    pages = [world.client.get(f"{API}/{path}", headers=world.evaluator) for path in (
        f"reviews/{review['review_id']}", f"submissions/{item}", f"submissions/{item}/evidence",
        *(f"submissions/{item}/files/{file['id']}/download" for file in world.submission(item)["files"]))]
    assert [page.status_code for page in pages] == [200] * 5
    assert redaction.NOT_SHOWN in pages[2].text and OPENAI_KEY not in "".join(page.text for page in pages)
    assert OPENAI_KEY not in caplog.text
    assert review["reasons"][-1] == "SANITIZATION_FAILED"
    assert ok(world.finalize(review["review_id"]))["final_score"] == "80.500"  # the judge can decide without an evaluation
    with read_session() as db:
        entry = db.scalars(select(AuditLog).where(AuditLog.action == "SANITIZATION_FAILED")).one()
        assert (entry.outcome, db.scalars(select(FinalResult)).one().source.value) == ("failed", "manual")


def test_the_last_check_stops_a_secret_that_slipped_through(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    item = project_with_secrets(world, monkeypatch)
    monkeypatch.setattr(Redactor, "apply", lambda _self, text: text)  # as if a rule had a mistake
    ok(world.evaluate(item), 202)
    assert world.verification(item)["reasons"][-1] == "SANITIZATION_FAILED"
    page = world.client.get(f"{API}/submissions/{item}/evidence", headers=world.evaluator).text
    assert OPENAI_KEY not in page and redaction.NOT_SHOWN in page


def test_the_last_check_knows_the_formats_and_ignores_placeholders() -> None:
    assert all(has_known_secret(text) for text in (OPENAI_KEY, DATABASE_URL, KEY_LINES[0], JSON_TOKEN))
    assert not has_known_secret(remove_secrets(f"{DATABASE_URL} {OPENAI_KEY} Bearer {JSON_TOKEN}"))


def test_parts_that_do_not_fit_together_are_never_used(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(redaction, "remove_secrets", lambda text, _counts=None: text.replace(PART_BREAK, ""))
    with pytest.raises(RedactionError):
        Redactor().apply_parts(["one", "two"])


# --- Blind evaluation ---------------------------------------------------------------------


def test_names_and_numbers_of_the_team_are_replaced(world: World) -> None:
    from app.database.session import write_session
    from app.models import Submission, User
    from app.models.workspace import StudentProfile

    item = world.draft(world.open_hackathon(), "Names")
    with write_session() as db:
        student = db.get_one(User, uuid.UUID(world.user_id(world.student)))
        student.full_name, student.email = "Ravindra Kumar Test", "2300099999@college.example"
        db.add(StudentProfile(user_id=student.id, institution="sample college", roll_number="23cs777",
                              department="CSE", year=4))
        db.commit()
    with read_session() as db:
        redactor = redaction.redactor_for(db.get_one(Submission, uuid.UUID(item)))
        text = redactor.apply("Built by Ravindra\nKumar Test (23CS777, 2300099999) of Team Names, Sample College. "
                              "RAVINDRA wrote the code. We test the kumara plant.")
    assert text == ("Built by [MEMBER_1]\n ([MEMBER_1], [MEMBER_1]) of [TEAM], [INSTITUTION]. "
                    "[MEMBER_1] wrote the code. We test the kumara plant.")
    assert redactor.summary()["identities"] == {"institution": 1, "name": 4, "team": 1}
