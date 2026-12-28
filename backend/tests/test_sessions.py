"""Login, logout, blocked accounts, limits and what the audit log says about them."""

import logging
import time
import uuid
from datetime import timedelta
from typing import Any

import httpx
import jwt
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.database.session import read_session, write_session
from app.models import AuditLog, UserSession
from app.models.enums import UserRole
from app.security import hosted
from app.seed import create_user
from app.services import audit_service
from app.utils import logs
from app.utils.time import utc_now
from tests.helpers import World, error_code, ok

API = "/api/v1"
PASSWORD = "correct-horse-battery-9"


@pytest.fixture
def account(world: World) -> dict[str, Any]:
    with write_session() as db:
        user = create_user(db, "login@test.example", "Login Test", UserRole.STUDENT, PASSWORD)
        return {"id": user.id, "email": user.email}


def login(world: World, email: str = "login@test.example", password: str = PASSWORD) -> httpx.Response:
    return world.client.post(f"{API}/auth/login", json={"email": email, "password": password})


def logged_in(world: World) -> dict[str, str]:
    return {"Authorization": f"Bearer {ok(login(world))['access_token']}"}


def me(world: World, headers: dict[str, str]) -> int:
    return world.client.get(f"{API}/users/me", headers=headers).status_code


def entries(*actions: str) -> list[AuditLog]:
    with read_session() as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action.in_(actions)).order_by(AuditLog.sequence_no)))


# --- Logout and blocked accounts ----------------------------------------------------------


def test_a_copied_token_is_useless_after_the_logout(world: World, account: dict) -> None:
    here, elsewhere = logged_in(world), logged_in(world)
    copied = dict(here)
    ok(world.client.post(f"{API}/auth/logout", json={}, headers=here), 204)
    assert error_code(world.client.get(f"{API}/users/me", headers=copied), 401) == "UNAUTHENTICATED"
    assert me(world, elsewhere) == 200  # another device stays logged in
    assert world.client.post(f"{API}/auth/logout", json={}, headers=copied).status_code == 401
    assert me(world, logged_in(world)) == 200


def test_logout_everywhere_ends_every_login_of_this_person_only(world: World, account: dict) -> None:
    devices = [logged_in(world) for _ in range(3)]
    ok(world.client.post(f"{API}/auth/logout", json={"everywhere": True}, headers=devices[0]), 204)
    assert [me(world, device) for device in devices] == [401, 401, 401]
    assert me(world, world.organizer) == 200
    entry = entries("LOGOUT")[-1]
    assert (entry.actor_id, entry.details) == (account["id"], {"everywhere": True, "ended_logins": 3})


def test_an_admin_blocks_an_account_and_its_logins_end_at_once(world: World, account: dict) -> None:
    device = logged_in(world)
    status = f"{API}/users/{account['id']}/status"
    for other in (world.student, world.organizer, world.evaluator):
        assert error_code(world.client.patch(status, json={"is_active": False}, headers=other), 403) == "FORBIDDEN"
    assert ok(world.client.patch(status, json={"is_active": False}, headers=world.admin))["is_active"] is False
    assert me(world, device) == 401
    refused = login(world)
    assert (error_code(refused, 401), refused.json()["error"]["message"]) == (
        "UNAUTHENTICATED", "The email or password is wrong.")  # says nothing about the account

    ok(world.client.patch(status, json={"is_active": True}, headers=world.admin))
    assert me(world, device) == 401  # the old login stays ended
    assert me(world, logged_in(world)) == 200
    assert [entry.action for entry in entries("ACCOUNT_BLOCKED", "ACCOUNT_UNBLOCKED")] == [
        "ACCOUNT_BLOCKED", "ACCOUNT_UNBLOCKED"]


def test_admins_cannot_block_themselves_or_wake_up_a_deleted_account(world: World, account: dict) -> None:
    own = f"{API}/users/{world.user_id(world.admin)}/status"
    assert error_code(world.client.patch(own, json={"is_active": False}, headers=world.admin), 409) == "INVALID_STATE"
    device = logged_in(world)
    ok(world.client.post(f"{API}/users/me/delete", json={"email": account["email"]}, headers=device), 204)
    assert me(world, device) == 401
    for path, body in (("status", {"is_active": True}), ("role", {"role": "admin"})):
        answer = world.client.patch(f"{API}/users/{account['id']}/{path}", json=body, headers=world.admin)
        assert error_code(answer, 404) == "NOT_FOUND"


def test_a_blocked_account_cannot_become_an_admin(world: World, account: dict) -> None:
    ok(world.client.patch(f"{API}/users/{account['id']}/status", json={"is_active": False}, headers=world.admin))
    promotion = world.client.patch(f"{API}/users/{account['id']}/role", json={"role": "admin"}, headers=world.admin)
    assert error_code(promotion, 409) == "INVALID_STATE"


# --- Limits ---------------------------------------------------------------------------------


def test_one_computer_cannot_try_many_accounts(world: World, account: dict) -> None:
    statuses = [login(world, f"nobody{number}@test.example", "x").status_code for number in range(31)]
    assert statuses == [401] * 30 + [429]
    assert login(world).status_code == 429  # also with the right password
    limits = entries("LIMIT_REACHED")
    assert len(limits) == 1 and limits[0].details["route"] == "/auth/login"  # one entry, not one for each attempt


def test_a_leader_cannot_try_many_addresses(world: World) -> None:
    hackathon = world.open_hackathon()
    world.draft(hackathon, "Guessing")
    team = ok(world.client.get(f"{API}/hackathons/{hackathon}/teams", headers=world.student))[0]["id"]
    statuses = [world.client.post(f"{API}/teams/{team}/members", headers=world.student,
                                  json={"email": f"guess{number}@test.example"}).status_code for number in range(21)]
    assert statuses == [409] * 20 + [429]


# --- The audit log ----------------------------------------------------------------------------


def test_every_login_attempt_leaves_one_entry_without_secrets(world: World, account: dict) -> None:
    response = login(world)
    login(world, password="wrong-password-1")
    login(world, "typed-my-password-here@test.example", "wrong-password-2")
    found = entries("LOGIN_SUCCEEDED", "LOGIN_FAILED")
    assert [(entry.action, entry.outcome, entry.details) for entry in found] == [
        ("LOGIN_SUCCEEDED", "success", {}),
        ("LOGIN_FAILED", "refused", {"reason": "wrong_password"}),
        ("LOGIN_FAILED", "refused", {"reason": "unknown_account"}),
    ]
    assert [entry.entity_id for entry in found] == [account["id"], account["id"], audit_service.NOBODY]
    assert found[0].request_id == response.headers["X-Request-ID"]
    listed = world.client.get(f"{API}/audit-logs?limit=100", headers=world.admin).text
    token = response.json()["access_token"]
    assert not [text for text in (PASSWORD, "wrong-password", "typed-my-password-here", token) if text in listed]


def test_refused_access_is_recorded_with_person_object_and_request(world: World) -> None:
    item = world.draft(world.open_hackathon(), "Private")
    other = world.add_user(UserRole.STUDENT, "curious@test.example")
    before = len(entries("ACCESS_REFUSED"))
    foreign = world.client.get(f"{API}/submissions/{item}", headers=other)
    role = world.client.get(f"{API}/users", headers=other)
    assert (error_code(foreign, 404), error_code(role, 403)) == ("NOT_FOUND", "FORBIDDEN")
    first, second = entries("ACCESS_REFUSED")[before:]
    assert (str(first.actor_id), first.entity_type, str(first.entity_id)) == (world.user_id(other), "submission", item)
    assert (first.outcome, first.details["reason"], first.request_id) == (
        "refused", "not_own_object", foreign.headers["X-Request-ID"])
    assert (second.details["reason"], second.details["route"]) == ("role", "/users")
    found = ok(world.client.get(f"{API}/audit-logs?request_id={role.headers['X-Request-ID']}", headers=world.admin))
    assert [entry["sequence_no"] for entry in found["items"]] == [second.sequence_no]


def test_the_answer_does_not_say_whether_an_object_exists(world: World) -> None:
    submission = world.evaluated("Crop Disease Scanner")
    review = world.pending_review()["review_id"]
    evaluation = ok(world.client.get(f"{API}/submissions/{submission}/evaluations", headers=world.admin)
                    )["items"][0]["evaluations"][0]["id"]
    rubric = ok(world.client.get(f"{API}/reports/submissions/{submission}", headers=world.admin))["rubric"]["id"]
    other = world.add_user(UserRole.ORGANIZER, "other@test.example")
    for path in ("submissions/{}", "reviews/{}", "evaluations/{}", "rubrics/{}"):
        real_id = {"submissions/{}": submission, "reviews/{}": review, "evaluations/{}": evaluation, "rubrics/{}": rubric}[path]
        real, invented = (world.client.get(f"{API}/{path.format(value)}", headers=other) for value in (real_id, uuid.uuid4()))
        assert (real.status_code, real.json()["error"]["message"]) == (404, invented.json()["error"]["message"]), path


def test_nobody_can_fill_the_log_with_refused_requests(world: World) -> None:
    for _ in range(50):
        world.client.get(f"{API}/users", headers=world.student)
    found = entries("ACCESS_REFUSED")
    assert len(found) == 21 and found[-1].details["more_not_recorded"] is True


def test_an_expired_login_is_normal_and_an_invented_one_is_recorded(world: World) -> None:
    claims = jwt.decode(world.student["Authorization"].removeprefix("Bearer "), options={"verify_signature": False})
    secret = get_settings().jwt_secret.get_secret_value()
    expired = jwt.encode({**claims, "exp": utc_now() - timedelta(minutes=1)}, secret, "HS256")
    invented = jwt.encode(claims, "a-guessed-secret-that-is-long-enough", "HS256")
    assert [me(world, {"Authorization": f"Bearer {token}"}) for token in (expired, invented)] == [401, 401]
    assert [entry.details["reason"] for entry in entries("SESSION_REFUSED")] == ["invalid_token"]


def test_reading_confidential_files_and_exports_is_recorded(world: World) -> None:
    item = world.evaluated("Crop Disease Scanner")
    submission = world.submission(item)
    file = f"{API}/submissions/{item}/files/{submission['files'][0]['id']}/download"
    evaluation = ok(world.client.get(f"{API}/submissions/{item}/evaluations", headers=world.admin)
                    )["items"][0]["evaluations"][0]["id"]
    for headers in (world.student, world.organizer, world.evaluator, world.admin):
        assert world.client.get(file, headers=headers).status_code == 200
    export = f"{API}/reports/hackathons/{submission['hackathon_id']}/export.csv"
    assert world.client.get(export, headers=world.organizer).status_code == 200
    ok(world.client.get(f"{API}/evaluations/{evaluation}?include_raw=true", headers=world.admin))
    found = [(entry.action, str(entry.actor_id)) for entry in entries("FILE_DOWNLOADED", "RESULTS_EXPORTED", "RAW_ANSWER_READ")]
    ids = {name: world.user_id(getattr(world, name)) for name in ("organizer", "evaluator", "admin")}
    assert found == [("FILE_DOWNLOADED", ids["organizer"]), ("FILE_DOWNLOADED", ids["evaluator"]),
                     ("FILE_DOWNLOADED", ids["admin"]), ("RESULTS_EXPORTED", ids["organizer"]),
                     ("RAW_ANSWER_READ", ids["admin"])]


def test_no_download_without_an_audit_entry(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    item = world.evaluated("Crop Disease Scanner")
    file = f"{API}/submissions/{item}/files/{world.submission(item)['files'][0]['id']}/download"
    monkeypatch.setattr(audit_service, "record", lambda *_, **__: 1 / 0)
    assert error_code(world.client.get(file, headers=world.admin), 500) == "INTERNAL_ERROR"


# --- Passwords stay out of addresses, answers and the server log ----------------------------------


def test_a_login_in_the_address_is_neither_used_nor_written_down(
    world: World, account: dict, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    address = f"{API}/auth/login?email={account['email']}&password={PASSWORD}"
    for method in ("GET", "POST"):
        response = world.client.request(method, address)
        assert response.status_code in (405, 422) and PASSWORD not in response.text
    assert PASSWORD not in caplog.text


def test_the_server_log_has_no_secrets_even_after_a_crash(
    world: World, account: dict, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def crash(password: str, *_: Any) -> bool:
        raise RuntimeError(f"cannot check password={password} with {get_settings().jwt_secret.get_secret_value()}")

    monkeypatch.setattr("app.api.v1.system.verify_password", crash)
    response = login(world)
    assert error_code(response, 500) == "INTERNAL_ERROR"
    assert "Unexpected error" in caplog.text and "RuntimeError" in caplog.text  # still useful
    for secret in (PASSWORD, get_settings().jwt_secret.get_secret_value()):
        assert secret not in caplog.text and secret not in response.text


def test_the_access_log_of_the_web_server_is_cleaned(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    logs.configure()
    access = logging.getLogger("uvicorn.access")
    access.propagate = True
    assert access.disabled  # our own line has no computer address (utils/request_log.py)
    monkeypatch.setattr(access, "disabled", False)  # but it is clean, too, when somebody switches it on
    with caplog.at_level(logging.INFO, logger="uvicorn.access"):
        access.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", f"/login?email=a@b.example&password={PASSWORD}", "1.1", 200)
    assert PASSWORD not in caplog.text and '"GET /login?email=a@b.example&password=[PASSWORD_REMOVED]' in caplog.text


def test_database_errors_do_not_write_personal_data_into_the_log(world: World, caplog: pytest.LogCaptureFixture) -> None:
    from sqlalchemy.exc import IntegrityError

    with write_session() as db, pytest.raises(IntegrityError) as error:
        create_user(db, "student@test.example", "Twice", UserRole.STUDENT, PASSWORD)
    assert "scrypt" not in str(error.value) and "Twice" not in str(error.value)


# --- Hosted login (Supabase) with a fake service ---------------------------------------------------


class FakeLoginService:
    def __init__(self, monkeypatch: pytest.MonkeyPatch, email: str, user_id: str):
        settings = get_settings()
        settings.auth_mode, settings.supabase_url = "supabase", "https://example.invalid"
        settings.supabase_publishable_key = "test"
        hosted.forget_identities()
        self.person = {"id": user_id, "email": email, "email_confirmed_at": "2026-10-01"}
        self.calls = 0
        self.works = True
        monkeypatch.setattr(httpx, "get", self._answer)

    def _answer(self, url: str, headers: dict[str, str], timeout: int) -> httpx.Response:
        self.calls += 1
        return httpx.Response(200 if self.works else 403, json=self.person, request=httpx.Request("GET", url))

    def token(self, session: str, seconds: float = 3600, level: str = "aal1") -> dict[str, str]:
        claims = {"sub": self.person["id"], "session_id": session, "exp": time.time() + seconds, "jti": uuid.uuid4().hex,
                  "aal": level}
        return {"Authorization": "Bearer " + jwt.encode(claims, "the-key-of-the-login-service-0123456789", "HS256")}


@pytest.fixture
def service(world: World, monkeypatch: pytest.MonkeyPatch) -> FakeLoginService:
    return FakeLoginService(monkeypatch, "student@test.example", world.user_id(world.student))


def test_hosted_logout_also_stops_a_refreshed_token(world: World, service: FakeLoginService) -> None:
    session = str(uuid.uuid4())
    first = service.token(session)
    assert me(world, first) == 200
    ok(world.client.post(f"{API}/auth/logout", json={}, headers=first), 204)
    assert me(world, first) == 401  # at once, although the service still accepts the token
    assert me(world, service.token(session)) == 401  # a new token of the same login
    assert me(world, service.token(str(uuid.uuid4()))) == 200  # a new login
    assert [entry.action for entry in entries("LOGIN_SUCCEEDED", "LOGOUT")] == ["LOGIN_SUCCEEDED", "LOGOUT", "LOGIN_SUCCEEDED"]


def test_a_remembered_token_never_outlives_its_own_time(world: World, service: FakeLoginService) -> None:
    session = str(uuid.uuid4())
    long, short = service.token(session), service.token(session, seconds=1)
    assert [me(world, long), me(world, long), service.calls] == [200, 200, 1]  # the answer is reused
    assert me(world, short) == 200
    service.works = False
    time.sleep(1.1)
    assert me(world, short) == 401
    assert me(world, long) == 200


def test_demo_tokens_and_demo_logins_do_not_work_on_a_hosted_server(world: World, service: FakeLoginService) -> None:
    service.works = False
    assert me(world, world.admin) == 401
    assert login(world).status_code == 401


def test_several_first_requests_make_one_login(world: World, service: FakeLoginService) -> None:
    from concurrent.futures import ThreadPoolExecutor

    token = service.token(str(uuid.uuid4()))
    with ThreadPoolExecutor(6) as pool:
        assert set(pool.map(lambda _: me(world, token), range(6))) == {200}
    with read_session() as db:
        assert len(db.scalars(select(UserSession).where(UserSession.user_id == uuid.UUID(service.person["id"]))).all()) == 2
    assert len(entries("LOGIN_SUCCEEDED")) == 1
