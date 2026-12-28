"""PostgreSQL only: the migrations, their triggers and Row Level Security.

Skipped unless TEST_DATABASE_URL is set (see tests/postgres.py). Every test gets a
fresh copy of the migrated database, so the rows below never leak between tests.
"""

import os
import re
import uuid
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401  (registers every table)
from app.database.base import Base
from app.database.migrate import Migration, MigrationError, apply_migrations, load_migrations
from tests.postgres import owner_engine

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="PostgreSQL tests need TEST_DATABASE_URL"
)

PROBE_ROLE = "dual_lens_rls_probe"
POSTGRES = postgresql.dialect()


# ---------------------------------------------------------------- helpers

@pytest.fixture
def engine() -> Iterator[Engine]:
    """The owner: these rules must hold even for somebody with every right."""
    owner = owner_engine()
    yield owner
    owner.dispose()


def run(engine: Engine, sql: str, **params: Any) -> Any:
    with engine.begin() as connection:
        return connection.execute(text(sql), params)


def refused(engine: Engine, sql: str, match: str, **params: Any) -> None:
    with pytest.raises(DBAPIError, match=match):
        run(engine, sql, **params)


def add_user(engine: Engine, role: str = "organizer") -> uuid.UUID:
    user_id = uuid.uuid4()
    run(engine, "INSERT INTO users (id, email, full_name, role) VALUES (:id, :email, 'Test User', :role)",
        id=user_id, email=f"{user_id}@test.example", role=role)
    return user_id


def add_hackathon(engine: Engine, owner: uuid.UUID) -> uuid.UUID:
    hackathon_id = uuid.uuid4()
    run(engine, "INSERT INTO hackathons (id, title, problem_statement, submission_deadline, created_by) "
                "VALUES (:id, 'Test hackathon', 'A problem', now() + interval '1 day', :owner)",
        id=hackathon_id, owner=owner)
    return hackathon_id


def add_rubric(engine: Engine, hackathon: uuid.UUID, scores: tuple[str, ...] = ("60", "40")) -> dict[str, Any]:
    rubric_id = uuid.uuid4()
    run(engine, "INSERT INTO rubrics (id, hackathon_id, version, title, total_max_score) "
                "VALUES (:id, :hackathon, 1, 'Rubric', 100)", id=rubric_id, hackathon=hackathon)
    criteria = []
    for number, max_score in enumerate(scores, start=1):
        criterion_id = uuid.uuid4()
        run(engine, "INSERT INTO rubric_criteria (id, rubric_id, criterion_key, name, description, max_score, "
                    "evaluation_guidance, display_order) "
                    "VALUES (:id, :rubric, :key, 'Criterion', 'What it measures', :max_score, 'How to score', :n)",
            id=criterion_id, rubric=rubric_id, key=f"c{number}", max_score=Decimal(max_score), n=number)
        criteria.append(criterion_id)
    return {"id": rubric_id, "criteria": criteria}


def approve(engine: Engine, rubric: uuid.UUID, approver: uuid.UUID) -> None:
    run(engine, "UPDATE rubrics SET status = 'approved', content_hash = repeat('a', 64), "
                "approved_by = :approver, approved_at = now() WHERE id = :id", id=rubric, approver=approver)


def add_job(engine: Engine, world: dict[str, Any]) -> uuid.UUID:
    job_id = uuid.uuid4()
    run(engine, "INSERT INTO evaluation_jobs (id, submission_id, attempt_number, rubric_id, prompt_version, "
                "input_package_hash, status, idempotency_key, triggered_by) "
                "VALUES (:id, :submission, :attempt, :rubric, 'v1', repeat('b', 64), 'completed', :key, :user)",
        id=job_id, submission=world["submission"], rubric=world["rubric"]["id"], user=world["user"],
        attempt=len(world["jobs"]) + 1, key=str(job_id))
    world["jobs"].append(job_id)
    return job_id


def add_evaluation(engine: Engine, world: dict[str, Any], job: uuid.UUID, provider: str, total: str) -> uuid.UUID:
    evaluation_id = uuid.uuid4()
    run(engine, "INSERT INTO evaluations (id, job_id, submission_id, provider, model_id, prompt_version, rubric_id, "
                "input_package_hash, status, calculated_total) "
                "VALUES (:id, :job, :submission, :provider, 'test-model', 'v1', :rubric, repeat('b', 64), "
                "'valid', :total)",
        id=evaluation_id, job=job, submission=world["submission"], provider=provider,
        rubric=world["rubric"]["id"], total=Decimal(total))
    return evaluation_id


def add_verification(engine: Engine, world: dict[str, Any], total_a: str, total_b: str) -> uuid.UUID:
    """One job with two valid evaluations and an "eligible" verification result."""
    job = add_job(engine, world)
    evaluation_a = add_evaluation(engine, world, job, "openai", total_a)
    evaluation_b = add_evaluation(engine, world, job, "anthropic", total_b)
    verification_id = uuid.uuid4()
    run(engine, "INSERT INTO verification_results (id, job_id, submission_id, evaluation_a_id, evaluation_b_id, "
                "total_a, total_b, difference, threshold, decision, reasons, criterion_differences, engine_version) "
                "VALUES (:id, :job, :submission, :a, :b, :total_a, :total_b, :difference, 5, "
                "'auto_finalize_eligible', '[]', '[]', '1.0')",
        id=verification_id, job=job, submission=world["submission"], a=evaluation_a, b=evaluation_b,
        total_a=Decimal(total_a), total_b=Decimal(total_b), difference=abs(Decimal(total_a) - Decimal(total_b)))
    return verification_id


@pytest.fixture
def world(engine: Engine) -> dict[str, Any]:
    """An organizer, a hackathon with an approved rubric (60 + 40), a team and a submission."""
    user = add_user(engine)
    hackathon = add_hackathon(engine, user)
    rubric = add_rubric(engine, hackathon)
    approve(engine, rubric["id"], user)
    team, submission = uuid.uuid4(), uuid.uuid4()
    run(engine, "INSERT INTO teams (id, hackathon_id, name, created_by) VALUES (:id, :hackathon, 'Team', :user)",
        id=team, hackathon=hackathon, user=user)
    run(engine, "INSERT INTO submissions (id, hackathon_id, team_id, rubric_id, project_title, project_description) "
                "VALUES (:id, :hackathon, :team, :rubric, 'Project', 'About the project')",
        id=submission, hackathon=hackathon, team=team, rubric=rubric["id"])
    return {"user": user, "hackathon": hackathon, "rubric": rubric, "team": team,
            "submission": submission, "jobs": []}


# ---------------------------------------------------------------- schema

def _type_name(column_type: Any) -> str:
    return str(column_type.compile(dialect=POSTGRES)).upper()


def test_migrations_create_exactly_the_tables_and_columns_of_the_models(engine: Engine) -> None:
    inspector = inspect(engine)
    assert set(inspector.get_table_names()) == set(Base.metadata.tables) | {"schema_migrations"}
    for table in Base.metadata.sorted_tables:
        in_database = {column["name"]: column for column in inspector.get_columns(table.name)}
        assert set(in_database) == set(table.columns.keys()), table.name
        for column in table.columns:
            found = in_database[column.name]
            where = f"{table.name}.{column.name}"
            assert found["nullable"] == column.nullable, where
            assert _type_name(found["type"]) == _type_name(column.type), where


def _names_in_models(table: Any) -> set[str]:
    ddl = str(CreateTable(table).compile(dialect=POSTGRES))
    ddl += "".join(str(CreateIndex(index).compile(dialect=POSTGRES)) for index in table.indexes)
    names = set(re.findall(r"CONSTRAINT (\w+)", ddl)) | set(re.findall(r"INDEX (\w+) ON", ddl))
    # A foreign key with use_alter is added after the table (hackathons <-> rubrics).
    return names | {fk.name for fk in table.foreign_key_constraints if fk.use_alter}


def test_constraint_and_index_names_match_the_models(engine: Engine) -> None:
    for table in Base.metadata.sorted_tables:
        rows = run(engine,
                   "SELECT conname FROM pg_constraint WHERE conrelid = CAST(:relation AS regclass) "
                   "AND contype <> 'n' "
                   "UNION SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename = :table",
                   relation=table.name, table=table.name)
        assert set(rows.scalars()) == _names_in_models(table), table.name


def test_every_table_has_row_level_security(engine: Engine) -> None:
    without = run(engine, "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND NOT rowsecurity")
    assert without.scalars().all() == []


def test_a_role_without_policies_sees_and_changes_nothing(engine: Engine, world: dict[str, Any]) -> None:
    """Like Supabase's "authenticated" role: even with table privileges, RLS hides every row."""
    run(engine, f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{PROBE_ROLE}') "
                f"THEN CREATE ROLE {PROBE_ROLE} NOLOGIN; END IF; END $$")
    run(engine, f"GRANT USAGE ON SCHEMA public TO {PROBE_ROLE}")
    run(engine, f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {PROBE_ROLE}")
    with engine.connect() as connection:
        connection.execute(text(f"SET ROLE {PROBE_ROLE}"))
        for table in ("users", "hackathons", "rubrics", "submissions", "audit_logs"):
            assert connection.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0, table
        assert connection.execute(text("UPDATE users SET full_name = 'Changed'")).rowcount == 0
        with pytest.raises(DBAPIError, match="row-level security"):
            connection.execute(text("INSERT INTO users (email, full_name) VALUES ('x@test.example', 'X')"))
        connection.rollback()
    # The owner (the backend) still sees the data.
    assert run(engine, "SELECT count(*) FROM users").scalar() == 1


# ---------------------------------------------------------------- triggers

def test_audit_log_is_append_only(engine: Engine) -> None:
    run(engine, "INSERT INTO audit_logs (sequence_no, actor_type, action, entity_type, entity_id, record_hash) "
                "VALUES (1, 'system', 'TEST', 'test', gen_random_uuid(), repeat('c', 64))")
    refused(engine, "UPDATE audit_logs SET action = 'CHANGED'", "append-only")
    refused(engine, "DELETE FROM audit_logs", "append-only")
    refused(engine, "TRUNCATE audit_logs", "append-only")


def test_approved_rubric_and_its_criteria_cannot_change(engine: Engine, world: dict[str, Any]) -> None:
    rubric, criterion = world["rubric"]["id"], world["rubric"]["criteria"][0]
    refused(engine, "UPDATE rubrics SET title = 'Changed' WHERE id = :id", "immutable", id=rubric)
    refused(engine, "UPDATE rubric_criteria SET max_score = 50 WHERE id = :id", "immutable", id=criterion)
    refused(engine, "DELETE FROM rubric_criteria WHERE id = :id", "immutable", id=criterion)
    refused(engine, "INSERT INTO rubric_criteria (rubric_id, criterion_key, name, description, max_score, "
                    "evaluation_guidance, display_order) VALUES (:id, 'new', 'New', 'New', 10, 'New', 3)",
            "immutable", id=rubric)
    refused(engine, "DELETE FROM rubrics WHERE id = :id", "immutable", id=rubric)


def test_approved_rubric_can_be_archived_unchanged(engine: Engine, world: dict[str, Any]) -> None:
    rubric = world["rubric"]["id"]
    refused(engine, "UPDATE rubrics SET status = 'archived', title = 'Changed' WHERE id = :id", "immutable", id=rubric)
    run(engine, "UPDATE rubrics SET status = 'archived' WHERE id = :id", id=rubric)
    assert run(engine, "SELECT status FROM rubrics WHERE id = :id", id=rubric).scalar() == "archived"
    refused(engine, "UPDATE rubrics SET status = 'approved' WHERE id = :id", "immutable", id=rubric)


def test_rubric_is_approved_only_when_the_criteria_add_up(engine: Engine) -> None:
    user = add_user(engine)
    rubric = add_rubric(engine, add_hackathon(engine, user), scores=("60", "30"))
    with pytest.raises(DBAPIError, match="add up"):
        approve(engine, rubric["id"], user)


def test_draft_rubric_can_be_deleted_with_its_criteria(engine: Engine) -> None:
    user = add_user(engine)
    rubric = add_rubric(engine, add_hackathon(engine, user))
    run(engine, "DELETE FROM rubrics WHERE id = :id", id=rubric["id"])
    assert run(engine, "SELECT count(*) FROM rubric_criteria").scalar() == 0


def test_team_member_must_be_in_the_hackathon_of_the_team(engine: Engine, world: dict[str, Any]) -> None:
    student = add_user(engine, role="student")
    other_hackathon = add_hackathon(engine, world["user"])
    refused(engine, "INSERT INTO team_members (team_id, user_id, hackathon_id) VALUES (:team, :user, :hackathon)",
            "does not match", team=world["team"], user=student, hackathon=other_hackathon)
    run(engine, "INSERT INTO team_members (team_id, user_id, hackathon_id) VALUES (:team, :user, :hackathon)",
        team=world["team"], user=student, hackathon=world["hackathon"])


def test_database_accepts_a_difference_of_exactly_5_and_refuses_more(
    engine: Engine, world: dict[str, Any]
) -> None:
    """The mandatory threshold rule, repeated by the database: abs(A - B) <= 5 is inclusive."""
    add_verification(engine, world, "80.00", "85.00")
    with pytest.raises(DBAPIError, match="ck_verification_results_eligible_is_possible"):
        add_verification(engine, world, "80.00", "85.01")


def test_finished_evaluation_cannot_change_or_disappear(engine: Engine, world: dict[str, Any]) -> None:
    evaluation = add_evaluation(engine, world, add_job(engine, world), "openai", "80.00")
    refused(engine, "UPDATE evaluations SET calculated_total = 99 WHERE id = :id", "cannot be changed", id=evaluation)
    refused(engine, "DELETE FROM evaluations WHERE id = :id", "cannot be deleted", id=evaluation)


def test_criterion_score_above_its_maximum_is_refused(engine: Engine, world: dict[str, Any]) -> None:
    evaluation = add_evaluation(engine, world, add_job(engine, world), "openai", "80.00")
    refused(engine, "INSERT INTO criterion_scores (evaluation_id, criterion_id, score, max_score, feedback) "
                    "VALUES (:evaluation, :criterion, 60.5, 60, 'Too high')",
            "ck_criterion_scores_score_in_range", evaluation=evaluation, criterion=world["rubric"]["criteria"][0])


def test_final_result_is_exact_written_once_and_never_changed(engine: Engine, world: dict[str, Any]) -> None:
    verification = add_verification(engine, world, "80.00", "85.00")
    insert = ("INSERT INTO final_results (submission_id, source, final_score, aggregation_method, "
              "verification_result_id, finalized_at) "
              "VALUES (:submission, 'auto', :score, 'mean_of_two_v1', :verification, now())")
    run(engine, insert, submission=world["submission"], score=Decimal("82.5"), verification=verification)
    stored = run(engine, "SELECT final_score FROM final_results").scalar()
    assert stored == Decimal("82.500") and isinstance(stored, Decimal)
    refused(engine, insert, "eligible verification with this score",
            submission=world["submission"], score=Decimal("90"), verification=verification)
    refused(engine, insert, "uq_final_results_submission_id",
            submission=world["submission"], score=Decimal("82.5"), verification=verification)
    refused(engine, "UPDATE final_results SET final_score = 90", "append-only")
    refused(engine, "DELETE FROM final_results", "append-only")


def test_human_review_scores_and_finalized_reviews_are_protected(engine: Engine, world: dict[str, Any]) -> None:
    review = uuid.uuid4()
    run(engine, "INSERT INTO manual_reviews (id, submission_id) VALUES (:id, :submission)",
        id=review, submission=world["submission"])
    refused(engine, "INSERT INTO manual_review_scores (manual_review_id, criterion_id, score) "
                    "VALUES (:review, :criterion, 60.5)",
            "above the maximum", review=review, criterion=world["rubric"]["criteria"][0])
    run(engine, "UPDATE manual_reviews SET status = 'finalized', reviewer_id = :user, final_score = 70, "
                "finalized_at = now(), justification = repeat('Reason. ', 5) WHERE id = :id",
        id=review, user=world["user"])
    refused(engine, "UPDATE manual_reviews SET final_score = 90 WHERE id = :id", "cannot be changed", id=review)
    refused(engine, "DELETE FROM manual_reviews WHERE id = :id", "cannot be deleted", id=review)


# ---------------------------------------------------------------- migration runner

def test_runner_skips_applied_migrations_and_refuses_edited_ones(engine: Engine) -> None:
    assert apply_migrations(engine) == []
    first = load_migrations()[0]
    with pytest.raises(MigrationError, match="was changed after it was applied"):
        apply_migrations(engine, [Migration(first.version, first.sql + "\n-- edited later\n")])
