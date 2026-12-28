"""Application settings, read from environment variables or backend/.env."""

import os
from decimal import Decimal
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PLACEHOLDER_PREFIX = "your-"  # placeholders in .env.example start with this
MARKS_LIMIT = Decimal("5")  # approved rule, see services/verification_engine.py

# Variables that hosting services set. The computers of the team have none of them.
HOSTING_MARKS = ("RENDER", "VERCEL", "DYNO", "RAILWAY_ENVIRONMENT", "FLY_APP_NAME", "K_SERVICE", "KOYEB_APP_NAME",
                 "WEBSITE_SITE_NAME", "AWS_EXECUTION_ENV", "GAE_ENV")
UNENCRYPTED = ("disable", "allow", "prefer")  # with "prefer" the driver may silently go on without encryption


def is_local_address(url: str) -> bool:
    """This computer or the private network at home or on the campus."""
    host = urlsplit(url).hostname or ""
    if host == "localhost" or host.endswith((".localhost", ".local")):
        return True
    try:
        address = ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    # Read-only GitHub token. Optional: without it GitHub allows 60 requests per hour.
    github_token: SecretStr = SecretStr("")

    # Privacy (docs/PRIVACY.md). An empty retention time keeps documents forever.
    institution_name: str = ""
    privacy_contact: str = ""
    retention_days: int | None = None

    # Virus check of uploads with a ClamAV server
    malware_scan: Literal["off", "clamav"] = "off"
    clamav_host: str = "127.0.0.1"
    clamav_port: int = 3310

    # Storage
    storage_mode: Literal["local", "supabase"] = "local"
    supabase_service_key: SecretStr = SecretStr("")
    real_job_limit: int | None = None
    model_prices_usd: dict[str, tuple[Decimal, Decimal]] = {}
    deployment_mode: Literal["local", "hosted"] = "local"

    def check_deployment(self) -> None:
        """A public server must not start with demo settings. The error names what is missing."""
        origins = [origin.strip() for origin in self.cors_origins.split(",")]
        if self.deployment_mode == "local":
            # Demo accounts have simple logins and no confirmed e-mail address.
            public = [name for name in HOSTING_MARKS if os.environ.get(name)]
            public += [origin for origin in origins if not is_local_address(origin)]
            if public:
                raise RuntimeError(f"This looks like a public server ({', '.join(public)}). The demo login is only for "
                                   "your own computer. Set DEPLOYMENT_MODE=hosted, see docs/DEPLOYMENT.md.")
            return
        ssl_mode = parse_qs(urlsplit(self.database_url).query).get("sslmode", ["require"])[0]
        required = {
            "AUTH_MODE=supabase": self.auth_mode == "supabase",
            "STORAGE_MODE=supabase": self.storage_mode == "supabase",
            "JOB_MODE=worker": self.job_mode == "worker",
            "DATABASE_URL (postgresql+psycopg://...)": self.database_url.startswith("postgresql+psycopg://"),
            "DATABASE_URL (encrypted, without a weaker sslmode)": ssl_mode not in UNENCRYPTED,
            "SUPABASE_URL (https)": self.supabase_url.startswith("https://"),
            "SUPABASE_PUBLISHABLE_KEY": bool(self.supabase_publishable_key),
            "SUPABASE_SERVICE_KEY": bool(self.supabase_service_key.get_secret_value()),
            "CORS_ORIGINS (only https)": all(origin.startswith("https://") for origin in origins),
            "INSTITUTION_NAME": bool(self.institution_name),
            "PRIVACY_CONTACT": bool(self.privacy_contact),
        }
        if self.ai_mode == "real":
            required |= {
                "REAL_JOB_LIMIT": self.real_job_limit is not None and self.real_job_limit > 0,
                "OPENAI_API_KEY and OPENAI_MODEL_ID": self.provider_is_configured("openai"),
                "ANTHROPIC_API_KEY and ANTHROPIC_MODEL_ID": self.provider_is_configured("anthropic"),
            }
        missing = [name for name, present in required.items() if not present]
        if missing:
            raise RuntimeError(f"Hosted deployment settings incomplete: {', '.join(missing)}. See docs/DEPLOYMENT.md.")

    # Only for "python -m app.database.migrate" and "python -m app.database.roles": the owner of the database.
    # The running programs never need it.
    migration_database_url: str = ""
    # Certificate of the database service (docs/DEPLOYMENT.md, step 2.6). With it, the server also checks that it really
    # talks to this database. Without it, the connection is only encrypted.
    database_ca_file: Path | None = None
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'dual_lens.db').as_posix()}"
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"

    # Login
    auth_mode: Literal['demo', 'supabase'] = 'demo'
    supabase_url: str = ''
    supabase_publishable_key: str = ''
    jwt_secret: SecretStr = SecretStr("")
    access_token_minutes: int = Field(default=480, ge=5, le=480)  # at most one working day
    # Roles that need a second login step, for example "admin,organizer". Empty: switched off for everybody.
    # Only with AUTH_MODE=supabase. The team decides about this rule, see docs/DEPLOYMENT.md, step 2.5.
    second_factor_roles: str = ""

    # Web. Several origins can be separated with commas.
    cors_origins: str = "http://localhost:3100"
    log_format: Literal["text", "json"] = "text"
    # How many proxies of the hosting service add an address to X-Forwarded-For (docs/DEPLOYMENT.md, step 2.4).
    trusted_proxies: int = Field(default=0, ge=0, le=5)

    # AI providers
    ai_mode: Literal["mock", "real"] = "mock"
    mock_delay_seconds: float = 1.5
    openai_api_key: SecretStr = SecretStr("")
    openai_model_id: str = ""
    allowed_models_a: list[str] = []
    allowed_models_b: list[str] = []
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

    # Not a setting. It is read only to refuse a server that tries to change the approved rule.
    score_threshold: Decimal = MARKS_LIMIT

    @field_validator("score_threshold")
    @classmethod
    def _limit_is_fixed(cls, value: Decimal) -> Decimal:
        if value != MARKS_LIMIT:
            raise ValueError("The limit of 5 marks is an approved rule and cannot be configured. Remove SCORE_THRESHOLD.")
        return value

    @field_validator("second_factor_roles")
    @classmethod
    def _known_roles(cls, value: str) -> str:
        names = {name.strip().lower() for name in value.split(",") if name.strip()}
        if unknown := names - {"admin", "organizer", "evaluator", "student"}:
            raise ValueError(f"SECOND_FACTOR_ROLES has unknown roles: {', '.join(sorted(unknown))}")
        return ",".join(sorted(names))

    @property
    def second_factor_offered(self) -> bool:
        return self.auth_mode == "supabase" and bool(self.second_factor_roles)

    # Uploads (OD-18)
    max_file_bytes: int = 15 * 1024 * 1024
    max_files_per_submission: int = 5
    # Project archives (ZIP). Built and tested, but the team must approve the file policy first
    # (docs/FILE_PROCESSING_SECURITY.md).
    zip_uploads_enabled: bool = False
    # Limits of the separate process that reads one document (app/files/isolation.py)
    reader_seconds: int = Field(default=30, ge=5, le=120)
    reader_memory_mb: int = Field(default=512, ge=256, le=2048)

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
