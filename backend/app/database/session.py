"""Database engine and sessions.

SQLite allows one writer at a time. Requests that change data therefore open their
transaction with BEGIN IMMEDIATE, which takes the write lock first. That makes
"check, then change" safe when two requests arrive together (e.g. two reviewers
finalizing). On PostgreSQL the same job is done by SELECT ... FOR UPDATE, the status
compare-and-set and the unique constraints.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


class Database:
    def __init__(self, url: str):
        self.is_sqlite = url.startswith("sqlite")
        if self.is_sqlite:
            Path(make_url(url).database or "").parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, pool_pre_ping=not self.is_sqlite)
        write_engine = self.engine
        if self.is_sqlite:
            _prepare_sqlite(self.engine)
            write_engine = self.engine.execution_options(sqlite_begin="BEGIN IMMEDIATE")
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


def create_tables() -> None:
    """Create all tables and triggers. Used for SQLite only: PostgreSQL uses SQL migrations."""
    import app.models  # noqa: F401  (registers every table)
    from app.database import triggers  # noqa: F401  (registers the SQLite triggers)
    from app.database.base import Base

    engine = get_database().engine
    Base.metadata.create_all(engine)
    # SQLite create_all does not add columns to existing prototype databases.
    if engine.dialect.name == "sqlite":
        from sqlalchemy import inspect
        additions = {
            "hackathons": {"registration_deadline": "DATETIME"},
            "submissions": {"problem_statement": "TEXT", "proposed_solution": "TEXT", "tech_stack": "VARCHAR(500)"},
            "submission_files": {"category": "VARCHAR(20) NOT NULL DEFAULT 'supporting'"},
        }
        with engine.begin() as connection:
            for table, columns in additions.items():
                existing = {c["name"] for c in inspect(connection).get_columns(table)}
                for name, sql_type in columns.items():
                    if name not in existing:
                        connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")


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
