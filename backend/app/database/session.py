"""Database engine and sessions.

SQLite allows one writer at a time. Requests that change data therefore open their
transaction with BEGIN IMMEDIATE, which takes the write lock first. That makes
"check, then change" safe when two requests arrive together (e.g. two reviewers
finalizing). On PostgreSQL the same job is done by SELECT ... FOR UPDATE, the status
compare-and-set and the unique constraints.

A hosted server connects with an encrypted connection and with a database role that can
neither change the schema nor finished results (supabase/migrations/20261227092000_database_roles.sql).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

# The newest file in supabase/migrations/. A test compares both.
SCHEMA_VERSION = "20261228100000_model_studies"
CONNECT_SECONDS = 10
# A query that hangs or waits for a lock must not block the server.
POSTGRES_LIMITS = {
    "statement_timeout": "30s", "lock_timeout": "10s", "idle_in_transaction_session_timeout": "60s",
}


def postgres_options(url: str) -> dict[str, Any]:
    """Connection options that the address itself does not set. Only a database on the same computer
    may be used without encryption."""
    options: dict[str, Any] = {"connect_timeout": CONNECT_SECONDS}
    address = make_url(url)
    if address.host in (None, "localhost", "127.0.0.1", "::1"):
        return options
    if ca_file := get_settings().database_ca_file:
        return options | {"sslmode": "verify-full", "sslrootcert": str(ca_file)}
    if "sslmode" not in address.query:
        options["sslmode"] = "require"
    return options


class Database:
    def __init__(self, url: str):
        self.is_sqlite = url.startswith("sqlite")
        if self.is_sqlite:
            Path(make_url(url).database or "").parent.mkdir(parents=True, exist_ok=True)
        # hide_parameters: error messages and logs never contain the values of a query.
        self.engine = create_engine(url, pool_pre_ping=not self.is_sqlite, hide_parameters=True,
                                    connect_args={} if self.is_sqlite else postgres_options(url))
        write_engine = self.engine
        if self.is_sqlite:
            _prepare_sqlite(self.engine)
            write_engine = self.engine.execution_options(sqlite_begin="BEGIN IMMEDIATE")
        else:
            _limit_postgres(self.engine)
        self.read_sessions = sessionmaker(self.engine, expire_on_commit=False)
        self.write_sessions = sessionmaker(write_engine, expire_on_commit=False)


def _prepare_sqlite(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def on_connect(connection: Any, _record: Any) -> None:
        connection.isolation_level = None  # we send BEGIN ourselves (see below)
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA busy_timeout = 30000")
        cursor.close()

    @event.listens_for(engine, "begin")
    def on_begin(connection: Any) -> None:
        statement = connection.get_execution_options().get("sqlite_begin", "BEGIN")
        connection.exec_driver_sql(statement)


def _limit_postgres(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def on_connect(connection: Any, _record: Any) -> None:
        with connection.cursor() as cursor:
            for name, value in POSTGRES_LIMITS.items():
                cursor.execute(f"SET {name} = '{value}'")
        connection.commit()  # otherwise the settings end with this transaction


def check_database(deployment_mode: str) -> None:
    """Called when a program starts. Refuses an old schema and, on a hosted server, a too powerful role."""
    if get_database().is_sqlite:
        return
    with get_database().engine.connect() as connection:
        applied = connection.scalar(text("SELECT max(version) FROM schema_migrations"))
        if applied is None or applied < SCHEMA_VERSION:
            raise RuntimeError("The database is not up to date. Run: python -m app.database.migrate")
        if deployment_mode != "hosted":
            return
        powerful = connection.scalar(text(
            "SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR EXISTS ("
            "  SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            "  WHERE n.nspname = 'public' AND c.relkind = 'r' AND pg_has_role(current_user, c.relowner, 'USAGE'))"
            " FROM pg_roles WHERE rolname = current_user"))
    if powerful:
        raise RuntimeError(
            "DATABASE_URL uses the owner of the database, who can remove every protection. "
            "Use the role dual_lens_app or dual_lens_worker, see docs/DEPLOYMENT.md.")


_database: Database | None = None


def configure_database(url: str) -> Database:
    """Choose the database. Tests call this with a temporary file."""
    global _database
    if _database is not None:
        _database.engine.dispose()
    _database = Database(url)
    return _database


def get_database() -> Database:
    if _database is None:
        return configure_database(get_settings().database_url)
    return _database


def create_tables(engine: Engine | None = None) -> None:
    """Create all tables and triggers. Used for SQLite only: PostgreSQL uses SQL migrations.

    An older database gets the columns and rules that are new. `engine`: another file than the one in use.
    """
    import app.models  # noqa: F401  (registers every table)
    from app.database import triggers
    from app.database.base import Base

    engine = engine or get_database().engine
    Base.metadata.create_all(engine)
    # SQLite create_all does not add columns to existing prototype databases.
    if engine.dialect.name == "sqlite":
        from sqlalchemy import inspect
        additions = {
            "manual_reviews": {"student_feedback": "TEXT"},
            "hackathons": {"registration_deadline": "DATETIME"},
            "evaluation_jobs": {"redaction_summary": "JSON NOT NULL DEFAULT '{}'"},
            "audit_logs": {"outcome": "VARCHAR(10)", "request_id": "VARCHAR(36)"},
            "submissions": {"problem_statement": "TEXT", "proposed_solution": "TEXT", "tech_stack": "VARCHAR(500)"},
            "repository_snapshots": {"listing": "JSON NOT NULL DEFAULT '[]'"},
            "submission_files": {
                "category": "VARCHAR(20) NOT NULL DEFAULT 'supporting'",
                "malware_scan": "VARCHAR(10) NOT NULL DEFAULT 'skipped'",
                "purged_at": "DATETIME",
            },
        }
        with engine.begin() as connection:
            for table, columns in additions.items():
                existing = {c["name"] for c in inspect(connection).get_columns(table)}
                for name, sql_type in columns.items():
                    if name not in existing:
                        connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")
            triggers.install(connection)  # after the columns, because the rules name them


@contextmanager
def read_session() -> Iterator[Session]:
    with get_database().read_sessions() as session:
        yield session


@contextmanager
def write_session() -> Iterator[Session]:
    """A session for changing data. The caller must commit; leaving without it rolls back."""
    with get_database().write_sessions() as session:
        yield session


def get_db(request: Request) -> Iterator[Session]:
    """One session per request: read-only for GET, write session for everything else."""
    open_session = read_session if request.method == "GET" else write_session
    with open_session() as session:
        yield session


def get_read_db() -> Iterator[Session]:
    """For POST endpoints that do not change data (login)."""
    with read_session() as session:
        yield session
