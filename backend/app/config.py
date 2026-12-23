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
    storage_mode: Literal["local", "supabase"] = "local"
    supabase_service_key: SecretStr = SecretStr("")
    real_job_limit: int | None = None
    model_prices_usd: dict[str, tuple[Decimal, Decimal]] = {}
    deployment_mode: Literal["local", "hosted"] = "local"

    def check_deployment(self) -> None:
        if self.deployment_mode == "local":
            return
        ready = (
            self.auth_mode == "supabase" and self.storage_mode == "supabase"
            and self.database_url.startswith("postgresql+psycopg://")
            and self.supabase_url.startswith("https://") and self.supabase_publishable_key
            and self.supabase_service_key.get_secret_value()
            and self.job_mode == "worker"
            and all(origin.strip().startswith("https://") for origin in self.cors_origins.split(","))
            and (self.ai_mode == "mock" or (self.real_job_limit is not None and self.real_job_limit > 0
                 and self.provider_is_configured("openai") and self.provider_is_configured("anthropic")))
        )
        if not ready:
            raise RuntimeError("Hosted deployment settings incomplete. See docs/PRODUCT_PREVIEW.md.")
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'dual_lens.db').as_posix()}"
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"

    # Login
    auth_mode: Literal['demo', 'supabase'] = 'demo'
    supabase_url: str = ''
    supabase_publishable_key: str = ''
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
    ai_timeout_seconds: float = 180
    ai_max_retries: int = 2
    ai_retry_base_seconds: float = 2
    ai_max_output_tokens: int = 16000
    job_mode: Literal["inline", "worker"] = "inline"
    evaluation_concurrency: int = 3
    max_input_characters: int = 200_000

    # Verification rule: abs(A - B) <= 5 (inclusive)
    score_threshold: Decimal = Decimal("5")

    # Uploads (OD-18)
    max_file_bytes: int = 15 * 1024 * 1024
    max_files_per_submission: int = 5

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
