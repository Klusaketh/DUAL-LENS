"""The isolated staging service must stay closed until configured."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from staging import MODES, runtime_environment, waiting


def settings() -> dict[str, str]:
    return {
        **MODES,
        "INSTITUTION_NAME": "Example",
        "SUPABASE_URL": "https://abcdefghijklmnopqrst.supabase.co",
        "SUPABASE_POOLER_HOST": "aws-0-ap-southeast-1.pooler.supabase.com",
        "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_" + "fixture",
        "SUPABASE_SERVICE_KEY": "sb_secret_" + "fixture",
        "CORS_ORIGINS": "https://example.vercel.app",
        "PRIVACY_CONTACT": "organizer@example.invalid",
        "STAGING_API_PASSWORD": "api/fixture",
        "STAGING_WORKER_PASSWORD": "worker@fixture",
    }


def test_each_required_setting_blocks_activation_when_absent() -> None:
    for key in settings():
        env = settings()
        del env[key]
        assert runtime_environment(env) is None, key


@pytest.mark.parametrize(("key", "value"), [
    ("SUPABASE_POOLER_HOST", "aws-0-ap-southeast-1.pooler.supabase.com.invalid"),
    ("SUPABASE_URL", "https://abcdefghijklmnopqrst.supabase.co.invalid"),
    ("STAGING_WORKER_PASSWORD", "api/fixture"), ("SUPABASE_SERVICE_KEY", "sb_publishable_fixture"),
    ("CORS_ORIGINS", "*"), ("PRIVACY_CONTACT", "pending"),
    ("AI_MODE", "real"), ("AUTH_MODE", "demo"), ("DEPLOYMENT_MODE", "local"),
])
def test_unsafe_settings_keep_the_service_closed(key: str, value: str) -> None:
    assert runtime_environment({**settings(), key: value}) is None


def test_health_does_not_advertise_readiness() -> None:
    with TestClient(waiting) as client:
        assert client.get("/api/v1/health").status_code == 200
        for path in ["/api/v1/ready", "/api/v1/users/me", "/docs", "/openapi.json"]:
            assert client.get(path).status_code == 503
        reply = client.post("/api/v1/submissions", content=b"ignored")
        assert reply.status_code == 503
        assert reply.json() == {"status": "waiting_for_configuration"}


def test_database_roles_are_separate_and_restricted() -> None:
    env = runtime_environment({**settings(), "MIGRATION_DATABASE_URL": "owner"})
    assert env is not None
    assert "MIGRATION_DATABASE_URL" not in env
    assert "STAGING_API_PASSWORD" not in env and "STAGING_WORKER_PASSWORD" not in env
    for key, role, password in [("DATABASE_URL", "dual_lens_app", "api/fixture"),
                                ("WORKER_DATABASE_URL", "dual_lens_worker", "worker@fixture")]:
        address = make_url(env[key])
        assert address.username == role + ".abcdefghijklmnopqrst"
        assert address.host == settings()["SUPABASE_POOLER_HOST"]
        assert address.password == password
        assert address.port == 5432
        assert address.query["sslmode"] == "require"
