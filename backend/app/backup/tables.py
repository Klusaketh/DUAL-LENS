"""Copies all rows out of a database and into an empty one. SQLite: the whole file. PostgreSQL: table by table with COPY."""

import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from psycopg import sql
from sqlalchemy import Connection, Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.backup.container import CHUNK_BYTES, BackupError, Manifest, Reader, Writer
from app.database.migrate import apply_migrations, load_migrations
from app.database.session import SCHEMA_VERSION, postgres_options

SQLITE_PART = "database/dual_lens.db"


def connect(url: str) -> Engine:
    options = {} if url.startswith("sqlite") else postgres_options(url)
    return create_engine(url, hide_parameters=True, connect_args=options)


# --- SQLite ------------------------------------------------------------------------------


@contextmanager
def sqlite_snapshot(url: str) -> Iterator[Path]:
    """A complete copy while the program may still be running."""
    source = Path(make_url(url).database or "")
    if not source.is_file():
        raise BackupError(f"There is no database at {source}.")
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy.db"
        original, target = sqlite3.connect(source), sqlite3.connect(copy)
        try:
            original.backup(target)
        finally:
            original.close()
            target.close()
        yield copy


def file_chunks(path: Path) -> Iterator[bytes]:
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK_BYTES):
            yield chunk


def write_sqlite_file(reader: Reader, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        for chunk in reader.chunks(SQLITE_PART):
            stream.write(chunk)
    connection = sqlite3.connect(target)
    try:
        problems = connection.execute("PRAGMA integrity_check").fetchone()[0], connection.execute("PRAGMA foreign_key_check").fetchone()
    finally:
        connection.close()
    if problems != ("ok", None):
        raise BackupError("The database in the backup is damaged.")


# --- PostgreSQL --------------------------------------------------------------------------


def _tables(connection: Connection) -> list[str]:
    rows = connection.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"))
    return [name for name in rows if name != "schema_migrations"]


def _columns(connection: Connection, table: str) -> list[str]:
    return list(connection.scalars(text(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = :table "
        "AND is_generated = 'NEVER' ORDER BY ordinal_position"), {"table": table}))


def _copy(direction: str, table: str, columns: list[str]) -> sql.Composed:
    return sql.SQL("COPY {} ({}) " + direction).format(
        sql.Identifier("public", table), sql.SQL(", ").join(map(sql.Identifier, columns)))


def dump_postgres(connection: Connection, writer: Writer) -> None:
    """`connection` is one REPEATABLE READ transaction, so all tables belong to the same moment."""
    manifest = writer.manifest
    for table in _tables(connection):
        columns = _columns(connection, table)
        cursor = connection.connection.cursor()

        def rows(cursor=cursor, table=table, columns=columns) -> Iterator[bytes]:
            with cursor.copy(_copy("TO STDOUT", table, columns)) as copy:
                for block in copy:
                    yield bytes(block)

        writer.add(f"database/{table}.copy", rows())
        manifest.rows[table], manifest.columns[table] = cursor.rowcount, columns


def has_tables(connection: Connection) -> bool:
    return bool(connection.scalar(text("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")))


def is_completely_empty(connection: Connection) -> bool:
    """Stricter, because the test copy is removed together with everything around it."""
    return not connection.scalar(text(
        "SELECT (SELECT count(*) FROM pg_class WHERE relnamespace = 'public'::regnamespace)"
        " + (SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace)"))


def load_postgres(engine: Engine, reader: Reader, upgrade: bool = True) -> None:
    """Builds the tables with our own migrations, up to the version of the backup, and then fills them."""
    manifest = reader.manifest
    migrations = load_migrations()
    if manifest.schema_version not in [migration.version for migration in migrations]:
        raise BackupError("The backup is newer than this program. Use the program version of the backup or a newer one.")
    with engine.connect() as connection:
        if has_tables(connection):
            raise BackupError("The target database is not empty. A restore never overwrites existing data.")
    apply_migrations(engine, [migration for migration in migrations if migration.version <= manifest.schema_version])
    with engine.begin() as connection, _without_row_rules(connection):
        for table, columns in manifest.columns.items():
            with connection.connection.cursor() as cursor:
                with cursor.copy(_copy("FROM STDIN", table, columns)) as copy:
                    for chunk in reader.chunks(f"database/{table}.copy"):
                        copy.write(chunk)
    if upgrade:
        apply_migrations(engine)  # what has been added since the backup


@contextmanager
def _without_row_rules(connection: Connection) -> Iterator[None]:
    """For the time of one transaction. Our rules look at single changes, for example "no new file for a submitted
    project", and would refuse a complete copy. Links between tables are still checked, all together at the end."""
    tables = _tables(connection)
    links = connection.execute(text(
        "SELECT conrelid::regclass::text, quote_ident(conname) FROM pg_constraint "
        "WHERE contype = 'f' AND connamespace = 'public'::regnamespace")).all()
    # Rules that were added later and do not cover older rows ("NOT VALID").
    newer_rules = connection.execute(text(
        "SELECT conrelid::regclass::text, quote_ident(conname), pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE contype = 'c' AND NOT convalidated AND connamespace = 'public'::regnamespace")).all()

    def run(statement: str) -> None:
        connection.exec_driver_sql(statement.replace("%", "%%"))

    for table in tables:
        run(f'ALTER TABLE "{table}" DISABLE TRIGGER USER')
    for table, name in links:
        run(f"ALTER TABLE {table} ALTER CONSTRAINT {name} DEFERRABLE INITIALLY DEFERRED")
    for table, name, _definition in newer_rules:
        run(f"ALTER TABLE {table} DROP CONSTRAINT {name}")
    yield
    run("SET CONSTRAINTS ALL IMMEDIATE")
    for table, name in links:
        run(f"ALTER TABLE {table} ALTER CONSTRAINT {name} NOT DEFERRABLE")
    for table, name, definition in newer_rules:
        run(f"ALTER TABLE {table} ADD CONSTRAINT {name} {definition}")
    for table in tables:
        run(f'ALTER TABLE "{table}" ENABLE TRIGGER USER')


def remove_test_copy(engine: Engine) -> None:
    """The test copy holds personal data, so nothing of it may stay."""
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP SCHEMA public CASCADE")
        connection.exec_driver_sql("CREATE SCHEMA public")


def schema_version(connection: Connection) -> str:
    if connection.dialect.name == "sqlite":
        return SCHEMA_VERSION
    return connection.scalar(text("SELECT max(version) FROM schema_migrations")) or ""


def describe(connection: Connection, manifest: Manifest) -> None:
    """The last audit entry and the documents that must be there. Works with the tables of every version."""
    manifest.schema_version = schema_version(connection)
    last = connection.execute(text("SELECT sequence_no, record_hash FROM audit_logs ORDER BY sequence_no DESC LIMIT 1")).first()
    manifest.audit_entries, manifest.audit_hash = (last.sequence_no, last.record_hash) if last else (0, None)
    condition = "is_active AND purged_at IS NULL" if has_column(connection, "submission_files", "purged_at") else "is_active"
    rows = connection.execute(text(f"SELECT storage_path, sha256 FROM submission_files WHERE {condition} ORDER BY storage_path"))
    manifest.documents = {row.storage_path: row.sha256 for row in rows}


def has_column(connection: Connection, table: str, column: str) -> bool:
    return column in {item["name"] for item in inspect(connection).get_columns(table)}


def count_rows(connection: Connection, manifest: Manifest) -> dict[str, int]:
    return {table: connection.scalar(text(f'SELECT count(*) FROM "{table}"')) or 0 for table in manifest.rows}
