"""Application settings, read from environment variables or backend/.env."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PLACEHOLDER_PREFIX = "your-"  # placeholders in .env.example start with this


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    # Storage
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'dual_lens.db').as_posix()}"
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"

    # Login
    jwt_secret: SecretStr = SecretStr("")
    access_token_minutes: int = 480

    # Web. Several origins can be separated with commas.
    cors_origins: str = "http://localhost:3100"

    # AI providers
    ai_mode: Literal["mock", "real"] = "mock"
    mock_delay_seconds: float = 1.5
    openai_api_key: SecretStr = SecretStr("")
    openai_model_id: str = ""
    openai_temperature: float | None = None
    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_model_id: str = ""
    # Evaluator C, advisory third opinion (OD-34). Any OpenAI-compatible endpoint of a third
    # company. In real mode it runs only when all three values are set.
    advisory_enabled: bool = True
    advisory_provider_name: str = ""  # shown to judges, e.g. "Google Gemini"
    advisory_base_url: str = ""
    advisory_api_key: SecretStr = SecretStr("")
    advisory_model_id: str = ""
    ai_timeout_seconds: float = 180
    ai_max_retries: int = 2
    ai_retry_base_seconds: float = 2
    ai_max_output_tokens: int = 16000
    evaluation_concurrency: int = 3
    max_input_characters: int = 200_000

    # Public GitHub repositories (OD-28). mock: only the built-in demo repositories.
    repository_mode: Literal["off", "mock", "real"] = "mock"
    github_token: SecretStr = SecretStr("")  # optional, raises GitHub's rate limit from 60 to 5000 per hour
    repository_max_characters: int = 60_000  # repository text in the AI package

    # Verification rule: abs(A - B) <= 5 (inclusive)
    score_threshold: Decimal = Decimal("5")

    # Uploads (OD-18)
    max_file_bytes: int = 15 * 1024 * 1024
    max_files_per_submission: int = 5

    @property
    def advisory_is_configured(self) -> bool:
        if not self.advisory_enabled:
            return False
        if self.ai_mode == "mock":
            return True
        values = [self.advisory_base_url, self.advisory_api_key.get_secret_value(), self.advisory_model_id]
        return all(value and not value.startswith(PLACEHOLDER_PREFIX) for value in values)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def provider_is_configured(self, provider: str) -> bool:
        """True when both the key and the model ID are real values, not placeholders."""
        if self.ai_mode == "mock":
            return True
        if provider == "openai":
            values = [self.openai_api_key.get_secret_value(), self.openai_model_id]
        else:
            values = [self.anthropic_api_key.get_secret_value(), self.anthropic_model_id]
        return all(value and not value.startswith(PLACEHOLDER_PREFIX) for value in values)


@lru_cache
def get_settings() -> Settings:
    return Settings()
