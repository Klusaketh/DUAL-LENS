"""The optional second login step of a hosted server. The login service is a fake, so these tests show our own
rules. A real Supabase project must confirm them before the team switches the setting on (docs/DEPLOYMENT.md, step 2.5)."""

import uuid

import httpx
import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import select

from app.config import Settings, get_settings
from app.database.session import read_session
from app.models import AuditLog, UserSession
from tests.helpers import World, error_code, ok
from tests.test_access_matrix import read_matrix
from tests.test_sessions import FakeLoginService

API = "/api/v1"
BOTH = "aal2"  # the login service writes this into the token after the code was typed
APP = {"id": "11111111-1111-4111-8111-111111111111", "status": "verified"}


def service_for(world: World, monkeypatch: pytest.MonkeyPatch, role: str, needed_for: str = "admin,organizer") -> FakeLoginService:
    service = FakeLoginService(monkeypatch, f"{role}@test.example", world.user_id(getattr(world, role)))
    get_settings().second_factor_roles = needed_for
    return service


def get_me(world: World, headers: dict[str, str]) -> httpx.Response:
    return world.client.get(f"{API}/users/me", headers=headers)


def test_it_is_switched_off_until_the_team_decides(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings.model_fields["second_factor_roles"].default == ""
    service = service_for(world, monkeypatch, "admin", needed_for="")
    assert ok(get_me(world, service.token(str(uuid.uuid4()))))["role"] == "admin"
    assert ok(world.client.get(f"{API}/health"))["second_factor"] is False


def test_the_demo_login_never_asks_for_it(world: World) -> None:
    get_settings().second_factor_roles = "admin"
    ok(get_me(world, world.admin))
    assert ok(world.client.get(f"{API}/health"))["second_factor"] is False


def test_unknown_roles_stop_the_server() -> None:
    with pytest.raises(ValidationError, match="unknown roles: teacher"):
        Settings(second_factor_roles="admin,teacher")
    assert Settings(second_factor_roles=" Organizer, admin ").second_factor_roles == "admin,organizer"


@pytest.mark.parametrize("role", ["admin", "organizer"])
def test_a_password_alone_opens_nothing_for_these_roles(world: World, monkeypatch: pytest.MonkeyPatch, role: str) -> None:
    service = service_for(world, monkeypatch, role)
    session = str(uuid.uuid4())
    public = {path for (_, path), cells in read_matrix().items() if cells[0] == "yes"}
    own_login = {"/workspaces/profile", "/workspaces/judge-profile"}  # before an account exists
    checked = 0
    for method, path in read_matrix():
        if path in public | own_login:
            continue
        address = API + "".join(str(uuid.uuid4()) if "}" in part else part for part in path.replace("{", "}{").split("}"))
        response = world.client.request(method, address, headers=service.token(session))
        assert error_code(response, 403) == "SECOND_FACTOR_REQUIRED", f"{method} {path}"
        checked += 1
    assert checked > 50
    with read_session() as db:
        login = db.scalar(select(UserSession).where(UserSession.id == uuid.UUID(session)))
        refused = db.scalars(select(AuditLog).where(AuditLog.action == "ACCESS_REFUSED")).all()
    assert login is None  # half a login is no login
    assert refused[0].details["reason"] == "second_factor" and str(refused[0].actor_id) == service.person["id"]
    assert ok(get_me(world, service.token(session, level=BOTH)))["role"] == role
    assert ok(world.client.get(f"{API}/health"))["second_factor"] is True


@pytest.mark.parametrize("role", ["evaluator", "student"])
def test_for_everybody_else_it_counts_as_soon_as_an_app_is_connected(
    world: World, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    service = service_for(world, monkeypatch, role)
    ok(get_me(world, service.token(str(uuid.uuid4()))))
    service.person["factors"] = [{**APP, "status": "unverified"}]  # started, but no code was typed
    ok(get_me(world, service.token(str(uuid.uuid4()))))
    service.person["factors"] = [APP]
    assert error_code(get_me(world, service.token(str(uuid.uuid4()))), 403) == "SECOND_FACTOR_REQUIRED"
    ok(get_me(world, service.token(str(uuid.uuid4()), level=BOTH)))


class FakeAccounts:
    """The part of the login service that needs the service key."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, status: int = 200):
        get_settings().supabase_service_key = SecretStr("sb_secret_fake")
        self.status, self.calls = status, []
        monkeypatch.setattr(httpx, "request", self._answer)

    def _answer(self, method: str, url: str, headers: dict[str, str], timeout: int) -> httpx.Response:
        assert headers == {"apikey": "sb_secret_fake"}
        self.calls.append((method, url.removeprefix("https://example.invalid/auth/v1/admin/users/")))
        return httpx.Response(self.status, json=[APP] if method == "GET" else {}, request=httpx.Request(method, url))


def test_an_admin_resets_the_apps_of_somebody_who_lost_the_phone(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    organizer_id = world.user_id(world.organizer)
    path = f"{API}/users/{organizer_id}/second-factor"
    assert error_code(world.client.delete(path, headers=world.admin), 409) == "INVALID_STATE"  # switched off
    service = service_for(world, monkeypatch, "admin")
    admin = service.token(str(uuid.uuid4()), level=BOTH)
    accounts = FakeAccounts(monkeypatch)
    ok(world.client.delete(path, headers=admin), 204)
    assert accounts.calls == [("GET", f"{organizer_id}/factors"), ("DELETE", f"{organizer_id}/factors/{APP['id']}")]
    with read_session() as db:
        open_logins = db.scalars(select(UserSession).where(
            UserSession.user_id == uuid.UUID(organizer_id), UserSession.ended_at.is_(None))).all()
        entry = db.scalar(select(AuditLog).where(AuditLog.action == "SECOND_FACTOR_RESET"))
    assert open_logins == [] and entry.details == {"removed_apps": 1, "ended_logins": 1}
    own = f"{API}/users/{service.person['id']}/second-factor"
    assert error_code(world.client.delete(own, headers=admin), 409) == "INVALID_STATE"  # never the own account


def test_nothing_changes_when_the_login_service_does_not_answer(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    organizer_id = world.user_id(world.organizer)
    service = service_for(world, monkeypatch, "admin")
    FakeAccounts(monkeypatch, status=500)
    response = world.client.delete(f"{API}/users/{organizer_id}/second-factor",
                                   headers=service.token(str(uuid.uuid4()), level=BOTH))
    assert error_code(response, 503) == "SERVICE_UNAVAILABLE"
    with read_session() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "SECOND_FACTOR_RESET")) is None
        assert db.scalars(select(UserSession).where(
            UserSession.user_id == uuid.UUID(organizer_id), UserSession.ended_at.is_(None))).all()
