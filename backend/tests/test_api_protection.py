"""How the API protects itself: size, time and number of requests, headers, other websites."""

import asyncio
import uuid
from collections.abc import Iterator

import pytest
from starlette.exceptions import HTTPException
from starlette.requests import Request

from app.config import get_settings
from app.demo.documents import make_pdf
from app.main import app
from app.security import rate_limit, request_limits
from app.security.refusals import client_address
from tests.helpers import REPORT_PAGES, World, error_code, ok

API = "/api/v1"
JSON = {"Content-Type": "application/json"}


# --- Size ------------------------------------------------------------------------


def pieces(total: int, start: bytes = b"") -> Iterator[bytes]:
    """A body without a Content-Length header. Its size is known only at the end."""
    yield start
    for _ in range(total // 65536):
        yield b" " * 65536


def test_a_long_body_without_a_length_is_refused_while_it_arrives(world: World) -> None:
    sent = []

    def body() -> Iterator[bytes]:
        for piece in pieces(40 * 1024 * 1024, b'{"email": "'):
            sent.append(len(piece))
            yield piece

    response = world.client.post(f"{API}/auth/login", content=body(), headers=JSON)
    assert error_code(response, 413) == "FILE_TOO_LARGE"
    assert "content-length" not in response.request.headers


def test_a_named_length_above_the_limit_is_refused_at_once(world: World) -> None:
    big = {"project_title": "x" * (request_limits.MAX_JSON_BYTES + 1)}
    assert error_code(world.client.post(f"{API}/submissions", json=big, headers=world.student), 413) == "FILE_TOO_LARGE"


def test_only_the_upload_of_a_document_may_be_larger(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Large File")
    two_megabytes = make_pdf("Large", REPORT_PAGES) + b"\n%" + b"0" * (2 * 1024 * 1024)
    ok(world.upload(submission_id, two_megabytes), 201)
    form = {"file": ("a.pdf", pieces_file(request_limits.MAX_UPLOAD_BYTES + 1))}
    response = world.client.post(f"{API}/submissions/{submission_id}/files", files=form, headers=world.student)
    assert error_code(response, 413) == "FILE_TOO_LARGE"


def pieces_file(size: int) -> bytes:
    return b"%PDF-" + b"0" * size


def test_an_upload_form_has_one_file_and_short_fields(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Form")
    path = f"{API}/submissions/{submission_id}/files"
    two = [("file", ("a.pdf", b"%PDF-1")), ("file", ("b.pdf", b"%PDF-2"))]
    assert world.client.post(path, files=two, headers=world.student).status_code == 400
    long = {"category": "x" * 5000}
    assert world.client.post(path, files=two[:1], data=long, headers=world.student).status_code == 400


# --- Time ------------------------------------------------------------------------


def slow_request(monkeypatch: pytest.MonkeyPatch, content_type: bytes) -> str:
    """One byte, and then nothing. Returns what the application sees."""
    monkeypatch.setattr(request_limits, "BODY_SECONDS", 0.05)
    monkeypatch.setattr(request_limits, "UPLOAD_SECONDS", 0.4)
    messages = [{"type": "http.request", "body": b"{", "more_body": True}]

    async def receive() -> dict:
        if messages:
            return messages.pop()
        await asyncio.sleep(0.2)
        return {"type": "http.request", "body": b"}", "more_body": False}

    async def application(scope: dict, receive: object, send: object) -> None:
        body = await Request(scope, receive).body()
        scope["seen"] = body.decode()

    scope = {"type": "http", "method": "POST", "path": "/", "headers": [(b"content-type", content_type)]}

    async def run() -> None:
        await request_limits.BodyTimeLimit(application)(scope, receive, None)

    asyncio.run(run())
    return scope["seen"]


def test_a_body_that_never_ends_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(HTTPException) as stopped:
        slow_request(monkeypatch, b"application/json")
    assert stopped.value.status_code == 408


def test_an_upload_has_more_time_than_a_form(monkeypatch: pytest.MonkeyPatch) -> None:
    assert slow_request(monkeypatch, b"multipart/form-data; boundary=x") == "{}"


# --- Number of requests ----------------------------------------------------------


def test_one_person_cannot_send_requests_without_end(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rate_limit.request_limiter, "max_calls", 5)
    statuses = [world.client.get(f"{API}/users/me", headers=world.student).status_code for _ in range(7)]
    assert statuses == [200] * 5 + [429] * 2
    ok(world.client.get(f"{API}/users/me", headers=world.organizer))  # nobody else is affected


@pytest.mark.parametrize(
    ("limiter", "who", "method", "path"),
    [
        ("upload_limiter", "student", "POST", "/submissions/{id}/files"),
        ("capture_limiter", "organizer", "POST", "/submissions/{id}/snapshot"),
        ("export_limiter", "organizer", "GET", "/reports/hackathons/{id}/export.csv"),
        ("export_limiter", "student", "GET", "/users/me/export"),
        ("export_limiter", "student", "GET", "/submissions/{id}/files/{id}/download"),
        ("invite_limiter", "organizer", "POST", "/workspaces/{id}/invite"),
    ],
)
def test_expensive_actions_have_their_own_limit(
    world: World, monkeypatch: pytest.MonkeyPatch, limiter: str, who: str, method: str, path: str
) -> None:
    monkeypatch.setattr(getattr(rate_limit, limiter), "max_calls", 2)
    body = {"hackathon_id": str(uuid.uuid4()), "email": "judge@test.example"} if "invite" in path else None
    statuses = [
        world.client.request(method, API + path.replace("{id}", str(uuid.uuid4())), headers=getattr(world, who), json=body)
        .status_code for _ in range(4)
    ]
    assert 429 not in statuses[:2] and statuses[2:] == [429, 429]


def test_the_public_certificate_check_is_limited_by_address(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rate_limit.public_limiter, "max_calls", 3)
    statuses = [world.client.get(f"{API}/reports/certificates/{uuid.uuid4()}").status_code for _ in range(5)]
    assert statuses == [404] * 3 + [429] * 2


# --- The address of the visitor --------------------------------------------------


def request_from(address: str, forwarded: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({"type": "http", "client": (address, 1), "headers": headers})


@pytest.mark.parametrize(
    ("proxies", "forwarded", "expected"),
    [
        (0, None, "10.0.0.1"),
        (0, "203.0.113.9", "10.0.0.1"),  # without a proxy this header is only something the visitor wrote
        (1, "203.0.113.9", "203.0.113.9"),
        (1, "1.2.3.4, 203.0.113.9", "203.0.113.9"),  # the visitor invented the first part
        (2, "1.2.3.4, 203.0.113.9, 198.51.100.7", "203.0.113.9"),
        (2, "203.0.113.9", "10.0.0.1"),  # shorter than it can be: do not trust it
    ],
)
def test_the_real_address_behind_a_proxy(
    monkeypatch: pytest.MonkeyPatch, proxies: int, forwarded: str | None, expected: str
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxies", proxies)
    assert client_address(request_from("10.0.0.1", forwarded)) == expected


# --- Headers and other websites --------------------------------------------------


def test_every_answer_has_protective_headers(world: World) -> None:
    answers = [
        world.client.get(f"{API}/health"),
        world.client.get(f"{API}/users/me"),  # 401
        world.client.get(f"{API}/unknown"),  # 404
        world.client.post(f"{API}/auth/login", json={}),  # 422
    ]
    for response in answers:
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"
        assert "default-src 'none'" in response.headers["content-security-policy"]
        assert "strict-transport-security" not in response.headers  # a laptop has no certificate


def test_a_public_server_tells_browsers_to_use_only_https(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "deployment_mode", "hosted")
    header = world.client.get(f"{API}/health").headers["strict-transport-security"]
    assert "max-age=31536000" in header


def test_another_website_gets_no_permission(world: World) -> None:
    """The browser asks first (preflight) and hides every answer without this permission."""
    ask = {"Origin": "https://evil.example", "Access-Control-Request-Method": "GET",
           "Access-Control-Request-Headers": "authorization"}
    assert world.client.options(f"{API}/users/me", headers=ask).status_code == 400
    answer = world.client.get(f"{API}/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in answer.headers
    own = world.client.get(f"{API}/health", headers={"Origin": "http://localhost:3100"})
    assert own.headers["access-control-allow-origin"] == "http://localhost:3100"
    assert "access-control-allow-credentials" not in own.headers  # cookies are never part of a login


def test_the_own_website_may_use_every_method_of_the_api(world: World) -> None:
    """The other tests send no origin, so only a browser would notice a missing method."""
    methods = {method.upper() for path in app.openapi()["paths"].values() for method in path}
    assert "PUT" in methods
    for method in methods:
        ask = {"Origin": "http://localhost:3100", "Access-Control-Request-Method": method,
               "Access-Control-Request-Headers": "authorization,content-type"}
        assert world.client.options(f"{API}/users/me", headers=ask).status_code == 200, method


def test_a_cookie_is_not_a_login(world: World) -> None:
    """A browser sends cookies by itself, also for a forged form on another website. The login is a header."""
    token = world.student["Authorization"].removeprefix("Bearer ")
    cookies = {"Cookie": f"dual-lens-token={token}; Authorization=Bearer {token}"}
    assert error_code(world.client.get(f"{API}/users/me", headers=cookies), 401) == "UNAUTHENTICATED"
    assert error_code(world.client.post(f"{API}/auth/logout", json={}, headers=cookies), 401) == "UNAUTHENTICATED"


def test_a_form_of_another_website_is_not_read_as_json(world: World) -> None:
    """Without this check, a plain HTML form could send JSON without asking the browser for permission."""
    response = world.client.post(f"{API}/auth/login", content='{"email": "a@b.example", "password": "x"}',
                                 headers={"Content-Type": "text/plain"})
    assert response.status_code == 422


def test_an_expired_hosted_token_never_reaches_the_login_service(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.test_sessions import FakeLoginService

    service = FakeLoginService(monkeypatch, "student@test.example", world.user_id(world.student))
    old = service.token(str(uuid.uuid4()), seconds=-5)
    assert world.client.get(f"{API}/users/me", headers=old).status_code == 401
    assert service.calls == 0


def test_invented_tokens_cannot_keep_the_login_service_busy(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_sessions import FakeLoginService

    service = FakeLoginService(monkeypatch, "student@test.example", world.user_id(world.student))
    monkeypatch.setattr(rate_limit.token_limiter, "max_calls", 3)
    known = service.token(str(uuid.uuid4()))
    assert world.client.get(f"{API}/users/me", headers=known).status_code == 200
    service.works = False
    statuses = [
        world.client.get(f"{API}/users/me", headers=service.token(str(uuid.uuid4()))).status_code for _ in range(5)
    ]
    assert statuses == [401, 401, 429, 429, 429]
    assert service.calls == 3
    # A login that was confirmed a moment ago goes on working, also from the same address.
    assert world.client.get(f"{API}/users/me", headers=known).status_code == 200
