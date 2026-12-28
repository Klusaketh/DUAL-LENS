"""Render entry point for the isolated Singapore staging service.

Until the operator supplies the hosting settings, there is no application, worker,
login or upload handler. A process health check can still report the waiting state.
"""
import os
import re

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.engine import URL

HOST = re.compile(r"aws-[0-9]+-ap-southeast-1\.pooler\.supabase\.com")
PROJECT = re.compile(r"https://([a-z0-9]{20})\.supabase\.co/?")
ROLES = (
    ("STAGING_API_PASSWORD", "DATABASE_URL", "dual_lens_app"),
    ("STAGING_WORKER_PASSWORD", "WORKER_DATABASE_URL", "dual_lens_worker"),
)
MODES = {"DEPLOYMENT_MODE": "hosted", "AI_MODE": "mock", "AUTH_MODE": "supabase",
         "STORAGE_MODE": "supabase", "JOB_MODE": "worker"}


def runtime_environment(settings: dict[str, str]) -> dict[str, str] | None:
    """Build the two restricted session URLs only after configuration is complete."""
    if any(settings.get(key) != value for key, value in MODES.items()):
        return None
    project = PROJECT.fullmatch(settings.get("SUPABASE_URL", ""))
    host = settings.get("SUPABASE_POOLER_HOST", "")
    if not project or not HOST.fullmatch(host):
        return None
    if not settings.get("SUPABASE_SERVICE_KEY", "").startswith("sb_secret_"):
        return None
    if not settings.get("SUPABASE_PUBLISHABLE_KEY", "").startswith("sb_publishable_"):
        return None
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", settings.get("PRIVACY_CONTACT", "")):
        return None
    if not re.fullmatch(r"https://[a-z0-9-]+\.vercel\.app", settings.get("CORS_ORIGINS", "")):
        return None
    if not settings.get("INSTITUTION_NAME", "").strip():
        return None
    env = settings.copy()
    env.pop("MIGRATION_DATABASE_URL", None)
    passwords = [env.get(key, "") for key, _, _ in ROLES]
    if len(set(passwords)) != 2 or not all(passwords):
        return None
    for key, target, role in ROLES:
        address = URL.create("postgresql+psycopg", username=f"{role}.{project[1]}",
                             password=env.pop(key), host=host, port=5432, database="postgres",
                             query={"sslmode": "require"})
        env[target] = address.render_as_string(hide_password=False)
    return env


waiting = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)


@waiting.middleware("http")
async def unavailable(request: Request, call_next) -> JSONResponse:
    """Only a GET on the process health path returns 200. Readiness stays 503."""
    health = request.method == "GET" and request.url.path == "/api/v1/health"
    return JSONResponse({"status": "waiting_for_configuration"}, status_code=200 if health else 503,
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


if __name__ == "__main__":
    runtime = runtime_environment(dict(os.environ))
    if runtime is not None:
        os.execvpe("bash", ["bash", "start.sh"], runtime)
    print("Staging is waiting for configuration. Application and worker are offline.", flush=True)
    uvicorn.run(waiting, host="0.0.0.0", port=int(os.getenv("PORT", "8000")), access_log=False)
