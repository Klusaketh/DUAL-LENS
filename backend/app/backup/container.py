"""The backup file: a ZIP file with the tables, the documents and a list with the fingerprint of every part."""

import hashlib
import json
import re
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

FORMAT = 1
MANIFEST = "manifest.json"
CHUNK_BYTES = 1024 * 1024
# Only paths that our own program creates (services/file_storage.py), so a manipulated backup cannot write elsewhere.
DOCUMENT_PATH = re.compile(r"^[0-9a-f-]{36}/[0-9a-f-]{36}/[0-9a-f-]{36}\.[a-z]{3,4}$")
TABLE_NAME = re.compile(r"[a-z][a-z0-9_]{0,62}")


class BackupError(Exception):
    """The text is for the person who runs the command."""


@dataclass
class Manifest:
    made_at: str
    program_version: str
    database: str  # sqlite or postgresql
    schema_version: str
    rows: dict[str, int] = field(default_factory=dict)  # table -> number of rows
    columns: dict[str, list[str]] = field(default_factory=dict)  # only for PostgreSQL
    audit_entries: int = 0
    audit_hash: str | None = None
    documents: dict[str, str] = field(default_factory=dict)  # storage path -> SHA-256 from the database
    missing_documents: list[str] = field(default_factory=list)
    parts: dict[str, str] = field(default_factory=dict)  # name in this file -> SHA-256
    format: int = FORMAT


class Writer:
    """Writes one backup. The manifest comes last, so an unfinished file is noticed."""

    def __init__(self, target: Path, manifest: Manifest):
        self.manifest = manifest
        self._zip = zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, compresslevel=6)

    def add(self, name: str, chunks: Iterable[bytes]) -> None:
        digest = hashlib.sha256()
        with self._zip.open(name, "w", force_zip64=True) as part:
            for chunk in chunks:
                digest.update(chunk)
                part.write(chunk)
        self.manifest.parts[name] = digest.hexdigest()

    def close(self, complete: bool) -> None:
        if complete:
            self._zip.writestr(MANIFEST, json.dumps(asdict(self.manifest), indent=1, sort_keys=True))
        self._zip.close()


class Reader:
    def __init__(self, path: Path):
        try:
            self._zip = zipfile.ZipFile(path)
            data: dict[str, Any] = json.loads(self._zip.read(MANIFEST))
            self.manifest = Manifest(**data)
        except (OSError, zipfile.BadZipFile) as error:
            raise BackupError(f"This is not a backup file, or it is damaged: {path}") from error
        except (KeyError, ValueError, TypeError) as error:
            raise BackupError("The list of contents is missing or damaged. The backup was not finished.") from error
        if self.manifest.format != FORMAT:
            raise BackupError("This backup was made by another version of this tool.")

    def __enter__(self) -> "Reader":
        return self

    def __exit__(self, *_: object) -> None:
        self._zip.close()

    def chunks(self, name: str) -> Iterator[bytes]:
        with self._zip.open(name) as part:
            while chunk := part.read(CHUNK_BYTES):
                yield chunk

    def check_fingerprints(self) -> None:
        """Every part is there, unchanged, and nothing else is there."""
        expected = self.manifest.parts
        if set(self._zip.namelist()) != set(expected) | {MANIFEST}:
            raise BackupError("Parts of the backup are missing, or something was added.")
        for name, fingerprint in expected.items():
            digest = hashlib.sha256()
            try:
                for chunk in self.chunks(name):
                    digest.update(chunk)
            except (zipfile.BadZipFile, OSError, EOFError) as error:
                raise BackupError(f"This part of the backup is damaged: {name}") from error
            if digest.hexdigest() != fingerprint:
                raise BackupError(f"This part of the backup was changed: {name}")
        for path in self.manifest.documents:
            if not DOCUMENT_PATH.match(path):
                raise BackupError("The backup contains a document with an impossible path.")
        for table in (*self.manifest.rows, *self.manifest.columns):
            if not TABLE_NAME.fullmatch(table):  # the names become a part of our own commands for the database
                raise BackupError("The backup contains a table with an impossible name.")
