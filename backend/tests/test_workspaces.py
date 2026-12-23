import uuid
from datetime import timedelta

import httpx

from app.config import get_settings
from app.database.session import write_session
from app.models.enums import UserRole
from app.models.workspace import Invitation
from app.utils.time import utc_now
from tests.helpers import ok

BASE = "/api/v1/workspaces"


def test_requests(world):
    client = world.client
    ok(client.post(BASE + "/requests", headers=world.student, json={"name": "Campus"}))
    row = ok(client.get(BASE, headers=world.admin))["requests"][0]
    path = BASE + "/requests/" + row["id"] + "/approve"
    assert client.post(path, headers=world.student).status_code == 403
    ok(client.post(path, headers=world.admin))
    assert ok(client.get(BASE, headers=world.student))["spaces"][0]["name"] == "Campus"


def test_invitations(world):
    client = world.client
    space = ok(client.post(BASE, headers=world.organizer, json={"name": "Campus"}))["id"]
    event = world.create_hackathon()
    path = BASE + "/" + space + "/invite"
    data = {"hackathon_id": event, "email": "evaluator@test.example"}
    other = world.add_user(UserRole.ORGANIZER, "other@test.example")
    assert client.post(path, headers=other, json=data).status_code == 404
    invite = ok(client.post(path, headers=world.organizer, json=data))["id"]
    assert ok(client.get(BASE, headers=world.evaluator))["invitations"][0]["id"] == invite
    accept = BASE + "/invitations/" + invite + "/accept"
    stranger = world.add_user(UserRole.EVALUATOR, "second@test.example")
    assert client.post(accept, headers=stranger).status_code == 404
    assert client.post(accept, headers=world.student).status_code == 403
    assert ok(client.post(accept, headers=world.evaluator))["hackathon_id"] == event
    assert client.post(accept, headers=world.evaluator).status_code == 404
    invite = ok(client.post(path, headers=world.organizer, json=data))["id"]
    with write_session() as db:
        db.get_one(Invitation, uuid.UUID(invite)).expires = utc_now() - timedelta(days=1)
        db.commit()
    assert client.post(BASE + "/invitations/" + invite + "/accept", headers=world.evaluator).status_code == 404


def test_hosted_student(client, monkeypatch):
    settings = get_settings()
    settings.auth_mode = "supabase"
    settings.supabase_url = "https://example.invalid"
    settings.supabase_publishable_key = "test"
    identity = {"id": str(uuid.uuid4()), "email": "s@test.example", "user_metadata": {"role": "admin"}}
    def verify(url, headers, timeout):
        assert headers["Authorization"] == "Bearer test"
        return httpx.Response(200, json=identity, request=httpx.Request("GET", url))
    monkeypatch.setattr(httpx, "get", verify)
    headers = {"Authorization": "Bearer test"}
    data = dict(full_name="Test Student", department="CS", year=2, roll_number="ABC", institution="Campus")
    assert client.post(BASE + "/profile", headers=headers, json=data).status_code == 401
    identity["email_confirmed_at"] = "2026-10-01"
    ok(client.post(BASE + "/profile", headers=headers, json=data))
    assert ok(client.get("/api/v1/users/me", headers=headers))["role"] == "student"
    assert client.post("/api/v1/auth/login", json={"email": identity["email"], "password": "password"}).status_code == 401


def test_private_object_storage(monkeypatch):
    from pydantic import SecretStr
    from app.services import file_storage
    settings = get_settings()
    settings.auth_mode = "supabase"
    settings.storage_mode = "supabase"
    settings.supabase_url = "https://example.invalid"
    settings.supabase_service_key = SecretStr("sb_secret_fake")
    calls = []
    def request(method, url, **kwargs):
        calls.append(method)
        assert url == "https://example.invalid/storage/v1/object/submissions/example"
        assert not kwargs["follow_redirects"]
        assert kwargs["headers"]["apikey"] == "sb_secret_fake"
        return httpx.Response(200, content=b"test", request=httpx.Request(method,url))
    monkeypatch.setattr(httpx, "request", request)
    file_storage.save("example", b"test")
    assert file_storage.download("example") == b"test"
    file_storage.delete("example")
    assert calls == ["POST","GET","DELETE"]
