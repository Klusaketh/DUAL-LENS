"""Safe reading of ZIP archives. All archives here are small and harmless: the limits are lowered instead."""

import dataclasses
import io
import stat
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from app.files import archive
from app.files.archive import PROJECT_LIMITS, ArchiveReport, EntryStatus

LIMITS = PROJECT_LIMITS


def make_zip(*entries: tuple[str | zipfile.ZipInfo, bytes], method: int = zipfile.ZIP_DEFLATED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", method) as container:
        for name, data in entries:
            container.writestr(name, data)
    return buffer.getvalue()


def result_of(report: ArchiveReport) -> dict[str, tuple[str, str]]:
    return {entry.path: (entry.status.value, entry.reason) for entry in report.entries}


def refused_because(content: bytes, limits: archive.ArchiveLimits = LIMITS) -> str:
    with pytest.raises(archive.UnsafeArchiveError) as error:
        list(archive.read_entries(content, limits))
    report = archive.inspect(content, limits)
    assert report.problem == str(error.value) and not report.is_safe
    assert not [entry for entry in report.entries if entry.status == EntryStatus.ACCEPTED]
    return error.value.reason


# --- Every entry has a status and a reason ---------------------------------------------------


def test_every_entry_has_a_status_and_a_reason() -> None:
    link = zipfile.ZipInfo("src/link.py")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    content = make_zip(
        ("README.md", b"# Project"), ("src/", b""), ("src/app.py", b"print('hello')"), (link, b"/etc/passwd"),
        ("SRC/APP.PY", b"a second file with the same path"), ("lib/old.zip", b"PK"), ("tool.txt", b"MZ\x90\x00 a program"),
        ("node_modules/x/index.js", b"x"), ("big.txt", b"0" * 3000),
    )
    limits = dataclasses.replace(LIMITS, max_entry_bytes=2000)

    def rule(path: str) -> tuple[EntryStatus, str] | None:
        return (EntryStatus.SKIPPED, "an installed package") if path.startswith("node_modules/") else None

    report = archive.inspect(content, limits, rule)
    assert report.is_safe
    assert result_of(report) == {
        "README.md": ("ACCEPTED", ""),
        "src/app.py": ("ACCEPTED", ""),
        "src/link.py": ("REJECTED", "a link, never followed"),
        "SRC/APP.PY": ("REJECTED", "the same path appears twice"),
        "lib/old.zip": ("UNSUPPORTED", "an archive inside the archive, not opened"),
        "tool.txt": ("QUARANTINED", "a program, never opened"),
        "node_modules/x/index.js": ("SKIPPED", "an installed package"),
        "big.txt": ("FAILED", "larger than allowed"),
    }
    assert all(entry.reason for entry in report.entries if entry.status != EntryStatus.ACCEPTED)
    assert all(entry.sha256 for entry in report.entries if entry.status == EntryStatus.ACCEPTED)


def test_only_accepted_entries_hand_out_their_content() -> None:
    content = make_zip(("a.txt", b"text"), ("b.exe", b"MZ program"), ("c.zip", b"PK"))
    assert {entry.path: data for entry, data in archive.read_entries(content, LIMITS)} == {
        "a.txt": b"text", "b.exe": None, "c.zip": None,
    }


def test_nothing_is_unpacked_to_the_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "work"
    folder.mkdir()
    monkeypatch.chdir(folder)
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    archive.inspect(make_zip(("folder/a.txt", b"text"), ("b.txt", b"0" * 100_000)), LIMITS)
    assert not list(folder.iterdir())


# --- Archives that are refused as a whole ----------------------------------------------------


@pytest.mark.parametrize("name", [
    "../outside.txt", "a/../../outside.txt", "/etc/passwd", "C:/Windows/system.ini", "..\\outside.txt",
    "\\\\server\\share.txt", "a" * 300, "line\nbreak.txt",
])
def test_paths_that_leave_the_project_are_refused(name: str) -> None:
    assert refused_because(make_zip((name, b"x"))) == "UNSAFE_PATH"


def test_the_limits_for_the_whole_archive() -> None:
    three = make_zip(("a.txt", b"0" * 500), ("b.txt", b"1" * 500), ("c.txt", b"2" * 500))
    change = dataclasses.replace
    assert archive.inspect(three, LIMITS).is_safe
    assert refused_because(three, change(LIMITS, max_archive_bytes=100)) == "ARCHIVE_TOO_LARGE"
    assert refused_because(three, change(LIMITS, max_entries=2)) == "ARCHIVE_TOO_LARGE"
    assert refused_because(three, change(LIMITS, max_total_bytes=1200)) == "ARCHIVE_TOO_LARGE"
    assert refused_because(make_zip(("a/b/c/d.txt", b"x")), change(LIMITS, max_depth=3)) == "TOO_DEEP"


def test_a_list_of_contents_that_is_too_long_is_refused_before_it_is_read(monkeypatch: pytest.MonkeyPatch) -> None:
    many = make_zip(*(("a" * 200 + str(number), b"") for number in range(50)))
    monkeypatch.setattr(zipfile, "ZipFile", lambda *_: pytest.fail("the list was read"))
    with pytest.raises(archive.UnsafeArchiveError, match="more than 5 entries"):
        archive.open_archive(many, dataclasses.replace(LIMITS, max_entries=5))


def test_a_file_that_grows_too_much_is_refused() -> None:
    zeros = make_zip(("zeros.txt", b"0" * (2 * 1024 * 1024)))
    assert refused_because(zeros) == "ARCHIVE_BOMB"
    assert archive.inspect(make_zip(("small.txt", b"0" * 50_000)), LIMITS).is_safe  # small files may shrink a lot


def test_a_password_is_refused() -> None:
    content = bytearray(make_zip(("a.txt", b"secret text"), method=zipfile.ZIP_STORED))
    for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):  # the flag "encrypted" in both lists
        content[content.index(signature) + offset] |= 0x1
    assert refused_because(bytes(content)) == "ENCRYPTED"


@pytest.mark.parametrize("damage", [
    lambda content: content[: len(content) // 2],
    lambda content: b"PK\x03\x04 not really an archive",
    lambda content: b"",
])
def test_damaged_archives_are_refused(damage: Callable[[bytes], bytes]) -> None:
    assert refused_because(damage(make_zip(("a.txt", b"text" * 500)))) == "CORRUPT_FILE"


# --- The list of contents can lie ------------------------------------------------------------


def test_a_wrong_size_in_the_list_does_not_help() -> None:
    """The list says 10 bytes, the content has 5,000. Reading stops at the limit and marks the entry."""
    content = bytearray(make_zip(("a.txt", bytes(range(250)) * 20), ("b.txt", b"fine")))
    start = content.index(b"PK\x01\x02")
    content[start + 24:start + 28] = (10).to_bytes(4, "little")
    report = archive.inspect(bytes(content), dataclasses.replace(LIMITS, max_entry_bytes=1000))
    status, reason = result_of(report)["a.txt"]
    assert status == "FAILED" and reason in ("damaged", "larger than allowed")
    assert result_of(report)["b.txt"] == ("ACCEPTED", "")


def test_a_damaged_entry_is_marked_and_the_others_are_read() -> None:
    content = bytearray(make_zip(("a.txt", b"original text"), ("b.txt", b"fine"), method=zipfile.ZIP_STORED))
    content[content.index(b"original")] ^= 0xFF
    assert result_of(archive.inspect(bytes(content), LIMITS)) == {"a.txt": ("FAILED", "damaged"), "b.txt": ("ACCEPTED", "")}


def test_entries_that_share_their_content_are_refused() -> None:
    single = make_zip(("a.txt", b"x" * 1000), method=zipfile.ZIP_STORED)
    start, end = single.index(b"PK\x01\x02"), single.index(b"PK\x05\x06")
    listed = single[start:end]
    second = listed.replace(b"a.txt", b"b.txt")
    count = (2).to_bytes(2, "little")
    size = len(listed + second).to_bytes(4, "little")
    finish = single[end:end + 8] + count + count + size + start.to_bytes(4, "little") + b"\x00\x00"
    assert refused_because(single[:start] + listed + second + finish) == "ARCHIVE_BOMB"
