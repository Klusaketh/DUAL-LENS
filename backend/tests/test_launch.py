"""Judge invitations, consent, own data, retention, virus check and the GitHub reader."""

import hashlib
import json
import socket
import struct
import threading
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.engine import Engine

from app.config import get_settings
from app.database.session import read_session, write_session
from app.demo.documents import make_pdf
from app.models import AuditLog, DocumentSegment, FinalResult, SubmissionFile, User
from app.models.enums import UserRole
from app.models.submission import SubmissionConsent
from app.retention import due_files, purge
from app.services import file_storage, malware_scanner, repository
from app.utils.errors import FileRejectedError, RateLimitedError, RequestValidationFailed, ServiceUnavailableError
from app.utils.time import utc_now
from tests.helpers import REPORT_PAGES, World, error_code, ok

API = "/api/v1"
SPACES = f"{API}/workspaces"


# --- Judge invitations ---------------------------------------------------------------


def invite(world: World, event: str, email: str) -> dict:
    spaces = ok(world.client.get(SPACES, headers=world.organizer))["spaces"]
    space = spaces[0]["id"] if spaces else ok(
        world.client.post(SPACES, headers=world.organizer, json={"name": "Campus"}))["id"]
    return ok(world.client.post(f"{SPACES}/{space}/invite", headers=world.organizer,
                                json={"hackathon_id": event, "email": email}))


def test_an_invited_new_account_becomes_a_judge_without_an_admin(world: World) -> None:
    event = world.create_hackathon()
    invitation = invite(world, event, "New.Judge@test.example")["id"]
    judge = world.add_user(UserRole.STUDENT, "new.judge@test.example")
    path = f"{SPACES}/events/{event}/invitations"
    assert ok(world.client.get(path, headers=world.organizer))[0]["state"] == "pending"

    ok(world.client.post(f"{SPACES}/invitations/{invitation}/accept", headers=judge))

    assert ok(world.client.get(f"{API}/users/me", headers=judge))["role"] == "evaluator"
    assert ok(world.client.get(path, headers=world.organizer))[0]["state"] == "accepted"
    assert world.client.get(f"{API}/hackathons/{event}", headers=judge).status_code == 200
    with read_session() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "USER_ROLE_CHANGED"))


def test_team_members_and_organizers_cannot_become_judges_by_invitation(world: World) -> None:
    event = world.open_hackathon()
    world.draft(event, "My project")
    for email, headers, status in (
        ("student@test.example", world.student, 409), ("admin@test.example", world.admin, 403),
    ):
        invitation = invite(world, event, email)["id"]
        assert world.client.post(f"{SPACES}/invitations/{invitation}/accept", headers=headers).status_code == status
    assert ok(world.client.get(f"{API}/users/me", headers=world.student))["role"] == "student"


def test_one_open_invitation_per_person_and_it_can_be_withdrawn(world: World) -> None:
    event = world.create_hackathon()
    invitation = invite(world, event, "judge@test.example")["id"]
    space = ok(world.client.get(SPACES, headers=world.organizer))["spaces"][0]["id"]
    again = world.client.post(f"{SPACES}/{space}/invite", headers=world.organizer,
                              json={"hackathon_id": event, "email": "JUDGE@test.example"})
    assert error_code(again, 409) == "DUPLICATE"

    other = world.add_user(UserRole.ORGANIZER, "other@test.example")
    path = f"{SPACES}/invitations/{invitation}"
    assert world.client.delete(path, headers=other).status_code == 404
    assert world.client.get(f"{SPACES}/events/{event}/invitations", headers=other).status_code == 404
    ok(world.client.delete(path, headers=world.organizer), 204)
    judge = world.add_user(UserRole.STUDENT, "judge@test.example")
    assert world.client.post(f"{path}/accept", headers=judge).status_code == 404


def test_hosted_judge_registers_without_student_details(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    event = world.create_hackathon()
    invite(world, event, "judge@test.example")
    settings = get_settings()
    settings.auth_mode, settings.supabase_url = "supabase", "https://example.invalid"
    settings.supabase_publishable_key = "test"

    def register(token: str, email: str) -> httpx.Response:
        person = {"id": str(uuid.uuid4()), "email": email, "email_confirmed_at": "2026-10-01"}
        monkeypatch.setattr(httpx, "get", lambda url, headers, timeout: httpx.Response(
            200, json=person, request=httpx.Request("GET", url)))
        return world.client.post(f"{SPACES}/judge-profile", json={"full_name": "New Judge"},
                                 headers={"Authorization": f"Bearer {token}"})

    assert register("stranger-token", "stranger@test.example").status_code == 404
    ok(register("judge-token", "judge@test.example"))
    me = ok(world.client.get(f"{API}/users/me", headers={"Authorization": "Bearer judge-token"}))
    assert me["role"] == "evaluator"


# --- Consent -------------------------------------------------------------------------


def test_nobody_submits_without_the_current_privacy_notice(world: World) -> None:
    item = world.draft(world.open_hackathon(), "Consent project")
    ok(world.upload(item, make_pdf("T", REPORT_PAGES)), 201)
    path = f"{API}/submissions/{item}/submit"
    version = ok(world.client.get(f"{API}/privacy"))["version"]
    refused = {"accept_privacy_notice": False, "notice_version": version}
    outdated = {"accept_privacy_notice": True, "notice_version": "2020-01-01"}
    assert world.client.post(path, headers=world.student).status_code == 422
    assert world.client.post(path, headers=world.student, json=refused).status_code == 422
    assert world.client.post(path, headers=world.student, json=outdated).status_code == 409
    ok(world.submit(item))
    with read_session() as db:
        assert db.scalars(select(SubmissionConsent)).one().notice_version == version


# --- Own data ------------------------------------------------------------------------


def finish(world: World, title: str = "Finished project") -> tuple[str, str]:
    """One project from draft to released result."""
    item = world.evaluated(title)
    event = world.submission(item)["hackathon_id"]
    if world.submission(item)["status"] == "manual_review_required":
        ok(world.finalize(world.pending_review()["review_id"]))
    ok(world.client.post(f"{API}/hackathons/{event}/release-results", headers=world.organizer))
    return event, item


def test_export_contains_the_own_project_but_no_unreleased_score(world: World) -> None:
    world.evaluated("Exported project")
    path = f"{API}/users/me/export"
    project = ok(world.client.get(path, headers=world.student))["teams"][0]["project"]
    assert project["title"] == "Exported project" and "final_score" not in project
    assert ok(world.client.get(path, headers=world.organizer))["teams"] == []


def test_account_is_deleted_after_the_release_and_the_result_stays(world: World) -> None:
    item = world.evaluated("Deleted owner")
    path, mail = f"{API}/users/me/delete", {"email": "student@test.example"}
    assert error_code(world.client.post(path, headers=world.student, json=mail), 409) == "INVALID_STATE"

    if world.submission(item)["status"] == "manual_review_required":
        ok(world.finalize(world.pending_review()["review_id"]))
    event = world.submission(item)["hackathon_id"]
    ok(world.client.post(f"{API}/hackathons/{event}/release-results", headers=world.organizer))
    assert world.client.post(path, headers=world.student, json={"email": "x@test.example"}).status_code == 422
    ok(world.client.post(path, headers=world.student, json=mail), 204)

    assert world.client.get(f"{API}/users/me", headers=world.student).status_code == 401
    with read_session() as db:
        user = db.scalars(select(User).where(User.full_name == "Deleted user")).one()
        assert user.email.endswith("@deleted.invalid") and not user.is_active
        assert db.scalars(select(FinalResult)).one()
        assert db.scalar(select(User).where(User.email == mail["email"])) is None
    assert ok(world.client.get(f"{API}/audit-logs/verify", headers=world.admin))["ok"] is True


def test_admin_cannot_delete_the_own_account(world: World) -> None:
    response = world.client.post(f"{API}/users/me/delete", headers=world.admin, json={"email": "admin@test.example"})
    assert error_code(response, 409) == "INVALID_STATE"


# --- Retention -----------------------------------------------------------------------


def test_retention_deletes_documents_only_after_the_time(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    _, item = finish(world)
    with write_session() as db:
        assert due_files(db, 30) == []
        monkeypatch.setattr("app.retention.utc_now", lambda: utc_now() + timedelta(days=31))
        files = due_files(db, 30)
        assert len(files) == 1 and file_storage.local_path(files[0].storage_path).exists()
        purge(db, files)
        assert due_files(db, 30) == []
    with read_session() as db:
        file = db.scalars(select(SubmissionFile)).one()
        assert file.purged_at and not file_storage.local_path(file.storage_path).exists()
        assert set(db.scalars(select(DocumentSegment.content))) == {""}
        assert db.scalars(select(FinalResult)).one()
        download = f"{API}/submissions/{item}/files/{file.id}/download"
    assert world.client.get(download, headers=world.organizer).status_code == 404


# --- Virus check ---------------------------------------------------------------------


def fake_clamav(answer: bytes) -> tuple[int, list[bytes]]:
    """A tiny ClamAV server for one connection. Returns its port and what it received."""
    server = socket.create_server(("127.0.0.1", 0))
    received: list[bytes] = []

    def serve() -> None:
        connection, _ = server.accept()
        with connection, server:
            stream = connection.makefile("rb")
            assert stream.read(10) == b"zINSTREAM\0"
            while size := struct.unpack("!I", stream.read(4))[0]:
                received.append(stream.read(size))
            connection.sendall(answer)

    threading.Thread(target=serve, daemon=True).start()
    return server.getsockname()[1], received


def test_virus_check(monkeypatch: pytest.MonkeyPatch) -> None:
    assert malware_scanner.check(b"file") == "skipped"
    settings = get_settings()
    settings.malware_scan = "clamav"
    settings.clamav_port, received = fake_clamav(b"stream: OK\0")
    assert malware_scanner.check(b"x" * 150_000) == "clean"
    assert b"".join(received) == b"x" * 150_000
    settings.clamav_port, _ = fake_clamav(b"stream: Eicar-Test-Signature FOUND\0")
    with pytest.raises(FileRejectedError):
        malware_scanner.check(b"virus")
    settings.clamav_port = 1  # nothing listens here
    with pytest.raises(ServiceUnavailableError):
        malware_scanner.check(b"file")


# --- GitHub reader -------------------------------------------------------------------


def entry(path: str, content: bytes, size: int | None = None) -> dict:
    sha = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
    return {"path": path, "mode": "100644", "size": size or len(content), "sha": sha}


def fake_github(monkeypatch: pytest.MonkeyPatch, files: dict[str, bytes], status: int = 200) -> list[httpx.Request]:
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if status != 200:
            return httpx.Response(status, headers={"x-ratelimit-remaining": "0"})
        if request.url.path.endswith("/commits/HEAD"):
            return httpx.Response(200, json={"sha": "a" * 40})
        if "/git/trees/" in request.url.path:
            return httpx.Response(200, json={"tree": [entry(path, content) for path, content in files.items()]})
        return httpx.Response(200, content=files[request.url.path.split("a" * 40 + "/")[1]])

    real = httpx.Client
    monkeypatch.setattr(repository.httpx, "Client",
                        lambda **options: real(transport=httpx.MockTransport(answer), timeout=options["timeout"]))
    return requests


def test_reader_uses_two_api_requests_and_reads_notebooks(monkeypatch: pytest.MonkeyPatch) -> None:
    cells = [
        {"cell_type": "markdown", "source": ["# Crop model"]},
        {"cell_type": "code", "source": "model.fit(x)", "outputs": [{"data": {"image/png": "A" * 90_000}}]},
    ]
    files = {
        "README.md": b"# Project", "src/main.py": b"print(1)", "web/index.html": b"<h1>Hi</h1>",
        "firmware/sensor.c": b"int main(){}", "site/page.php": b"<?php echo 1;",
        "notebooks/train.ipynb": json.dumps({"cells": cells}).encode(),
        "node_modules/x/index.js": b"ignored", "photo.png": b"ignored", "data.py": b"\0binary",
    }
    requests = fake_github(monkeypatch, files)
    get_settings().github_token = type(get_settings().github_token)("secret-token")
    copy = repository.read_repository("https://github.com/team/project.git")
    found = copy.sources

    assert copy.revision == "a" * 40
    assert set(found) == {"README.md", "src/main.py", "web/index.html", "firmware/sensor.c", "site/page.php",
                          "notebooks/train.ipynb"}
    assert "model.fit(x)" in found["notebooks/train.ipynb"] and "AAAA" not in found["notebooks/train.ipynb"]
    api = [request for request in requests if request.url.host == "api.github.com"]
    assert len(api) == 2
    assert {request.headers.get("authorization") for request in api} == {"Bearer secret-token"}
    assert all("authorization" not in request.headers for request in requests if request not in api)
    # Every file of the repository is accounted for, and a skipped folder has one line for all its files.
    assert {line["path"]: (line["status"], line["reason"]) for line in copy.listing if line["path"] not in found} == {
        "node_modules/": ("SKIPPED", "installed packages"),
        "photo.png": ("UNSUPPORTED", "an image: reading text from images (OCR) is not approved"),
        "data.py": ("FAILED", "no text inside"),
    }


def test_important_files_come_first() -> None:
    tree = [entry(f"src/part{number}.py", b"x" * (number + 1)) for number in range(40)]
    tree += [entry("tests/test_app.py", b"t"), entry("src/app.py", b"a"), entry("README.md", b"r")]
    chosen = [item["path"] for item in repository.choose_files(tree)]
    # One file of every kind comes before more of the same kind. So the evaluators see that there are tests.
    assert chosen[:4] == ["README.md", "src/app.py", "tests/test_app.py", "src/part39.py"]
    assert len(chosen) == repository.MAX_FILES


def test_github_limit_and_changed_files_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_github(monkeypatch, {}, status=403)
    with pytest.raises(RateLimitedError):
        repository.read_repository("https://github.com/team/project")
    with pytest.raises(RequestValidationFailed):
        repository.read_repository("https://github.com/team/..")
    wrong = {**entry("a.py", b"original"), "path": "a.py"}
    with pytest.raises(repository.UnreadableTextError, match="changed while it was read"):
        repository._file_text(wrong, b"replaced")


def test_report_shows_which_links_were_read(world: World) -> None:
    item = world.submitted(world.open_hackathon(), "Row project")
    event = world.submission(item)["hackathon_id"]
    row = ok(world.client.get(f"{API}/reports/hackathons/{event}", headers=world.organizer))["submissions"][0]
    assert (row["has_links"], row["links_captured"]) == (False, False)


# --- Server settings -----------------------------------------------------------------


def test_hosted_deletion_also_removes_the_login_and_stops_when_that_fails(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pydantic import SecretStr

    from app.models.enums import UserRole as Role
    from app.services import privacy_service

    settings = get_settings()
    settings.auth_mode, settings.supabase_url = "supabase", "https://example.invalid"
    settings.supabase_service_key = SecretStr("sb_secret_fake")
    called: list[str] = []

    def answer(status: int):
        def request(method: str, url: str, headers: dict, timeout: int) -> httpx.Response:
            called.append(f"{method} {url}")
            assert headers == {"apikey": "sb_secret_fake"}
            return httpx.Response(status, request=httpx.Request(method, url))
        return request

    world.add_user(Role.STUDENT, "leaver@test.example")
    find = select(User).where(User.email == "leaver@test.example")
    monkeypatch.setattr(httpx, "request", answer(500))
    with write_session() as db, pytest.raises(ServiceUnavailableError):
        privacy_service.delete_account(db, db.scalars(find).one())
    monkeypatch.setattr(httpx, "request", answer(200))
    with write_session() as db:  # still there, because the first try changed nothing
        user = db.scalars(find).one()
        privacy_service.delete_account(db, user)
        assert called[-1] == f"DELETE https://example.invalid/auth/v1/admin/users/{user.id}"
    with read_session() as db:
        assert db.scalars(find).one_or_none() is None


def test_health_reports_a_broken_database_with_503(world: World) -> None:
    from app.database.session import get_read_db
    from app.main import app

    class Broken:
        def execute(self, _statement: object) -> None:
            raise RuntimeError("no database")

    app.dependency_overrides[get_read_db] = lambda: Broken()
    try:
        response = world.client.get(f"{API}/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503 and response.json()["database"] == "error"


def test_a_request_during_a_database_outage_gets_a_clean_503(world: World, caplog: pytest.LogCaptureFixture) -> None:
    """The person can try again. Neither the answer nor the log shows the address or the values of the query."""
    from sqlalchemy.exc import OperationalError

    from app.database.session import get_db, get_read_db
    from app.main import app

    def outage() -> None:
        raise OperationalError(
            "SELECT * FROM users WHERE email = :email",
            {"email": "someone@example.com"},
            Exception("connection to server at db.internal.example failed"),
        )

    app.dependency_overrides[get_db] = app.dependency_overrides[get_read_db] = outage
    try:
        answers = [
            world.client.post(f"{API}/auth/login", json={"email": "someone@example.com", "password": "x" * 12}),
            world.client.get(f"{API}/hackathons", headers=world.student),
        ]
    finally:
        app.dependency_overrides.clear()
    assert caplog.text.count("Database not available") == 2
    for response in answers:
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        for hidden in ("someone@example.com", "db.internal.example", "SELECT"):
            assert hidden not in response.text and hidden not in caplog.text


def test_a_public_server_starts_only_with_complete_settings() -> None:
    from pydantic import SecretStr

    settings = get_settings()
    settings.deployment_mode = "hosted"
    with pytest.raises(RuntimeError, match="AUTH_MODE=supabase.*PRIVACY_CONTACT"):
        settings.check_deployment()
    settings.auth_mode, settings.storage_mode, settings.job_mode = "supabase", "supabase", "worker"
    settings.database_url = "postgresql+psycopg://user@db.example/app"
    settings.supabase_url, settings.supabase_publishable_key = "https://example.invalid", "public"
    settings.supabase_service_key = SecretStr("sb_secret_fake")
    settings.cors_origins, settings.institution_name = "https://dual-lens.example", "College"
    with pytest.raises(RuntimeError, match="incomplete: PRIVACY_CONTACT"):
        settings.check_deployment()
    settings.privacy_contact = "privacy@example.edu"
    settings.check_deployment()
    for weak in ("disable", "allow", "prefer"):
        settings.database_url = f"postgresql+psycopg://user@db.example/app?sslmode={weak}"
        with pytest.raises(RuntimeError, match="encrypted"):
            settings.check_deployment()
    settings.database_url = "postgresql+psycopg://user@db.example/app?sslmode=verify-full"
    settings.check_deployment()
    settings.ai_mode = "real"
    with pytest.raises(RuntimeError, match="incomplete: REAL_JOB_LIMIT"):
        settings.check_deployment()


@pytest.mark.parametrize("mark", ["RENDER", "VERCEL", "DYNO", "K_SERVICE", "FLY_APP_NAME"])
def test_the_demo_login_never_starts_on_a_hosting_service(monkeypatch: pytest.MonkeyPatch, mark: str) -> None:
    get_settings().check_deployment()  # on the own computer it is fine
    monkeypatch.setenv(mark, "true")
    with pytest.raises(RuntimeError, match=f"public server .{mark}.*DEPLOYMENT_MODE=hosted"):
        get_settings().check_deployment()


@pytest.mark.parametrize(
    ("origin", "allowed"),
    [
        ("http://localhost:3100", True), ("http://127.0.0.1:3100", True), ("http://192.168.1.20:3100", True),
        ("http://laptop.local:3100", True), ("https://dual-lens.vercel.app", False), ("http://8.8.8.8:3100", False),
        ("http://localhost:3100, https://dual-lens.example", False), ("https://localhost.evil.example", False), ("*", False),
    ],
)
def test_the_demo_login_is_only_for_the_own_computer_and_network(origin: str, allowed: bool) -> None:
    settings = get_settings()
    settings.cors_origins = origin
    if allowed:
        return settings.check_deployment()
    with pytest.raises(RuntimeError, match="public server"):
        settings.check_deployment()


def test_a_login_lasts_at_most_eight_hours(monkeypatch: pytest.MonkeyPatch) -> None:
    from pydantic import ValidationError

    from app.config import Settings

    for minutes in ("0", "481", "100000"):
        monkeypatch.setenv("ACCESS_TOKEN_MINUTES", minutes)
        with pytest.raises(ValidationError):
            Settings()


def test_a_remote_database_is_always_encrypted() -> None:
    from app.database.session import postgres_options

    address = "postgresql+psycopg://user@{}/app"
    assert postgres_options(address.format("db.example"))["sslmode"] == "require"
    assert postgres_options(address.format("10.0.0.5"))["sslmode"] == "require"
    assert "sslmode" not in postgres_options(address.format("localhost"))
    assert "sslmode" not in postgres_options(address.format("db.example") + "?sslmode=verify-full")  # stronger stays
    get_settings().database_ca_file = Path("/etc/secrets/ca.crt")
    checked = postgres_options(address.format("db.example"))
    assert (checked["sslmode"], checked["sslrootcert"]) == ("verify-full", "/etc/secrets/ca.crt")
    assert "sslmode" not in postgres_options(address.format("localhost"))


def test_the_report_does_not_get_slower_with_every_project(world: World) -> None:
    """The organizer's page loads it every few seconds, so the number of queries must stay the same."""
    hackathon_id = world.open_hackathon()
    path = f"/api/v1/reports/hackathons/{hackathon_id}"
    statements: list[str] = []

    def record(_connection, _cursor, statement, *_rest) -> None:
        statements.append(statement)

    def queries_for_report() -> int:
        statements.clear()
        ok(world.client.get(path, headers=world.organizer))
        return len(statements)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        world.submitted(hackathon_id, "Project 1")
        with_one = queries_for_report()
        for number in range(2, 6):
            student = world.add_user(UserRole.STUDENT, f"student{number}@test.example")
            world.submitted(hackathon_id, f"Project {number}", student)
        assert queries_for_report() == with_one
        assert not any("sources" in statement for statement in statements)  # the code itself is not loaded
    finally:
        event.remove(Engine, "before_cursor_execute", record)
