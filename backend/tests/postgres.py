"""Run the tests on PostgreSQL instead of SQLite.

Set TEST_DATABASE_URL to a local PostgreSQL server where the user may create
databases, for example:

    postgresql+psycopg://postgres@localhost:5432/postgres

The migrations in supabase/migrations/ are applied once to a template database.
Every test then gets its own copy of it, which is dropped afterwards. Because
databases are created and dropped, only a server on this computer is accepted:
never point this at Supabase or at a database with real data.

The application connects like on a hosted server: with the limited database roles and
never as the owner. A test that needs the owner asks for `owner_session`.
"""

import os
import secrets
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.migrate import apply_migrations
from app.database.session import get_database

TEMPLATE = "dual_lens_test_template_" + uuid.uuid4().hex[:12]
TEST_PREFIX = "dual_lens_test_"
# One login with both roles, because the tests run the evaluations inside the API process.
LOGIN, LOGIN_PASSWORD = "dual_lens_login_" + uuid.uuid4().hex[:12], secrets.token_hex(16)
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
        with template.begin() as connection:
            connection.execute(text(f"CREATE ROLE {LOGIN} LOGIN PASSWORD '{LOGIN_PASSWORD}' "
                                    "IN ROLE dual_lens_app, dual_lens_worker"))
            # The demo login exists only on the computers of the team, so the real roles have no right on its table.
            connection.execute(text(f"GRANT SELECT, INSERT, DELETE ON prototype_credentials TO {LOGIN}"))
            connection.execute(text(f"CREATE POLICY demo_login ON prototype_credentials TO {LOGIN} USING (true)"))
    finally:
        template.dispose()
    return admin


def finish(admin: Engine) -> None:
    with admin.connect() as connection:
        connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{TEMPLATE}"')
        connection.exec_driver_sql(f"DROP ROLE IF EXISTS {LOGIN}")
    admin.dispose()


def owner_engine() -> Engine:
    """The owner of the database of the current test."""
    url = make_url(os.environ["TEST_DATABASE_URL"]).set(database=make_url(get_settings().database_url).database)
    return create_engine(url)


@contextmanager
def owner_session() -> Iterator[Session]:
    """Somebody with full access to the database. On SQLite everybody has it."""
    if get_database().is_sqlite:
        with get_database().write_sessions() as db:
            yield db
        return
    engine = owner_engine()
    try:
        with Session(engine, expire_on_commit=False) as db:
            yield db
    finally:
        engine.dispose()


def create_test_database(admin: Engine) -> str:
    """A fresh copy of the template. Returns its URL for the limited login."""
    name = TEST_PREFIX + uuid.uuid4().hex[:12]
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE "{TEMPLATE}"'))
    return admin.url.set(database=name, username=LOGIN, password=LOGIN_PASSWORD).render_as_string(hide_password=False)


def drop_test_database(admin: Engine, url: str) -> None:
    name = make_url(url).database
    if not name or not name.startswith(TEST_PREFIX) or len(name) != len(TEST_PREFIX)+12 or not name.isidentifier():
        raise ValueError("Unexpected test database name")
    with admin.connect() as connection:
        # FORCE also ends connections that a background job may still hold.
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
