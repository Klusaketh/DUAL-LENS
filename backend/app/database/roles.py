"""Give the two database roles of a hosted server a new password.

Run from the backend folder, after the migrations:  python -m app.database.roles

It connects as the owner (MIGRATION_DATABASE_URL), creates two random passwords and prints the two
connection strings once. Copy them into the settings of the server. Running it again replaces both
passwords, for example when one of them became known.
"""

import secrets

import psycopg
from psycopg import sql
from sqlalchemy.engine import URL, make_url

from app.database.migrate import owner_url
from app.database.session import postgres_options

ROLES = {"DATABASE_URL": "dual_lens_app", "WORKER_DATABASE_URL": "dual_lens_worker"}


def login_name(owner: URL, role: str) -> str:
    """Supabase's session pooler wants the project after the name: postgres.<project>."""
    _, dot, project = (owner.username or "").partition(".")
    return role + dot + project


def renew_passwords(url: str) -> dict[str, str]:
    """Returns the connection string for each setting."""
    owner = make_url(url)
    options = {**owner.translate_connect_args(username="user", database="dbname"), **owner.query, **postgres_options(url)}
    result: dict[str, str] = {}
    with psycopg.connect(**options) as connection:
        for setting, role in ROLES.items():
            password = secrets.token_urlsafe(32)
            # Only a hash leaves this computer, so the password cannot appear in a log of the database.
            verifier = connection.pgconn.encrypt_password(password.encode(), role.encode(), b"scram-sha-256").decode()
            connection.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(verifier)))
            address = owner.set(username=login_name(owner, role), password=password)
            result[setting] = address.render_as_string(hide_password=False)
    return result


def main() -> None:
    settings = renew_passwords(owner_url())
    print("New passwords. Copy both lines into the settings of the server. They are shown only once.\n")
    for name, value in settings.items():
        print(f"{name}={value}\n")


if __name__ == "__main__":
    main()
