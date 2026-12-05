"""Private local file storage. Supabase Storage replaces this file later.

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
    target = get_settings().upload_dir / storage_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def delete(storage_path: str) -> None:
    (get_settings().upload_dir / storage_path).unlink(missing_ok=True)


def local_path(storage_path: str) -> Path:
    return get_settings().upload_dir / storage_path
