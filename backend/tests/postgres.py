"""Run the tests on PostgreSQL instead of SQLite.

Set TEST_DATABASE_URL to a local PostgreSQL server where the user may create
databases, for example:

    postgresql+psycopg://postgres@localhost:5432/postgres

The migrations in supabase/migrations/ are applied once to a template database.
Every test then gets its own copy of it, which is dropped afterwards. Because
databases are created and dropped, only a server on this computer is accepted:
never point this at Supabase or at a database with real data.
"""

import os
import uuid

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url

from app.database.migrate import apply_migrations

TEMPLATE = "dual_lens_test_template_" + uuid.uuid4().hex[:12]
TEST_PREFIX = "dual_lens_test_"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def admin_url() -> str | None:
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        return None
    host = make_url(url).host or "localhost"
    if host not in LOCAL_HOSTS:
        raise RuntimeError(f"TEST_DATABASE_URL must point to this computer, not {host}.")
    return url


def url_for(admin: Engine, database: str) -> str:
    return admin.url.set(database=database).render_as_string(hide_password=False)


def prepare(url: str) -> Engine:
    """Build the template. Returns the admin engine."""
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{TEMPLATE}"'))
    template = create_engine(url_for(admin, TEMPLATE))
    try:
        apply_migrations(template)
    finally:
        template.dispose()
    return admin


def create_test_database(admin: Engine) -> str:
    """A fresh copy of the template. Returns its URL."""
    name = TEST_PREFIX + uuid.uuid4().hex[:12]
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE "{TEMPLATE}"'))
    return url_for(admin, name)


def drop_test_database(admin: Engine, url: str) -> None:
    name = make_url(url).database
    if not name or not name.startswith(TEST_PREFIX) or len(name) != len(TEST_PREFIX)+12 or not name.isidentifier():
        raise ValueError("Unexpected test database name")
    with admin.connect() as connection:
        # FORCE also ends connections that a background job may still hold.
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
