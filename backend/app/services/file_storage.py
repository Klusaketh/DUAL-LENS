"""Private local or hosted file storage.

The folder is never served by the web server. Files leave it only through the download
endpoint, after a permission check.
"""

import uuid
from pathlib import Path

from app.config import get_settings


def build_path(hackathon_id: uuid.UUID, submission_id: uuid.UUID, file_id: uuid.UUID, extension: str) -> str:
    """Only generated IDs are used, so a user can never influence the path."""
    return f"{hackathon_id}/{submission_id}/{file_id}.{extension}"


def save(storage_path: str, content: bytes) -> None:
    if hosted():
        _request("POST", storage_path, content)
        return
    target = get_settings().upload_dir / storage_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def delete(storage_path: str) -> None:
    if hosted():
        _request("DELETE", storage_path)
        return
    (get_settings().upload_dir / storage_path).unlink(missing_ok=True)


def local_path(storage_path: str) -> Path:
    return get_settings().upload_dir / storage_path


def hosted() -> bool:
    return get_settings().storage_mode == "supabase"


def _request(method: str, path: str, content: bytes | None = None) -> bytes:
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
                             content=content, headers=headers, follow_redirects=False, timeout=30)
    response.raise_for_status()
    return response.content


def download(path: str) -> bytes:
    return _request("GET", path)
