"""Shared test setup.

Every test gets its own empty database and upload folder: a SQLite file by default, or
a fresh PostgreSQL database when TEST_DATABASE_URL is set (see tests/postgres.py).
AI_MODE is always "mock" and the keys are fake, so no test can ever call a paid API,
whatever is in backend/.env. No test can reach another computer (`no_other_computer`).
"""

import os
import socket

os.environ.update(
    DEPLOYMENT_MODE="local",
    STORAGE_MODE="local",
    AUTH_MODE="demo",
    JOB_MODE="inline",
    AI_MODE="mock",
    MOCK_DELAY_SECONDS="0",
    AI_RETRY_BASE_SECONDS="0",
    AI_TIMEOUT_SECONDS="5",
    OPENAI_API_KEY="test-openai-key",
    OPENAI_MODEL_ID="test-openai-model",
    ANTHROPIC_API_KEY="test-anthropic-key",
    ANTHROPIC_MODEL_ID="test-claude-model",
    JWT_SECRET="only-for-automated-tests-0123456789-abcdef",
)

from collections.abc import Iterator  # noqa: E402
from ipaddress import ip_address  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database.session import configure_database, create_tables  # noqa: E402
from app.security.rate_limit import ALL_LIMITERS  # noqa: E402
from app.services import system_checks  # noqa: E402
from app.utils import request_log  # noqa: E402
from tests import postgres  # noqa: E402
from tests.helpers import World  # noqa: E402


@pytest.fixture(scope="session")
def postgres_admin() -> Iterator[Engine | None]:
    """The PostgreSQL server for this test run, or None for SQLite."""
    url = postgres.admin_url()
    if url is None:
        yield None
        return
    admin = postgres.prepare(url)
    try:
        yield admin
    finally:
        postgres.finish(admin)


@pytest.fixture(autouse=True)
def no_other_computer(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Every test fails that tries to reach another computer, also when the program catches the error.

    Fake services never get this far. The test database is on this computer (tests/postgres.py).
    """
    tried: list[str] = []
    connect, look_up = socket.socket.connect, socket.getaddrinfo

    def refuse(host: Any) -> None:
        name = host.decode() if isinstance(host, bytes) else str(host or "localhost")
        if name not in ("localhost", "::1", "testserver") and not name.startswith("127."):
            tried.append(name)
            raise ConnectionRefusedError(f"A test tried to reach {name}")

    def connect_here(self: socket.socket, address: Any) -> None:
        if self.family in (socket.AF_INET, socket.AF_INET6):
            refuse(address[0])
        connect(self, address)

    def look_up_here(host: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            ip_address(str(host))  # already an address: nobody is asked for it
        except ValueError:
            refuse(host)
        return look_up(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect_here)
    monkeypatch.setattr(socket, "getaddrinfo", look_up_here)
    yield tried
    assert tried == []


@pytest.fixture(autouse=True)
def empty_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, postgres_admin: Engine | None
) -> Iterator[None]:
    if postgres_admin is None:
        url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    else:
        url = postgres.create_test_database(postgres_admin)  # already migrated
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    database = configure_database(url)
    if database.is_sqlite:
        create_tables()
    for limiter in ALL_LIMITERS:
        limiter.reset()
    system_checks.forget()
    request_log.reset()
    yield
    database.engine.dispose()
    if postgres_admin is not None:
        postgres.drop_test_database(postgres_admin, url)
    get_settings.cache_clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    # Imported here, so tests that do not need the web app do not load the AI SDKs.
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def world(client: TestClient) -> World:
    return World(client)
