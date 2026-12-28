"""Apply the SQL migrations in supabase/migrations/ to a PostgreSQL database.

Run from the backend folder:  python -m app.database.migrate

It connects as the owner of the database: MIGRATION_DATABASE_URL, or DATABASE_URL when that is
empty (a local database). The running programs use weaker roles, see app/database/roles.py.

Each file runs once, in name order, inside its own transaction. The table
schema_migrations remembers which files ran and a hash of their content, so a
file that was changed after it ran is reported instead of silently skipped.
SQLite does not use this: the prototype creates its tables from the models.
"""

import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, create_engine, text

from app.config import BACKEND_DIR, get_settings
from app.database.session import postgres_options

MIGRATIONS_DIR = BACKEND_DIR.parent / "supabase" / "migrations"

_CREATE_HISTORY = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     text        PRIMARY KEY,
    checksum    char(64)    NOT NULL,
    applied_at  timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY;
"""


class MigrationError(Exception):
    pass


@dataclass(frozen=True)
class Migration:
    version: str  # the file name without ".sql", e.g. "0003_rubrics"
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def load_migrations(folder: Path = MIGRATIONS_DIR) -> list[Migration]:
    files = sorted(folder.glob("*.sql"))
    return [Migration(file.stem, file.read_text(encoding="utf-8")) for file in files]


def apply_migrations(engine: Engine, migrations: list[Migration] | None = None) -> list[str]:
    """Apply what has not run yet. Returns the versions applied now."""
    if engine.dialect.name != "postgresql":
        raise MigrationError("Migrations are for PostgreSQL. SQLite creates its tables from the models.")
    migrations = load_migrations() if migrations is None else migrations
    with engine.begin() as connection:
        connection.exec_driver_sql(_CREATE_HISTORY)
        rows = connection.execute(text("SELECT version, checksum FROM schema_migrations"))
        applied = {row.version: row.checksum for row in rows}

    for migration in migrations:
        if migration.version in applied and applied[migration.version] != migration.checksum:
            raise MigrationError(
                f"{migration.version}.sql was changed after it was applied. "
                "Never edit an applied migration: add a new file instead."
            )

    newly_applied = []
    for migration in migrations:
        if migration.version in applied:
            continue
        with engine.begin() as connection:
            # The driver's own cursor, without parameters, sends the file exactly as it is:
            # several statements, $$ bodies and % signs.
            with connection.connection.cursor() as cursor:
                cursor.execute(migration.sql)
            connection.execute(
                text("INSERT INTO schema_migrations (version, checksum) VALUES (:version, :checksum)"),
                {"version": migration.version, "checksum": migration.checksum},
            )
        newly_applied.append(migration.version)
    return newly_applied


def owner_url() -> str:
    settings = get_settings()
    url = settings.migration_database_url or settings.database_url
    if url.startswith("sqlite"):
        sys.exit("DATABASE_URL points to SQLite. Set it to a PostgreSQL database first.")
    return url


def main() -> None:
    url = owner_url()
    engine = create_engine(url, connect_args=postgres_options(url), hide_parameters=True)
    try:
        applied = apply_migrations(engine)
    except MigrationError as error:
        sys.exit(str(error))
    finally:
        engine.dispose()
    if applied:
        print("Applied: " + ", ".join(applied))
    else:
        print("The database is up to date.")


if __name__ == "__main__":
    main()
