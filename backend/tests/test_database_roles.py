"""PostgreSQL only: what each database role of a hosted server may do, and what it may not.

The rest of the test suite also runs with these limited roles (see tests/postgres.py), so every
function of the program is known to work with them.
"""

import os
import subprocess
import sys
import uuid
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from app.config import BACKEND_DIR, get_settings
from app.database.migrate import apply_migrations, load_migrations
from app.database.roles import login_name, renew_passwords
from app.database.session import SCHEMA_VERSION, check_database, configure_database, get_database
from app.services.evaluation_orchestrator import run_jobs
from tests.helpers import World, ok
from tests.postgres import owner_engine, owner_session

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="PostgreSQL tests need TEST_DATABASE_URL"
)

APP, WORKER = "dual_lens_app", "dual_lens_worker"
R, RI, RIU, RID, RIUD, RU = "S", "SI", "SIU", "SID", "SIUD", "SU"  # Select, Insert, Update (some columns), Delete

# Every table must be in this list. A new table fails the test until somebody has decided its rights.
EXPECTED: dict[str, tuple[str, str]] = {  # table: (API, worker)
    "event_models": (RIU, R), "model_rates": (RI, ""), "model_studies": (RI, ""),
    "appeals": (RIU, ""), "archive_contents": (RID, R), "audit_logs": (RI, RI), "certificates": (RID, ""), "criterion_scores": (R, RI),
    "document_segments": (RIU, R), "evaluation_jobs": (RI, RU), "evaluations": (R, RIU), "evidence_packages": (RIU, R), "evidence_references": (R, RI),
    "final_results": (RI, RI), "hackathon_evaluators": (RI, ""), "hackathons": (RIU, R), "manual_review_scores": (RI, ""),
    "manual_reviews": (RIU, RI), "organizer_requests": (RIUD, ""), "prototype_credentials": ("", ""),
    "repository_snapshots": (RID, R), "rubric_criteria": (RID, R), "rubrics": (RIU, R), "schema_migrations": (R, R),
    "similarity_reviews": (RIUD, ""), "starter_projects": (RID, ""), "student_profiles": (RID, R), "submission_consents": (RI, ""), "submission_files": (RIU, R), "submissions": (RIU, RU),
    "team_members": (RID, R), "teams": (RI, R), "user_sessions": (RIU, ""), "users": (RIU, R),
    "verification_results": (R, RI), "worker_status": (R, RIU), "workspace_events": (RI, ""),
    "workspace_invitations": (RIUD, ""), "workspaces": (RI, ""),
}


@pytest.fixture
def owner() -> Iterator[Engine]:
    engine = owner_engine()
    yield engine
    engine.dispose()


@pytest.fixture
def login_as(owner: Engine) -> Iterator[Callable[[str], Engine]]:
    """A connection with exactly one of the two roles, like on a hosted server."""
    engines: list[Engine] = []
    names: list[str] = []

    def connect(role: str) -> Engine:
        name = f"dual_lens_only_{uuid.uuid4().hex[:10]}"
        with owner.begin() as connection:
            connection.execute(text(f"CREATE ROLE {name} LOGIN PASSWORD 'only-for-this-test' IN ROLE {role}"))
        names.append(name)
        engines.append(create_engine(owner.url.set(username=name, password="only-for-this-test")))
        return engines[-1]

    yield connect
    for engine in engines:
        engine.dispose()
    with owner.begin() as connection:
        for name in names:
            connection.execute(text(f"DROP ROLE {name}"))


def denied(engine: Engine, statement: str, match: str = "permission denied|must be owner|row-level security") -> None:
    with engine.connect() as connection, pytest.raises(DBAPIError, match=match):
        connection.execute(text(statement))


def test_every_table_gives_exactly_the_agreed_rights(owner: Engine) -> None:
    with owner.connect() as connection:
        tables = connection.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).all()
        assert set(tables) == set(EXPECTED)
        for table in tables:
            for role, expected in zip((APP, WORKER), EXPECTED[table], strict=True):
                rights = "".join(
                    letter for letter, right in (("S", "SELECT"), ("I", "INSERT"), ("U", "UPDATE"), ("D", "DELETE"))
                    if connection.scalar(text(
                        f"SELECT has_table_privilege('{role}', '{table}', '{right}')"
                        + (f" OR has_any_column_privilege('{role}', '{table}', '{right}')" if right != "DELETE" else "")))
                )
                assert rights == expected, (table, role)
                # A right without a policy, or a policy without a right, would be a mistake.
                policies = connection.scalar(text(
                    "SELECT count(*) FROM pg_policies WHERE tablename = :table AND permissive = 'PERMISSIVE' "
                    "AND :role = ANY(roles)"), {"table": table, "role": role})
                assert policies == (1 if expected else 0), (table, role)
                assert not connection.scalar(text(f"SELECT has_table_privilege('{role}', '{table}', 'TRUNCATE')"))


@pytest.mark.parametrize("role", [APP, WORKER])
def test_neither_program_can_remove_a_protection(login_as: Callable[[str], Engine], role: str) -> None:
    engine = login_as(role)
    for statement in (
        "DROP TRIGGER trg_final_results_no_update ON final_results",
        "ALTER TABLE final_results DISABLE TRIGGER ALL",
        "ALTER TABLE audit_logs DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE verification_results DROP CONSTRAINT ck_verification_results_limit_is_fixed",
        "DROP TABLE audit_logs", "TRUNCATE audit_logs", "DELETE FROM audit_logs",
        "UPDATE final_results SET final_score = 100", "UPDATE evaluations_x SET x = 1",
        "CREATE TABLE extra (x int)", "CREATE ROLE helper", "SET SESSION AUTHORIZATION postgres",
        "SELECT * FROM prototype_credentials",
        "UPDATE users SET id = gen_random_uuid()", "UPDATE audit_logs SET action = 'x'",
    ):
        denied(engine, statement, "permission denied|must be owner|does not exist|row-level security")


def test_the_api_cannot_write_an_evaluation_or_an_automatic_result(
    world: World, login_as: Callable[[str], Engine]
) -> None:
    submission_id = world.evaluated("Rural Telehealth Connect")
    api = login_as(APP)
    columns = "(id, submission_id, source, final_score, aggregation_method, verification_result_id, finalized_at, created_at)"
    denied(api, "UPDATE evaluations SET calculated_total = 99")
    denied(api, "INSERT INTO evaluations SELECT * FROM evaluations")
    denied(api, "INSERT INTO verification_results SELECT * FROM verification_results")
    denied(api, "UPDATE evaluation_jobs SET status = 'completed'")
    denied(api, f"INSERT INTO final_results {columns} SELECT gen_random_uuid(), '{submission_id}', 'auto', 82.5, 'x', id, "
                "now(), now() FROM verification_results", "row-level security")
    denied(api, "UPDATE submissions SET status = 'auto_finalized'", "row-level security|status step")


def test_the_worker_cannot_act_for_a_person(
    world: World, owner: Engine, login_as: Callable[[str], Engine]
) -> None:
    world.evaluated("Crop Disease Scanner")
    worker = login_as(WORKER)
    for statement in (
        "UPDATE users SET role = 'admin'", "SELECT * FROM user_sessions", "SELECT * FROM workspace_invitations",
        "UPDATE manual_reviews SET status = 'finalized'", "UPDATE rubrics SET title = 'x'",
        "UPDATE submissions SET project_title = 'x'", "UPDATE hackathons SET results_released_at = now()",
    ):
        denied(worker, statement, "permission denied")
    review = world.pending_review()["review_id"]
    with owner.begin() as connection:  # the check of the score would refuse it too; here only the role counts
        connection.execute(text("DROP TRIGGER trg_final_results_match ON final_results"))
    denied(worker, "INSERT INTO final_results (id, submission_id, source, final_score, aggregation_method, manual_review_id, "
                   f"finalized_at, created_at) SELECT gen_random_uuid(), submission_id, 'manual', 50, 'x', id, now(), now() "
                   f"FROM manual_reviews WHERE id = '{review}'", "row-level security")


def test_each_program_does_its_own_part_with_its_own_role(
    world: World, login_as: Callable[[str], Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The organizer starts the evaluation with the API role, the worker role finishes it, a judge decides with the API role."""
    hackathon_id = world.open_hackathon()
    submission_id = world.submitted(hackathon_id, "Crop Disease Scanner")
    ok(world.set_status(hackathon_id, "closed"))
    both = get_settings().database_url

    def use(role: str) -> None:
        configure_database(login_as(role).url.render_as_string(hide_password=False))

    waiting: list = []
    monkeypatch.setattr("app.api.v1.evaluations.run_jobs", waiting.extend)
    use(APP)
    ok(world.evaluate(submission_id), 202)
    use(WORKER)
    run_jobs(waiting)
    use(APP)
    assert world.verification(submission_id)["decision"] == "manual_review_required"
    assert ok(world.finalize(world.pending_review()["review_id"]))["final_score"] == "80.500"
    ok(world.client.post(f"/api/v1/hackathons/{hackathon_id}/release-results", headers=world.organizer))
    assert ok(world.client.get("/api/v1/audit-logs/verify", headers=world.admin))["ok"] is True
    configure_database(both)


def test_the_public_roles_of_supabase_get_nothing_today_and_later(owner: Engine) -> None:
    """Supabase gives these roles rights on every new table by itself, so this is prepared here first."""
    name = f"dual_lens_test_{uuid.uuid4().hex[:12]}"
    admin = create_engine(owner.url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    roles = ("anon", "authenticated", "service_role")
    with admin.connect() as connection:
        missing = [role for role in roles
                   if not connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role})]
        for role in missing:
            connection.execute(text(f"CREATE ROLE {role} NOLOGIN"))
        connection.execute(text(f"CREATE DATABASE {name}"))
    engine = create_engine(owner.url.set(database=name))
    try:
        with engine.begin() as connection:
            for kind in ("TABLES", "SEQUENCES", "FUNCTIONS"):
                connection.execute(text(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON {kind} TO {', '.join(roles)}"))
        apply_migrations(engine)
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE a_later_table (x int)"))
            open_tables = connection.execute(text(
                "SELECT t.tablename, r.rolname FROM pg_tables t CROSS JOIN pg_roles r WHERE t.schemaname = 'public' "
                "AND r.rolname IN ('anon', 'authenticated', 'service_role') "
                "AND has_table_privilege(r.oid, 'public.' || t.tablename, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')")).all()
            assert open_tables == []
    finally:
        engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
            for role in missing:
                connection.execute(text(f"DROP ROLE {role}"))
        admin.dispose()


# --- Start checks -----------------------------------------------------------------------------


def test_a_hosted_server_refuses_the_owner_of_the_database(owner: Engine, login_as: Callable[[str], Engine]) -> None:
    limited = get_settings().database_url
    configure_database(owner.url.render_as_string(hide_password=False))
    with pytest.raises(RuntimeError, match="owner of the database"):
        check_database("hosted")
    check_database("local")  # on the own computer it is fine
    for role in (APP, WORKER):
        configure_database(login_as(role).url.render_as_string(hide_password=False))
        check_database("hosted")
    configure_database(limited)


def test_an_old_database_is_noticed_at_the_start() -> None:
    assert SCHEMA_VERSION == load_migrations()[-1].version
    with owner_session() as db:
        db.execute(text("DELETE FROM schema_migrations WHERE version = :version"), {"version": SCHEMA_VERSION})
        db.commit()
    with pytest.raises(RuntimeError, match="app.database.migrate"):
        check_database("local")


def test_a_hanging_query_is_stopped() -> None:
    with get_database().engine.connect() as connection:
        limits = {name: connection.scalar(text(f"SHOW {name}")) for name in (
            "statement_timeout", "lock_timeout", "idle_in_transaction_session_timeout")}
        assert limits == {"statement_timeout": "30s", "lock_timeout": "10s", "idle_in_transaction_session_timeout": "1min"}
        connection.execute(text("SET statement_timeout = '50ms'"))
        with pytest.raises(DBAPIError, match="statement timeout"):
            connection.execute(text("SELECT pg_sleep(2)"))


# --- Passwords of the two roles -----------------------------------------------------------------


def test_new_passwords_work_and_replace_the_old_ones(owner: Engine) -> None:
    """The roles belong to the whole test server, so they are switched off again afterwards."""
    url = owner.url.render_as_string(hide_password=False)
    try:
        first, second = renew_passwords(url), renew_passwords(url)
        assert set(first) == {"DATABASE_URL", "WORKER_DATABASE_URL"} and first != second
        for setting, role in (("DATABASE_URL", APP), ("WORKER_DATABASE_URL", WORKER)):
            engine = create_engine(second[setting])
            with engine.connect() as connection:
                assert connection.scalar(text("SELECT current_user")) == role
            engine.dispose()
        with owner.connect() as connection:
            stored = connection.scalars(text(
                "SELECT rolpassword FROM pg_authid WHERE rolname LIKE 'dual_lens_%' AND rolpassword IS NOT NULL")).all()
        assert stored and all(value.startswith("SCRAM-SHA-256$") for value in stored)
    finally:
        with owner.begin() as connection:
            for role in (APP, WORKER):
                connection.execute(text(f"ALTER ROLE {role} NOLOGIN PASSWORD NULL"))


def test_the_name_for_the_connection_pooler_keeps_the_project() -> None:
    assert login_name(make_url("postgresql+psycopg://postgres.abcd:x@pooler.example/postgres"), APP) == f"{APP}.abcd"
    assert login_name(make_url("postgresql+psycopg://postgres:x@db.example/postgres"), APP) == APP


def test_the_worker_program_starts_with_the_worker_role(login_as: Callable[[str], Engine]) -> None:
    url = login_as(WORKER).url.render_as_string(hide_password=False)
    process = subprocess.Popen(
        [sys.executable, "-m", "app.worker"], cwd=BACKEND_DIR, text=True, stderr=subprocess.PIPE,
        env={**os.environ, "DATABASE_URL": url, "JOB_MODE": "worker"})
    try:
        assert process.stderr is not None
        lines = []
        for line in process.stderr:
            lines.append(line)
            if "ready" in line:
                break
        assert "ready" in "".join(lines), "".join(lines)
    finally:
        process.terminate()
        process.wait(timeout=20)
