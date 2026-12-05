"""Shared test setup.

Every test gets its own empty SQLite file and upload folder. AI_MODE is always "mock" and
the keys are fake, so no test can ever call a paid API, whatever is in backend/.env.
"""

import os

os.environ.update(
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

from app.config import get_settings  # noqa: E402
from app.database.session import configure_database, create_tables  # noqa: E402
from app.main import app  # noqa: E402
from app.security.rate_limit import evaluation_limiter, login_limiter  # noqa: E402
from tests.helpers import World  # noqa: E402


@pytest.fixture(autouse=True)
def empty_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    get_settings.cache_clear()
    database = configure_database(url)
    create_tables()
    login_limiter.reset()
    evaluation_limiter.reset()
    yield
    database.engine.dispose()
    get_settings.cache_clear()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def world(client: TestClient) -> World:
    return World(client)
