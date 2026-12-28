"""Private local or hosted file storage.

The folder is never served by the web server. Files leave it only through the download
endpoint, after a permission check.
"""

import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import get_settings
from app.utils.errors import ServiceUnavailableError
from app.utils.hashing import sha256_bytes

logger = logging.getLogger(__name__)
TIMEOUT_SECONDS = 30


def build_path(hackathon_id: uuid.UUID, submission_id: uuid.UUID, file_id: uuid.UUID, extension: str) -> str:
    """Only generated IDs are used, so a user can never influence the path."""
    return f"{hackathon_id}/{submission_id}/{file_id}.{extension}"


def hosted() -> bool:
    return get_settings().storage_mode == "supabase"


def local_path(storage_path: str) -> Path:
    return get_settings().upload_dir / storage_path


@contextmanager
def _storage_errors() -> Iterator[None]:
    """A full disk or a storage service that does not answer becomes a clear message."""
    import httpx

    try:
        yield
    except (OSError, httpx.HTTPError) as error:
        logger.error("The file storage failed: %s", type(error).__name__)  # the message can contain the address
        raise ServiceUnavailableError("The file storage is not available. Please try again in a few minutes.") from error


def save(storage_path: str, content: bytes) -> None:
    """Afterwards the complete file is there, or an error was raised and nothing is there."""
    with _storage_errors():
        if hosted():
            _request("POST", storage_path, content)
            return
        target = local_path(storage_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        unfinished = target.with_suffix(".part")
        try:
            unfinished.write_bytes(content)
            unfinished.replace(target)
        finally:
            unfinished.unlink(missing_ok=True)


def delete(storage_path: str) -> None:
    """A file that is already gone counts as deleted, so a clean-up that stopped halfway can run again."""
    with _storage_errors():
        if hosted():
            _request("DELETE", storage_path, missing_ok=True)
        else:
            local_path(storage_path).unlink(missing_ok=True)


def read(storage_path: str, sha256: str) -> bytes:
    """The document exactly as it was uploaded. A changed or missing document is never handed out."""
    with _storage_errors():
        content = _request("GET", storage_path) if hosted() else local_path(storage_path).read_bytes()
    if sha256_bytes(content) != sha256:
        logger.error("A stored document does not match its fingerprint: %s", storage_path)
        raise ServiceUnavailableError("The stored document is damaged. Please tell the organizer.")
    return content


def _request(method: str, path: str, content: bytes | None = None, missing_ok: bool = False) -> bytes:
    import httpx

    settings = get_settings()
    root = settings.supabase_url.rstrip("/")
    key = settings.supabase_service_key.get_secret_value()
    if not root.startswith("https://") or not key or settings.auth_mode != "supabase":
        raise RuntimeError("Private storage requires hosted authentication and storage credentials.")
    headers = {"apikey": key, "Content-Type": "application/octet-stream"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    response = httpx.request(method, root + "/storage/v1/object/submissions/" + path,
                             content=content, headers=headers, follow_redirects=False, timeout=TIMEOUT_SECONDS)
    # Supabase answers 400 and puts the real code 404 into the body.
    missing = response.status_code == 404 or (response.status_code == 400 and '"404"' in response.text)
    if not (missing and missing_ok):
        response.raise_for_status()
    return response.content
