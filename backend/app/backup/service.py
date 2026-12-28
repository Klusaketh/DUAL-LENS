"""Make, test and restore a backup."""

import hashlib
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from sqlalchemy import Engine, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app import __version__
from app.backup import tables
from app.backup.container import BackupError, Manifest, Reader, Writer
from app.config import get_settings
from app.database.session import create_tables
from app.models import UserSession
from app.services import audit_service, file_storage
from app.utils.errors import ServiceUnavailableError
from app.utils.time import utc_now

KEEP = timedelta(days=30)
Say = Callable[[str], None]


def source_url() -> str:
    """The owner, because the limited roles of a server cannot read every table."""
    settings = get_settings()
    return settings.migration_database_url or settings.database_url


# --- Make a copy -------------------------------------------------------------------------


def create(folder: Path, say: Say = print) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    now = utc_now()
    target = folder / f"dual-lens-backup-{now:%Y%m%d-%H%M%S}.zip"
    unfinished = target.with_suffix(".unfinished")
    url = source_url()
    manifest = Manifest(made_at=now.isoformat(), program_version=__version__,
                        database=make_url(url).get_backend_name(), schema_version="")
    writer = Writer(unfinished, manifest)
    complete = False
    try:
        if manifest.database == "sqlite":
            _write_sqlite(url, writer)
        else:
            _write_postgres(url, writer)
        _write_documents(writer, say)
        complete = True
    finally:
        writer.close(complete)
        if not complete:
            unfinished.unlink(missing_ok=True)
    unfinished.chmod(0o600)  # only the person who made it. Windows ignores this
    unfinished.replace(target)
    say(f"Saved: {target} ({sum(manifest.rows.values())} rows, {len(manifest.documents)} documents)")
    return target


def _write_sqlite(url: str, writer: Writer) -> None:
    with tables.sqlite_snapshot(url) as copy:
        engine = tables.connect(f"sqlite:///{copy.as_posix()}")
        try:
            with engine.connect() as connection:
                names = connection.scalars(text("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")).all()
                writer.manifest.rows = {
                    name: connection.scalar(text(f'SELECT count(*) FROM "{name}"')) or 0 for name in names}
                tables.describe(connection, writer.manifest)
        finally:
            engine.dispose()
        writer.add(tables.SQLITE_PART, tables.file_chunks(copy))


def _write_postgres(url: str, writer: Writer) -> None:
    engine = tables.connect(url)
    try:
        with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
            tables.dump_postgres(connection, writer)
            tables.describe(connection, writer.manifest)
    finally:
        engine.dispose()


def _write_documents(writer: Writer, say: Say) -> None:
    for path, fingerprint in writer.manifest.documents.items():
        try:
            writer.add(f"files/{path}", [file_storage.read(path, fingerprint)])
        except ServiceUnavailableError:  # removed a moment ago, or damaged: everything else is still worth saving
            writer.manifest.missing_documents.append(path)
            say(f"This document could not be read and is not in the backup: {path}")


def old_copies(folder: Path) -> list[Path]:
    """Personal data must not stay forever, also not in old backups."""
    limit = (utc_now() - KEEP).timestamp()
    return sorted(path for path in folder.glob("dual-lens-backup-*.zip") if path.stat().st_mtime < limit)


# --- Test a copy -------------------------------------------------------------------------


def verify(path: Path, test_url: str = "", say: Say = print) -> bool:
    """True when the backup was restored into a temporary place and everything fits. The copy is deleted afterwards."""
    with Reader(path) as reader:
        reader.check_fingerprints()
        say(f"All {len(reader.manifest.parts)} parts are unchanged.")
        if reader.manifest.database == "sqlite":
            with tempfile.TemporaryDirectory() as folder:
                copy = Path(folder) / "restored.db"
                tables.write_sqlite_file(reader, copy)
                engine = tables.connect(f"sqlite:///{copy.as_posix()}")
                create_tables(engine)
                _check(engine, reader, say)
            return True
        if not test_url:
            say("The restore was not tested. Set BACKUP_TEST_DATABASE_URL to an EMPTY database and run this again.")
            return False
        engine = tables.connect(test_url)
        with engine.connect() as connection:
            if not tables.is_completely_empty(connection):
                raise BackupError("BACKUP_TEST_DATABASE_URL is not empty. The test needs a completely empty database.")
        try:
            tables.load_postgres(engine, reader)
            _check(engine, reader, say)
        finally:
            tables.remove_test_copy(engine)
            engine.dispose()
        return True


def _check(engine: Engine, reader: Reader, say: Say) -> None:
    """Rows, audit chain and documents of a restored database."""
    manifest = reader.manifest
    try:
        with engine.connect() as connection:
            if tables.count_rows(connection, manifest) != manifest.rows:
                raise BackupError("The restored tables have a different number of rows.")
            db = Session(bind=connection)
            chain = audit_service.verify_chain(db)
            if not chain.ok or (chain.records_checked, chain.last_hash) != (manifest.audit_entries, manifest.audit_hash):
                raise BackupError("The audit log in the backup is not intact.")
    finally:
        engine.dispose()
    for path, fingerprint in manifest.documents.items():
        if path not in manifest.missing_documents and manifest.parts.get(f"files/{path}") != fingerprint:
            raise BackupError("A document in the backup does not fit its entry in the database.")
    say(f"Restored and checked: {sum(manifest.rows.values())} rows, {manifest.audit_entries} audit entries, "
        f"{len(manifest.documents) - len(manifest.missing_documents)} documents.")


def record_success(path: Path, say: Say = print, seconds: float | None = None) -> None:
    """The security page shows the last tested backup. `seconds`: how long the test with the restore took."""
    with Reader(path) as reader:
        manifest = reader.manifest
    fingerprint = hashlib.sha256()
    for chunk in tables.file_chunks(path):
        fingerprint.update(chunk)
    with _owner_session() as db:
        if not tables.has_column(db.connection(), "audit_logs", "outcome"):
            say("The database is older than this program, so the security page does not show this copy.")
            return
        audit_service.record(db, "BACKUP_VERIFIED", "system", audit_service.NOBODY, details={
            "made_at": manifest.made_at, "audit_entries": manifest.audit_entries, "documents": len(manifest.documents),
            "missing_documents": len(manifest.missing_documents), "backup_sha256": fingerprint.hexdigest(),
            "test_seconds": None if seconds is None else round(seconds, 1),
        })
        db.commit()


@contextmanager
def _owner_session() -> Iterator[Session]:
    """The database that was saved or restored, also when this computer uses another one for its own demo."""
    engine = tables.connect(source_url())
    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


# --- Put it back -------------------------------------------------------------------------


def restore(path: Path, say: Say = print, upgrade: bool = True) -> None:
    """Only into an empty database and an empty storage. Nothing is ever overwritten.

    `upgrade=False` gives exactly the state of the copy, for going back to an older program.
    """
    url = source_url()
    with Reader(path) as reader:
        manifest = reader.manifest
        reader.check_fingerprints()
        if make_url(url).get_backend_name() != manifest.database:
            raise BackupError(f"This is a backup of {manifest.database}, but the settings point to another kind of database.")
        _ensure_empty_database(url)
        _restore_documents(reader)  # first: when this fails, the same command can simply run again
        if manifest.database == "sqlite":
            tables.write_sqlite_file(reader, Path(make_url(url).database or ""))
            engine = tables.connect(url)
            if upgrade:
                create_tables(engine)  # what has been added since the backup
        else:
            engine = tables.connect(url)
            tables.load_postgres(engine, reader, upgrade)
        if not upgrade:
            engine.dispose()
            say("Restored exactly as in the copy. Now start the older program.")
            return
        _check(engine, reader, say)
    _close_old_logins(manifest)
    say("Restored. All logins from before the backup have ended, so everybody logs in again.")


def _ensure_empty_database(url: str) -> None:
    if make_url(url).get_backend_name() == "sqlite":
        target = Path(make_url(url).database or "")
        if target.exists():
            raise BackupError(f"There is already a database at {target}. Move it away first, never delete it.")
        return
    engine = tables.connect(url)
    try:
        with engine.connect() as connection:
            if tables.has_tables(connection):
                raise BackupError("The target database is not empty. A restore never overwrites existing data.")
    finally:
        engine.dispose()


def _restore_documents(reader: Reader) -> None:
    manifest = reader.manifest
    folder = get_settings().upload_dir
    if not file_storage.hosted() and folder.exists():
        present = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
        if present - set(manifest.documents):
            raise BackupError(f"There are other documents in {folder}. Move them away first, never delete them.")
    for path, fingerprint in manifest.documents.items():
        if path in manifest.missing_documents:
            continue
        try:
            file_storage.save(path, b"".join(reader.chunks(f"files/{path}")))
        except ServiceUnavailableError as error:
            if not _is_there(path, fingerprint):
                raise BackupError("The file storage refused a document. The database is still empty, so you can run "
                                  "the same command again.") from error


def _is_there(path: str, fingerprint: str) -> bool:
    """A hosted storage refuses a document that an earlier try has already restored."""
    try:
        file_storage.read(path, fingerprint)
    except ServiceUnavailableError:
        return False
    return True


def _close_old_logins(manifest: Manifest) -> None:
    """A login that was ended after the backup would otherwise be open again."""
    with _owner_session() as db:
        db.execute(update(UserSession).where(UserSession.ended_at.is_(None)).values(ended_at=utc_now()))
        audit_service.record(db, "BACKUP_RESTORED", "system", audit_service.NOBODY, details={
            "made_at": manifest.made_at, "audit_entries": manifest.audit_entries})
        db.commit()
