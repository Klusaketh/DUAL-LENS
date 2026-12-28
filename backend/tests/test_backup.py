"""Backup, restore test and restore, on SQLite and on PostgreSQL. A backup that was never restored is only a hope."""

import json
import os
import uuid
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.backup import service, tables
from app.backup.container import BackupError
from app.config import get_settings
from app.database.migrate import apply_migrations, load_migrations
from app.database.session import configure_database, get_database, read_session
from app.demo.documents import make_pdf
from app.models import AuditLog
from app.models.enums import UserRole
from app.services import audit_service
from tests import postgres
from tests.helpers import REPORT_PAGES, World, error_code, ok

API = "/api/v1"


@pytest.fixture
def empty_database_url(tmp_path: Path) -> Iterator[Callable[[], str]]:
    """Addresses of new, empty databases of the same kind as the one in use."""
    admin_url = postgres.admin_url()
    names: list[str] = []

    def make() -> str:
        name = postgres.TEST_PREFIX + uuid.uuid4().hex[:12]
        if admin_url is None:
            return f"sqlite:///{(tmp_path / 'other' / (name + '.db')).as_posix()}"
        with create_engine(admin_url, isolation_level="AUTOCOMMIT").connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        names.append(name)
        return make_url(admin_url).set(database=name).render_as_string(hide_password=False)

    yield make
    for name in names:
        with create_engine(admin_url, isolation_level="AUTOCOMMIT").connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))


@pytest.fixture(autouse=True)
def as_the_owner(empty_database: None) -> None:
    """The command runs with the login of the owner, like the migrations."""
    if not get_database().is_sqlite:
        get_settings().migration_database_url = postgres.owner_engine().url.render_as_string(hide_password=False)


def finished_event(world: World) -> tuple[str, str]:
    """A released hackathon with an automatic result, plus a draft with one removed file."""
    submission_id = world.evaluated("Smart Campus Energy Monitor")
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    ok(world.client.post(f"{API}/hackathons/{hackathon_id}/release-results", headers=world.organizer))
    draft = world.draft(world.open_hackathon(), "Draft", world.add_user(UserRole.STUDENT, "second@test.example"))
    return submission_id, draft


def restore_test_target(empty_database_url: Callable[[], str]) -> str:
    return "" if get_database().is_sqlite else empty_database_url()


def test_a_copy_is_made_tested_and_shown(world: World, tmp_path: Path, empty_database_url: Callable[[], str]) -> None:
    finished_event(world)
    said: list[str] = []
    target = restore_test_target(empty_database_url)
    file = service.create(tmp_path / "copies", said.append)
    assert service.verify(file, target, said.append)
    service.record_success(file, seconds=1.23)
    shown = ok(world.client.get(f"{API}/security/overview", headers=world.admin))["backup"]
    assert shown["documents"] == 1 and shown["made_at"]
    assert (shown["missing_documents"], shown["test_seconds"]) == (0, 1.2)
    assert "Restored and checked" in said[-1]
    if target:  # the test copy with its personal data is gone
        with create_engine(target).connect() as connection:
            assert tables.is_completely_empty(connection)
    assert [path.name for path in (tmp_path / "copies").iterdir()] == [file.name]
    if os.name != "nt":
        assert file.stat().st_mode & 0o077 == 0  # nobody else on this computer can read it


def rules_of(url: str) -> dict[str, list]:
    """Everything that protects the data of a PostgreSQL database."""
    queries = {
        "triggers": "SELECT tgrelid::regclass::text, tgname, tgenabled FROM pg_trigger WHERE NOT tgisinternal",
        "constraints": "SELECT conname, pg_get_constraintdef(oid), convalidated, condeferrable, condeferred FROM pg_constraint "
                       "WHERE connamespace = 'public'::regnamespace",
        "policies": "SELECT tablename, policyname, roles::text, cmd, qual, with_check, permissive FROM pg_policies "
                    "WHERE policyname <> 'demo_login'",
        "rights": "SELECT table_name, column_name, grantee, privilege_type FROM information_schema.role_column_grants "
                  "WHERE grantee IN ('dual_lens_app', 'dual_lens_worker')",
        "row security": "SELECT relname FROM pg_class WHERE relrowsecurity AND relnamespace = 'public'::regnamespace",
    }
    with create_engine(url).connect() as connection:
        return {name: sorted(map(tuple, connection.execute(text(query)))) for name, query in queries.items()}


def use_restored(url: str, folder: Path) -> None:
    """The server now runs with the restored database, with its limited login on PostgreSQL."""
    limited = make_url(url)
    if not url.startswith("sqlite"):
        limited = limited.set(username=postgres.LOGIN, password=postgres.LOGIN_PASSWORD)
    get_settings().upload_dir = folder
    configure_database(limited.render_as_string(hide_password=False))


def test_a_restored_server_goes_on_where_the_copy_was_made(
    world: World, tmp_path: Path, empty_database_url: Callable[[], str]
) -> None:
    submission_id, _ = finished_event(world)
    file_id = world.submission(submission_id)["files"][0]["id"]
    path = f"{API}/submissions/{submission_id}/files/{file_id}/download"
    original = world.client.get(path, headers=world.student).content
    before = service.source_url()
    copy = service.create(tmp_path / "copies", lambda _: None)

    settings, url = get_settings(), empty_database_url()
    settings.database_url, settings.migration_database_url, settings.upload_dir = url, "", tmp_path / "new"
    service.restore(copy, lambda _: None)
    use_restored(url, tmp_path / "new")

    assert error_code(world.client.get(path, headers=world.student), 401) == "UNAUTHENTICATED"  # old logins have ended
    from app.security.auth import create_access_token
    from app.security import sessions
    from app.models import User

    with read_session() as db:
        people = {user.email: user for user in db.query(User).all()}
    for name in ("student", "admin"):
        user = people[f"{name}@test.example"]
        setattr(world, name, {"Authorization": f"Bearer {create_access_token(user.id, sessions.start(user))}"})
    assert world.client.get(path, headers=world.student).content == original
    result = ok(world.client.get(f"{API}/reports/submissions/{submission_id}", headers=world.student))
    assert result["final_score_display"] == "83.50"
    assert ok(world.client.get(f"{API}/audit-logs/verify", headers=world.admin))["ok"]
    with read_session() as db:
        assert db.query(AuditLog).filter_by(action="BACKUP_RESTORED").count() == 1

    engine = create_engine(url)
    with engine.begin() as connection, pytest.raises(DBAPIError, match="append-only"):
        connection.execute(text("UPDATE final_results SET final_score = 99"))
    engine.dispose()
    if not url.startswith("sqlite"):
        assert rules_of(url) == rules_of(before)


def test_a_restore_never_overwrites_anything(world: World, tmp_path: Path, empty_database_url: Callable[[], str]) -> None:
    finished_event(world)
    copy = service.create(tmp_path / "copies", lambda _: None)
    with pytest.raises(BackupError, match="not empty|already a database"):
        service.restore(copy)
    settings = get_settings()
    settings.database_url, settings.migration_database_url = empty_database_url(), ""
    stranger = settings.upload_dir / "something-else.pdf"
    stranger.write_bytes(b"important")
    with pytest.raises(BackupError, match="other documents"):
        service.restore(copy)
    assert stranger.read_bytes() == b"important"


def test_a_restore_that_failed_in_the_middle_can_run_again(
    world: World, tmp_path: Path, empty_database_url: Callable[[], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    finished_event(world)
    copy = service.create(tmp_path / "copies", lambda _: None)
    settings = get_settings()
    settings.database_url, settings.migration_database_url = empty_database_url(), ""
    settings.upload_dir = tmp_path / "new"
    with monkeypatch.context() as outage:
        outage.setattr(tables, "write_sqlite_file", lambda *_: (_ for _ in ()).throw(BackupError("stopped")))
        outage.setattr(tables, "load_postgres", lambda *_, **__: (_ for _ in ()).throw(BackupError("stopped")))
        with pytest.raises(BackupError, match="stopped"):
            service.restore(copy)
    service.restore(copy, lambda _: None)


# --- Damaged files ---------------------------------------------------------------------------


def changed(source: Path, target: Path, change: Callable[[str, bytes], bytes | None], extra: str = "") -> Path:
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            content = change(name, old.read(name))
            if content is not None:
                new.writestr(name, content)
        if extra:
            new.writestr(extra, b"added")
    return target


def test_a_changed_or_incomplete_copy_is_refused(world: World, tmp_path: Path) -> None:
    finished_event(world)
    copy = service.create(tmp_path / "copies", lambda _: None)
    target = tmp_path / "bad.zip"

    def bad_path(name: str, content: bytes) -> bytes:
        if name != "manifest.json":
            return content
        data = json.loads(content)
        data["documents"] = {"../../outside.pdf": "0" * 64}
        return json.dumps(data).encode()

    def bad_table(name: str, content: bytes) -> bytes:
        if name != "manifest.json":
            return content
        data = json.loads(content)
        data["rows"]['users"; DROP TABLE users; --'] = 0
        return json.dumps(data).encode()

    cases = {
        "was changed": lambda: changed(copy, target, lambda name, content: content + b"x" if name.startswith("files/") else content),
        "Parts of the backup": lambda: changed(copy, target, lambda name, content: None if name.startswith("files/") else content),
        "something was added": lambda: changed(copy, target, lambda _, content: content, extra="files/new.pdf"),
        "was not finished": lambda: changed(copy, target, lambda name, content: None if name == "manifest.json" else content),
        "impossible path": lambda: changed(copy, target, bad_path),
        "impossible name": lambda: changed(copy, target, bad_table),
        "not a backup file": lambda: target.write_bytes(b"not a zip file") and target,
    }
    for message, make in cases.items():
        with pytest.raises(BackupError, match=message):
            service.verify(make(), say=lambda _: None)


def test_a_changed_audit_log_in_the_copy_is_noticed(world: World, tmp_path: Path, empty_database_url: Callable[[], str]) -> None:
    """Somebody changed an entry before the copy was made: the copy fits its own list, but the hash chain does not."""
    finished_event(world)
    with postgres.owner_session() as db:
        on_table = "" if get_database().is_sqlite else " ON audit_logs"
        db.execute(text(f"DROP TRIGGER trg_audit_logs_no_update{on_table}"))
        db.execute(text("UPDATE audit_logs SET action = 'NOTHING_HAPPENED' WHERE sequence_no = 3"))
        db.commit()
    copy = service.create(tmp_path / "copies", lambda _: None)
    with pytest.raises(BackupError, match="audit log in the backup is not intact"):
        service.verify(copy, restore_test_target(empty_database_url), lambda _: None)


# --- Documents -------------------------------------------------------------------------------


def test_removed_files_are_not_in_the_copy_and_missing_ones_are_named(world: World, tmp_path: Path) -> None:
    submission_id = world.draft(world.open_hackathon(), "Files")
    files = [ok(world.upload(submission_id, make_pdf(title, REPORT_PAGES)), 201)["id"] for title in ("One", "Two", "Three")]
    ok(world.client.delete(f"{API}/submissions/{submission_id}/files/{files[0]}", headers=world.student), 204)
    next(get_settings().upload_dir.rglob(f"{files[1]}.pdf")).unlink()
    said: list[str] = []
    copy = service.create(tmp_path / "copies", said.append)
    with zipfile.ZipFile(copy) as container:
        documents = [name for name in container.namelist() if name.startswith("files/")]
    assert len(documents) == 1 and files[2] in documents[0]
    assert len(said) == 2 and files[1] in said[0]


def test_nothing_is_left_of_a_copy_that_failed(world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_write_documents", lambda *_: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        service.create(tmp_path / "copies")
    assert not list((tmp_path / "copies").iterdir())


def test_old_copies_are_named(tmp_path: Path) -> None:
    old, new = tmp_path / "dual-lens-backup-20260101-100000.zip", tmp_path / "dual-lens-backup-20261227-100000.zip"
    for file in (old, new):
        file.write_bytes(b"")
    os.utime(old, (0, 0))
    assert service.old_copies(tmp_path) == [old]


# --- PostgreSQL only -------------------------------------------------------------------------


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="PostgreSQL tests need TEST_DATABASE_URL")
def test_a_copy_of_an_older_version_gets_the_new_tables(tmp_path: Path, empty_database_url: Callable[[], str]) -> None:
    old_url, new_url = empty_database_url(), empty_database_url()
    engine: Engine = create_engine(old_url)
    older = [migration for migration in load_migrations() if migration.version <= "20261227092000_database_roles"]
    apply_migrations(engine, older)
    with Session(engine) as db:
        audit_service.record(db, "FIRST_ENTRY", "system", audit_service.NOBODY)
        db.commit()
    engine.dispose()
    settings = get_settings()
    settings.database_url, settings.migration_database_url = old_url, ""
    copy = service.create(tmp_path / "copies", lambda _: None)
    exact_url = empty_database_url()
    settings.database_url = exact_url
    service.restore(copy, lambda _: None, upgrade=False)  # the way back to the older program
    with create_engine(exact_url).connect() as connection:
        assert set(connection.scalars(text("SELECT version FROM schema_migrations"))) == {item.version for item in older}
        assert connection.scalar(text("SELECT count(*) FROM audit_logs")) == 1

    settings.database_url = new_url
    service.restore(copy, lambda _: None)
    with create_engine(new_url).connect() as connection:
        versions = connection.scalars(text("SELECT version FROM schema_migrations")).all()
        assert set(versions) == {migration.version for migration in load_migrations()}
        assert connection.scalar(text("SELECT count(*) FROM worker_status")) == 0
        assert connection.scalar(text("SELECT count(*) FROM audit_logs")) == 2


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="PostgreSQL tests need TEST_DATABASE_URL")
def test_without_a_test_database_nothing_is_confirmed(world: World, tmp_path: Path) -> None:
    said: list[str] = []
    copy = service.create(tmp_path / "copies", said.append)
    assert not service.verify(copy, "", said.append)
    assert "The restore was not tested" in said[-1]
    with pytest.raises(BackupError, match="not empty"):
        service.verify(copy, service.source_url(), said.append)  # never the real database
