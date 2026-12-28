"""The way of an uploaded file: name and type, the separate reading process, storage and deletion.

All "attacks" are harmless: the reading process gets a function that tries something it must not do.
"""

import io
import logging
import os
import socket
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select, text

from app import retention
from app.config import get_settings
from app.database.session import read_session, write_session
from app.demo.documents import MAKERS, make_docx, make_pdf
from app.files import intake, isolation, policy
from app.files.reader import Reading
from app.models import AuditLog, DocumentSegment, EvaluationJob, SubmissionFile
from app.services import file_storage, malware_scanner
from app.utils.errors import FileRejectedError, ServiceUnavailableError
from tests.fake_providers import install
from tests.helpers import REPORT_PAGES, World, error_code, idempotency, ok
from tests.postgres import owner_session

API = "/api/v1"
PDF_BYTES = make_pdf("Title", REPORT_PAGES)
DOCX_BYTES = make_docx("Title", REPORT_PAGES)
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


# --- Name, type of the browser and first bytes -----------------------------------------------


@pytest.mark.parametrize(("name", "declared", "content", "extension"), [
    ("report.pdf", "application/pdf", PDF_BYTES, "pdf"),
    ("REPORT.PDF", None, PDF_BYTES, "pdf"),
    ("report.docx", WORD, DOCX_BYTES, "docx"),
    ("report.docx", "application/octet-stream", DOCX_BYTES, "docx"),
    ("report.docx", "application/zip", DOCX_BYTES, "docx"),
    ("report.docx", "application/wps-office.docx", DOCX_BYTES, "docx"),  # another office program
])
def test_accepted_names_and_types(name: str, declared: str | None, content: bytes, extension: str) -> None:
    assert policy.check(name, declared, content).extension == extension


@pytest.mark.parametrize(("name", "declared", "content", "reason"), [
    ("notes.txt", "text/plain", b"plain text", "UNSUPPORTED_TYPE"),
    ("project.zip", "application/zip", DOCX_BYTES, "UNSUPPORTED_TYPE"),
    ("report.docm", None, DOCX_BYTES, "UNSUPPORTED_TYPE"),
    ("report.pdf.exe", None, PDF_BYTES, "UNSUPPORTED_TYPE"),
    ("pdf", None, PDF_BYTES, "UNSUPPORTED_TYPE"),
    (None, None, PDF_BYTES, "UNSUPPORTED_TYPE"),
    ("report.pdf", "application/pdf", b"", "EMPTY_FILE"),
    ("report.pdf", "application/pdf", b"MZ\x90\x00 a program", "TYPE_MISMATCH"),
    ("report.docx", WORD, PDF_BYTES, "TYPE_MISMATCH"),
    ("report.pdf", "text/html", PDF_BYTES, "TYPE_MISMATCH"),
    ("report.docx", "application/pdf", DOCX_BYTES, "TYPE_MISMATCH"),
    ("report.docx", "application/vnd.ms-word.document.macroEnabled.12", DOCX_BYTES, "TYPE_MISMATCH"),
])
def test_refused_names_and_types(name: str | None, declared: str | None, content: bytes, reason: str) -> None:
    with pytest.raises(FileRejectedError) as error:
        policy.check(name, declared, content)
    assert error.value.details == {"reason": reason}


# --- The separate reading process ------------------------------------------------------------


def with_reader(monkeypatch: pytest.MonkeyPatch, code: str, seconds: int = 20) -> None:
    """The next PDF is "read" by the given function body, inside the real process with all its limits."""
    body = "\n".join("    " + line for line in code.strip().splitlines())
    start = isolation.START.replace("from app.files.reader import main; main()", "") + (
        "\nfrom app.files import reader\nfrom app.files.reader import Reading, Segment"
        f"\ndef read(content):\n{body}\nreader.READERS['pdf'] = read\nreader.main()"
    )
    monkeypatch.setattr(isolation, "START", start)
    settings = get_settings().model_copy(update={"reader_seconds": seconds})
    monkeypatch.setattr(isolation, "get_settings", lambda: settings)


@pytest.mark.parametrize("extension", ["pdf", "docx", "pptx"])
def test_documents_are_read_in_their_own_process(extension: str) -> None:
    reading = isolation.read_document(MAKERS[extension]("Title", REPORT_PAGES), extension)
    assert reading.status == "extracted" and reading.reason is None
    text = " ".join(segment.text for segment in reading.segments)
    assert REPORT_PAGES[4] in text.replace("\n", " ")


def test_the_reading_process_knows_no_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "not-for-the-reader")
    with_reader(monkeypatch, """
import os
return Reading("extracted", 1, [Segment("page", 1, " ".join(sorted(os.environ)) + " " + str(os.getpid()))])
""")
    *names, process_id = isolation.read_document(PDF_BYTES, "pdf").segments[0].text.split()
    assert int(process_id) != os.getpid()
    allowed = set(isolation.PASSED_ON) | {"LC_CTYPE", "OMP_NUM_THREADS"}  # Python and the PDF library set these
    assert set(names) <= allowed, set(names) - allowed


@pytest.mark.parametrize("code", [
    "import socket; socket.create_connection(('127.0.0.1', PORT))",
    "import subprocess; subprocess.run(['echo', 'hello'])",
    "import os; os.system('echo hello')",
    "import os; os.remove(TARGET)",
    "open(TARGET, 'w').write('changed')",
    "import os; os.open(TARGET, os.O_WRONLY)",
])
def test_the_reading_process_can_only_read(code: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "file.txt"
    target.write_text("original")
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.settimeout(0.2)
        with_reader(monkeypatch, code.replace("PORT", str(server.getsockname()[1])).replace("TARGET", repr(str(target))))
        reading = isolation.read_document(PDF_BYTES, "pdf")
        with pytest.raises(TimeoutError):
            server.accept()
    assert (reading.status, reading.reason) == ("failed", "UNSAFE_CONTENT")
    assert target.read_text() == "original"


def test_a_document_that_needs_too_much_time_or_memory_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    with_reader(monkeypatch, "import time; time.sleep(60)", seconds=1)
    started = time.monotonic()
    assert isolation.read_document(PDF_BYTES, "pdf").reason == "TOO_COMPLEX"
    assert time.monotonic() - started < 10


@pytest.mark.skipif(os.name == "nt", reason="Windows has no memory limit for a process")
def test_a_document_that_needs_too_much_memory_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    with_reader(monkeypatch, "return len(bytearray(3 * 1024 ** 3))")
    reading = isolation.read_document(PDF_BYTES, "pdf")
    assert (reading.status, reading.reason) == ("failed", "TOO_COMPLEX")


@pytest.mark.parametrize("code", ["import os; os._exit(3)", "import os; os.abort()", "print('no JSON'); import os; os._exit(0)"])
def test_a_crash_of_the_reading_process_stays_there(code: str, monkeypatch: pytest.MonkeyPatch) -> None:
    with_reader(monkeypatch, code)
    assert isolation.read_document(PDF_BYTES, "pdf").reason == "TOO_COMPLEX"


def test_the_log_says_only_the_kind_of_an_error(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    with_reader(monkeypatch, "raise ValueError('text from the document')")
    with caplog.at_level(logging.WARNING):
        reading = isolation.read_document(PDF_BYTES, "pdf")
    assert reading.status == "failed" and "text from the document" not in str(reading)
    assert "ValueError" in caplog.text and "text from the document" not in caplog.text


def test_only_a_few_documents_are_read_at_the_same_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(isolation, "WAIT_SECONDS", 0.05)
    monkeypatch.setattr(isolation, "_places", threading.BoundedSemaphore(1))
    with isolation._places, pytest.raises(ServiceUnavailableError, match="busy"):
        isolation.read_document(PDF_BYTES, "pdf")
    assert isolation.read_document(PDF_BYTES, "pdf").status == "extracted"  # the place is free again


def test_the_api_answers_while_a_slow_document_is_read(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Slow")
    with_reader(monkeypatch, "import time; time.sleep(60)", seconds=3)
    answers = []
    upload = threading.Thread(target=lambda: answers.append(world.upload(submission_id, PDF_BYTES)))
    upload.start()
    time.sleep(0.5)
    for _ in range(5):
        started = time.monotonic()
        ok(world.client.get(f"{API}/submissions/{submission_id}", headers=world.student))
        assert time.monotonic() - started < 1.5
    assert upload.is_alive()
    upload.join(timeout=20)
    assert error_code(answers[0], 400) == "FILE_REJECTED"
    assert world.submission(submission_id)["files"] == []


# --- What an upload leaves behind ------------------------------------------------------------


def stored_files() -> list[Path]:
    return [path for path in Path(get_settings().upload_dir).rglob("*") if path.is_file()]


def audit_entries(action: str) -> list[AuditLog]:
    with read_session() as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.sequence_no)))


def test_a_refused_upload_leaves_only_an_audit_entry(world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "temporary"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    submission_id = world.draft(world.open_hackathon(), "Refused")
    large = b"%PDF-" + b"0" * (3 * 1024 * 1024)  # larger than what the web framework keeps in memory
    for content, name in ((large, "Ravi Kumar.pdf"), (b"MZ program", "Ravi Kumar.pdf"), (b"text", "Ravi Kumar.txt")):
        assert error_code(world.upload(submission_id, content, name), 400) == "FILE_REJECTED"
    assert not stored_files() and not list(folder.iterdir())
    assert world.submission(submission_id)["files"] == []
    entries = audit_entries("UPLOAD_REFUSED")
    assert [entry.details for entry in entries] == [
        {"reason": "CORRUPT_FILE"}, {"reason": "TYPE_MISMATCH"}, {"reason": "UNSUPPORTED_TYPE"}]
    assert {(entry.outcome, str(entry.entity_id)) for entry in entries} == {("refused", submission_id)}


def test_a_file_that_the_virus_check_finds_is_never_opened(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def infected(_content: bytes) -> str:
        raise policy.refuse("MALWARE", "The virus check found a problem in this file, so it was not saved.")

    monkeypatch.setattr(intake.malware_scanner, "check", infected)
    monkeypatch.setattr(isolation, "read_document", lambda *_: pytest.fail("the file was opened"))
    submission_id = world.draft(world.open_hackathon(), "Infected")
    assert error_code(world.upload(submission_id, PDF_BYTES), 400) == "FILE_REJECTED"
    assert [entry.details for entry in audit_entries("UPLOAD_REFUSED")] == [{"reason": "MALWARE"}]
    assert not stored_files()


def test_an_upload_stays_refused_when_the_audit_log_cannot_be_written(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Audit")
    monkeypatch.setattr("app.services.audit_service.record_now", lambda *_, **__: (_ for _ in ()).throw(OSError("full")))
    assert error_code(world.upload(submission_id, b"text", "notes.txt"), 400) == "FILE_REJECTED"


# --- Files that are removed ------------------------------------------------------------------


def remove(world: World, submission_id: str, file_id: str) -> None:
    ok(world.client.delete(f"{API}/submissions/{submission_id}/files/{file_id}", headers=world.student), 204)


def test_a_removed_file_is_really_deleted(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Removed")
    file = ok(world.upload(submission_id, PDF_BYTES, "first idea.pdf"), 201)
    assert len(stored_files()) == 1
    remove(world, submission_id, file["id"])
    assert not stored_files()
    with read_session() as db:
        row = db.get_one(SubmissionFile, uuid.UUID(file["id"]))
        assert (row.is_active, row.purged_at is not None, len(row.sha256)) == (False, True, 64)
        texts = db.scalars(select(DocumentSegment.content).where(DocumentSegment.file_id == row.id)).all()
        assert len(texts) == 5 and set(texts) == {""}
    history = ok(world.client.get(f"{API}/submissions/{submission_id}/history", headers=world.student))
    assert ("FILE_REMOVED", "first idea.pdf") in [(entry["action"], entry["detail"]) for entry in history]


def test_the_database_lets_no_removed_file_come_back(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Come back")
    file_id = ok(world.upload(submission_id, PDF_BYTES), 201)["id"]
    kept = ok(world.upload(submission_id, PDF_BYTES), 201)["id"]
    remove(world, submission_id, file_id)
    file_key, kept_key = uuid.UUID(file_id).hex, uuid.UUID(kept).hex
    for statement, message in (
        (f"UPDATE submission_files SET is_active = true WHERE id = '{file_key}'", "cannot come back"),
        (f"UPDATE document_segments SET content = 'new' WHERE file_id = '{file_key}'", "cannot be changed"),
        (f"UPDATE document_segments SET content = '' WHERE file_id = '{kept_key}'", "cannot be changed"),
        (f"UPDATE submission_files SET purged_at = created_at WHERE id = '{kept_key}'", "cannot be changed"),
    ):
        with owner_session() as db, pytest.raises(Exception, match=message):
            db.execute(text(statement))


def test_storage_does_not_grow_with_removed_files(world: World) -> None:
    """At most 5 files with 15 MB for one project, however often a team changes its mind."""
    submission_id = world.draft(world.open_hackathon(), "Many")
    for _ in range(5):
        ok(world.upload(submission_id, PDF_BYTES), 201)
    for _ in range(4):
        remove(world, submission_id, world.submission(submission_id)["files"][0]["id"])
        ok(world.upload(submission_id, PDF_BYTES), 201)
    assert error_code(world.upload(submission_id, PDF_BYTES), 409) == "INVALID_STATE"
    assert len(stored_files()) == 5


def test_a_removed_file_that_could_not_be_deleted_is_deleted_later(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Later")
    file_id = ok(world.upload(submission_id, PDF_BYTES), 201)["id"]
    with monkeypatch.context() as outage:
        outage.setattr(Path, "unlink", lambda *_, **__: (_ for _ in ()).throw(PermissionError("in use")))
        remove(world, submission_id, file_id)
    assert world.submission(submission_id)["files"] == [] and len(stored_files()) == 1
    with write_session() as db:
        waiting = retention.removed_files(db)
        assert [str(file.id) for file in waiting] == [file_id]
        retention.purge(db, waiting)
        assert retention.removed_files(db) == []
    assert not stored_files()


# --- Several things at the same moment -------------------------------------------------------


def test_files_that_arrive_at_the_same_moment_respect_the_limit(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Same moment")
    for number in range(3):
        ok(world.upload(submission_id, PDF_BYTES, f"{number}.pdf"), 201)
    everybody, original = threading.Barrier(5), intake.check

    def read_and_wait(*args: Any) -> intake.CheckedFile:
        checked = original(*args)
        everybody.wait(60)  # five files are ready at once, but only two places are left
        return checked

    monkeypatch.setattr(intake, "check", read_and_wait)
    with ThreadPoolExecutor(5) as pool:
        answers = list(pool.map(lambda _: world.upload(submission_id, PDF_BYTES, "same name.pdf"), range(5)))
    assert sorted(answer.status_code for answer in answers) == [201, 201, 409, 409, 409]
    files = world.submission(submission_id)["files"]
    assert len(files) == len(stored_files()) == get_settings().max_files_per_submission
    assert len({file["original_filename"] for file in files}) == 5  # the second one gets a number


def test_no_file_slips_into_a_project_that_was_handed_in_meanwhile(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Handed in")
    ok(world.upload(submission_id, PDF_BYTES), 201)
    original = intake.check

    def hand_in_while_reading(*args: Any) -> intake.CheckedFile:
        checked = original(*args)
        ok(world.submit(submission_id))
        return checked

    monkeypatch.setattr(intake, "check", hand_in_while_reading)
    assert error_code(world.upload(submission_id, PDF_BYTES, "late.pdf"), 409) == "INVALID_STATE"
    assert len(world.submission(submission_id)["files"]) == len(stored_files()) == 1


# --- The virus check was switched on after the upload ----------------------------------------


def scanner(monkeypatch: pytest.MonkeyPatch, answer: str | None) -> list[bytes]:
    """The check is required now. `answer` is what the scanner says, None when it does not answer. No real scanner runs."""
    asked: list[bytes] = []

    def ask(content: bytes) -> str:
        asked.append(content)
        if answer is None:
            raise ConnectionRefusedError
        return answer

    get_settings().malware_scan = "clamav"
    monkeypatch.setattr(malware_scanner, "_ask_clamav", ask)
    return asked


def closed_project(world: World) -> str:
    hackathon_id = world.open_hackathon()
    submission_id = world.submitted(hackathon_id, "Smart Campus Energy Monitor")
    ok(world.set_status(hackathon_id, "closed"))
    return submission_id


def test_an_old_file_is_checked_before_its_evaluation(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = closed_project(world)
    asked = scanner(monkeypatch, "stream: OK")
    ok(world.evaluate(submission_id), 202)
    assert world.submission(submission_id)["status"] == "auto_finalized"
    assert asked == [stored_files()[0].read_bytes()]


def test_a_file_that_was_checked_at_the_upload_is_not_checked_again(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = scanner(monkeypatch, "stream: OK")
    submission_id = closed_project(world)
    asked.clear()
    ok(world.evaluate(submission_id), 202)
    assert world.submission(submission_id)["files"][0]["malware_scan"] == "clean" and asked == []


def test_without_an_answer_of_the_scanner_no_evaluation_starts(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = closed_project(world)
    hackathon = f"{API}/hackathons/{world.submission(submission_id)['hackathon_id']}"
    scanner(monkeypatch, None)
    assert error_code(world.evaluate(submission_id), 503) == "SERVICE_UNAVAILABLE"
    assert error_code(world.client.post(f"{hackathon}/evaluate", json={}, headers={**world.organizer, **idempotency()}), 503)
    file_id = world.submission(submission_id)["files"][0]["id"]
    download = f"{API}/submissions/{submission_id}/files/{file_id}/download"
    assert error_code(world.client.get(download, headers=world.organizer), 503) == "SERVICE_UNAVAILABLE"
    assert world.submission(submission_id)["status"] == "awaiting_evaluations"
    with read_session() as db:
        assert db.scalars(select(EvaluationJob)).all() == []
    scanner(monkeypatch, "stream: OK")  # it answers again, and nothing has to be repaired
    ok(world.client.post(f"{hackathon}/evaluate", json={}, headers={**world.organizer, **idempotency()}), 202)
    assert world.submission(submission_id)["status"] == "auto_finalized"


def test_a_held_file_reaches_no_evaluator_and_nobody_can_open_it(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_MODE", "real")
    get_settings.cache_clear()
    servers = install(monkeypatch)
    submission_id = closed_project(world)
    scanner(monkeypatch, "stream: Harmless-Test-Signature FOUND")
    ok(world.evaluate(submission_id), 202)

    assert [server.requests for server in servers] == [[], []]
    result = world.verification(submission_id)
    assert (result["decision"], result["final_result"]) == ("manual_review_required", None)
    assert result["reasons"] == ["EVALUATION_A_MISSING", "EVALUATION_B_MISSING", "FILE_HELD"]
    file_id = world.submission(submission_id)["files"][0]["id"]
    download = f"{API}/submissions/{submission_id}/files/{file_id}/download"
    for person in (world.organizer, world.admin, world.student):
        answer = world.client.get(download, headers=person)
        assert error_code(answer, 409) == "INVALID_STATE" and answer.json()["error"]["details"] == {"reason": "FILE_HELD"}
    assert audit_entries("FILE_DOWNLOADED") == [] and len(audit_entries("FILE_HELD")) == 1
    # The judge reads only the text, which was read in a closed process, and the hackathon can be finished.
    assert "timetable check" in world.client.get(download, headers=world.evaluator).text
    assert ok(world.finalize(world.pending_review()["review_id"]))["final_score"] == "80.500"


# --- When the storage or the database fails --------------------------------------------------


def test_a_full_disk_leaves_no_row_and_no_file(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Full disk")

    def half_written(path: Path, content: bytes) -> int:
        with path.open("wb") as target:
            target.write(content[:100])
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as outage:
        outage.setattr(Path, "write_bytes", half_written)
        assert error_code(world.upload(submission_id, PDF_BYTES), 503) == "SERVICE_UNAVAILABLE"
    assert world.submission(submission_id)["files"] == [] and not stored_files()
    ok(world.upload(submission_id, PDF_BYTES), 201)  # works again afterwards


def test_a_database_error_after_saving_removes_the_stored_file(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    submission_id = world.draft(world.open_hackathon(), "Database")
    monkeypatch.setattr("app.services.submission_service._audit", lambda *_, **__: (_ for _ in ()).throw(RuntimeError("x")))
    assert error_code(world.upload(submission_id, PDF_BYTES), 500) == "INTERNAL_ERROR"
    assert not stored_files() and world.submission(submission_id)["files"] == []


@pytest.mark.parametrize("problem", ["timeout", "refused"])
def test_an_outage_of_the_hosted_storage_is_a_clear_answer(
    problem: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    settings = get_settings().model_copy(update={
        "auth_mode": "supabase", "storage_mode": "supabase", "supabase_url": "https://example.invalid",
        "supabase_service_key": SecretStr("sb_secret_test"),
    })

    def request(method: str, url: str, **_: object) -> httpx.Response:
        if problem == "timeout":
            raise httpx.ReadTimeout("no answer from https://example.invalid", request=httpx.Request(method, url))
        return httpx.Response(503, request=httpx.Request(method, url))

    monkeypatch.setattr(file_storage, "get_settings", lambda: settings)
    monkeypatch.setattr(httpx, "request", request)
    for action in (lambda: file_storage.save("a", b"x"), lambda: file_storage.read("a", ""), lambda: file_storage.delete("a")):
        with pytest.raises(ServiceUnavailableError):
            action()
    assert "example.invalid" not in caplog.text and "sb_secret_test" not in caplog.text


def test_a_changed_or_missing_document_is_never_handed_out(world: World) -> None:
    submission_id = world.draft(world.open_hackathon(), "Changed")
    file_id = ok(world.upload(submission_id, PDF_BYTES, "Prüfung & Test.pdf"), 201)["id"]
    path = f"{API}/submissions/{submission_id}/files/{file_id}/download"
    response = world.client.get(path, headers=world.student)
    assert response.content == PDF_BYTES and response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("attachment; ")
    assert response.headers["cache-control"] == "no-store"
    stored = stored_files()[0]
    stored.write_bytes(PDF_BYTES + b"changed")
    assert error_code(world.client.get(path, headers=world.student), 503) == "SERVICE_UNAVAILABLE"
    stored.unlink()
    assert error_code(world.client.get(path, headers=world.student), 503) == "SERVICE_UNAVAILABLE"


def test_the_order_of_the_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    """The virus check comes before any program that looks inside, and a wrong type never gets that far."""
    steps = []
    monkeypatch.setattr(intake.malware_scanner, "check", lambda _: steps.append("virus check") or "clean")
    monkeypatch.setattr(isolation, "read_document", lambda *_: steps.append("reading") or Reading("empty"))
    assert intake.check("a.pdf", None, io.BytesIO(PDF_BYTES)).malware_scan == "clean"
    assert steps == ["virus check", "reading"]
    steps.clear()
    with pytest.raises(FileRejectedError):
        intake.check("a.exe", None, io.BytesIO(PDF_BYTES))
    assert steps == []


def test_settings_of_the_reader_have_safe_borders() -> None:
    fields = type(get_settings()).model_fields
    assert SimpleNamespace(time=fields["reader_seconds"].default, memory=fields["reader_memory_mb"].default) == \
        SimpleNamespace(time=30, memory=512)


def test_an_upload_that_breaks_off_leaves_nothing(world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The visitor closes the browser, or the network fails, while the file is on its way."""
    import asyncio

    from app.main import app

    folder = tmp_path / "temporary"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    submission_id = world.draft(world.open_hackathon(), "Broken off")
    start = b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\nContent-Type: application/pdf\r\n\r\n'
    messages = iter([
        {"type": "http.request", "body": start + PDF_BYTES[:500], "more_body": True},
        {"type": "http.request", "body": b"0" * (2 * 1024 * 1024), "more_body": True},
        {"type": "http.disconnect"},
    ])
    path = f"{API}/submissions/{submission_id}/files"
    headers = [(b"content-type", b"multipart/form-data; boundary=x"), (b"authorization", world.student["Authorization"].encode())]
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http", "path": path,
             "raw_path": path.encode(), "query_string": b"", "headers": headers, "client": ("test", 1), "server": ("test", 80)}
    sent = []

    async def receive() -> dict:
        return next(messages, {"type": "http.disconnect"})

    async def send(message: dict) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    assert not stored_files() and not list(folder.iterdir())
    assert world.submission(submission_id)["files"] == []
    assert not [message for message in sent if message.get("status", 0) in (200, 201)]
    ok(world.upload(submission_id, PDF_BYTES), 201)  # the team simply tries again
