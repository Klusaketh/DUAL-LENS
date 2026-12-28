"""Is everything there that the server needs? For the readiness address and for the security page of the admins."""

import logging
import shutil
import threading
import time
from typing import Literal

import httpx
from sqlalchemy import text

from app.config import get_settings
from app.database.session import SCHEMA_VERSION, get_database, read_session
from app.services import file_storage

logger = logging.getLogger(__name__)

CACHE_SECONDS = 15  # so that nobody can keep the storage service busy by asking all the time
MIN_FREE_BYTES = 500 * 1024 * 1024
Database = Literal["ok", "unreachable", "outdated"]
Storage = Literal["ok", "unreachable", "public", "almost_full"]

_lock = threading.Lock()
_last: tuple[float, dict[str, str]] | None = None


def database_state() -> Database:
    try:
        with read_session() as db:
            if get_database().is_sqlite:
                db.execute(text("SELECT 1"))
                return "ok"
            applied = db.scalar(text("SELECT max(version) FROM schema_migrations"))
    except Exception as error:
        logger.error("System check: the database does not answer: %s", type(error).__name__)
        return "unreachable"
    return "ok" if applied and applied >= SCHEMA_VERSION else "outdated"


def storage_state() -> Storage:
    try:
        return _hosted_storage() if file_storage.hosted() else _local_storage()
    except (OSError, httpx.HTTPError, ValueError) as error:
        logger.error("System check: the file storage does not answer: %s", type(error).__name__)
        return "unreachable"


def _local_storage() -> Storage:
    folder = get_settings().upload_dir
    folder.mkdir(parents=True, exist_ok=True)
    trial = folder / ".check"
    trial.write_bytes(b"")
    trial.unlink()
    return "almost_full" if shutil.disk_usage(folder).free < MIN_FREE_BYTES else "ok"


def _hosted_storage() -> Storage:
    """Also finds a bucket that somebody made public by mistake: then every document would be open to everybody."""
    settings = get_settings()
    key = settings.supabase_service_key.get_secret_value()
    headers = {"apikey": key} | ({} if key.startswith("sb_secret_") else {"Authorization": "Bearer " + key})
    response = httpx.get(f"{settings.supabase_url.rstrip('/')}/storage/v1/bucket/submissions", headers=headers, timeout=6)
    response.raise_for_status()
    return "public" if response.json().get("public") is not False else "ok"


def run() -> dict[str, str]:
    """Both states, at most `CACHE_SECONDS` old."""
    global _last
    with _lock:
        if _last is None or time.monotonic() - _last[0] > CACHE_SECONDS:
            _last = (time.monotonic(), {"database": database_state(), "storage": storage_state()})
        return dict(_last[1])


def forget() -> None:
    global _last
    with _lock:
        _last = None
