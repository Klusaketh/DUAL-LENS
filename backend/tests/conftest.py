"""Shared test setup.

Every test gets its own empty database and upload folder: a SQLite file by default, or
a fresh PostgreSQL database when TEST_DATABASE_URL is set (see tests/postgres.py).
AI_MODE is always "mock" and the keys are fake, so no test can ever call a paid API,
whatever is in backend/.env.
"""

import os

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
    SCORE_THRESHOLD="5",
)

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database.session import configure_database, create_tables  # noqa: E402
from app.security.rate_limit import evaluation_limiter, login_limiter  # noqa: E402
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
        with admin.connect() as connection:
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{postgres.TEMPLATE}"')
        admin.dispose()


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
    login_limiter.reset()
    evaluation_limiter.reset()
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
