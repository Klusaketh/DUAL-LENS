"""Safe reading of ZIP archives. DOCX and PPTX files are ZIP archives too.

Nothing is ever unpacked to the disk: entries are read in small pieces, straight from the archive, and
only up to fixed limits. Every entry gets a status and a reason, so nothing disappears silently.

This file uses only the standard library, because it runs in the separate reading process (isolation.py).
"""

import hashlib
import io
import re
import stat
import struct
import zipfile
import zlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import PurePosixPath

CHUNK_BYTES = 64 * 1024
MAX_PATH_LENGTH = 240
BYTES_PER_LISTED_ENTRY = 400  # the list of contents needs about 50 bytes and the path for each entry
LOCAL_HEADER_BYTES = 30  # stands before the content of every entry
RATIO_APPLIES_FROM = 1024 * 1024  # small text files compress very well and are harmless


class EntryStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    SKIPPED = "SKIPPED"  # not needed, for example an installed package
    REJECTED = "REJECTED"  # not allowed, for example a link
    UNSUPPORTED = "UNSUPPORTED"  # we cannot read this kind of file
    QUARANTINED = "QUARANTINED"  # suspicious: a program that pretends to be something else
    FAILED = "FAILED"  # damaged or too large


@dataclass(frozen=True)
class ArchiveLimits:
    max_archive_bytes: int
    max_entries: int
    max_entry_bytes: int
    max_total_bytes: int
    max_ratio: int
    max_depth: int


OFFICE_LIMITS = ArchiveLimits(
    max_archive_bytes=15 * 1024 * 1024, max_entries=5000, max_entry_bytes=60 * 1024 * 1024,
    max_total_bytes=100 * 1024 * 1024, max_ratio=1000, max_depth=8,
)
PROJECT_LIMITS = ArchiveLimits(
    max_archive_bytes=15 * 1024 * 1024, max_entries=5000, max_entry_bytes=2 * 1024 * 1024,
    max_total_bytes=60 * 1024 * 1024, max_ratio=200, max_depth=16,
)


@dataclass
class ArchiveEntry:
    path: str
    status: EntryStatus
    reason: str = ""
    size_bytes: int = 0
    sha256: str | None = None


@dataclass
class ArchiveReport:
    """`problem` is set when the archive as a whole is not safe. Then no entry is used."""

    problem: str | None = None
    entries: list[ArchiveEntry] = field(default_factory=list)

    @property
    def is_safe(self) -> bool:
        return self.problem is None


class UnsafeArchiveError(Exception):
    """`reason` is a short code, the text is for the person who uploaded the file."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


# (status, reason) for a path that is not wanted, or None when the entry may be read
PathRule = Callable[[str], tuple[EntryStatus, str] | None]

PROGRAM_SIGNATURES = (b"MZ", b"\x7fELF", b"\xfe\xed\xfa", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
ARCHIVE_ENDINGS = (".zip", ".jar", ".war", ".apk", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".iso")


# --- Checks that need only the list of contents ----------------------------------


def _check_list_size(content: bytes, limits: ArchiveLimits) -> None:
    """Refuse a gigantic list of contents before the ZIP library loads it into the memory."""
    if len(content) > limits.max_archive_bytes:
        raise UnsafeArchiveError("ARCHIVE_TOO_LARGE", "The archive is too large.")
    position = content.rfind(b"PK\x05\x06", max(0, len(content) - 65_557))
    if position < 0 or len(content) < position + 22:
        raise UnsafeArchiveError("CORRUPT_FILE", "The file is damaged and cannot be opened.")
    list_bytes = struct.unpack("<L", content[position + 12:position + 16])[0]
    if list_bytes > limits.max_entries * BYTES_PER_LISTED_ENTRY:
        raise UnsafeArchiveError("ARCHIVE_TOO_LARGE", f"The archive has more than {limits.max_entries} entries.")


def safe_path(name: str, max_depth: int) -> str:
    """The path with normal slashes. Raises for everything that could point outside of the archive."""
    path = name.replace("\\", "/")
    parts = PurePosixPath(path).parts
    if (
        not parts or path.startswith("/") or re.match(r"^[A-Za-z]:", path) or ".." in parts
        or len(path) > MAX_PATH_LENGTH or any(ord(character) < 32 or character == "\x7f" for character in path)
    ):
        raise UnsafeArchiveError("UNSAFE_PATH", "The archive contains a path that points outside of the project.")
    if len(parts) > max_depth:
        raise UnsafeArchiveError("TOO_DEEP", f"The archive has folders deeper than {max_depth} levels.")
    return "/".join(parts)


def _is_link(info: zipfile.ZipInfo) -> bool:
    return stat.S_ISLNK(info.external_attr >> 16)


def _share_content(entries: list[zipfile.ZipInfo]) -> bool:
    """The trick of the endless archive: many entries of the list point to the same bytes."""
    end = 0
    for entry in sorted(entries, key=lambda item: item.header_offset):
        if entry.header_offset < end:
            return True
        end = entry.header_offset + LOCAL_HEADER_BYTES + entry.compress_size
    return False


def open_archive(content: bytes, limits: ArchiveLimits) -> zipfile.ZipFile:
    """Checks everything that the list of contents says. Raises UnsafeArchiveError when the archive is not safe."""
    _check_list_size(content, limits)
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
        entries = archive.infolist()
    except (zipfile.BadZipFile, NotImplementedError, ValueError, struct.error) as error:
        raise UnsafeArchiveError("CORRUPT_FILE", "The file is damaged and cannot be opened.") from error
    if len(entries) > limits.max_entries:
        raise UnsafeArchiveError("ARCHIVE_TOO_LARGE", f"The archive has more than {limits.max_entries} entries.")
    if sum(entry.file_size for entry in entries) > limits.max_total_bytes:
        raise UnsafeArchiveError("ARCHIVE_TOO_LARGE", "The archive is too large when unpacked.")
    if _share_content(entries):
        raise UnsafeArchiveError("ARCHIVE_BOMB", "The archive was built so that unpacking it never ends.")
    for entry in entries:
        safe_path(entry.filename, limits.max_depth)
        if entry.flag_bits & 0x1:
            raise UnsafeArchiveError("ENCRYPTED", "The archive is protected with a password.")
        if entry.file_size > RATIO_APPLIES_FROM and entry.file_size > max(entry.compress_size, 1) * limits.max_ratio:
            raise UnsafeArchiveError("ARCHIVE_BOMB", "The archive contains a file that is far too large when unpacked.")
    return archive


# --- Reading the entries ---------------------------------------------------------


def _read_entry(archive: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    """Never trusts the size in the list: it stops as soon as more than `limit` bytes have arrived."""
    pieces, size = [], 0
    with archive.open(info) as stream:
        while piece := stream.read(CHUNK_BYTES):
            size += len(piece)
            if size > limit:
                raise UnsafeArchiveError("ENTRY_TOO_LARGE", "larger than allowed")
            pieces.append(piece)
    return b"".join(pieces)


def _before_reading(path: str, info: zipfile.ZipInfo, seen: set[str], limits: ArchiveLimits) -> tuple[EntryStatus, str] | None:
    if _is_link(info):
        return EntryStatus.REJECTED, "a link, never followed"
    if path.casefold() in seen:
        return EntryStatus.REJECTED, "the same path appears twice"
    if path.lower().endswith(ARCHIVE_ENDINGS):
        return EntryStatus.UNSUPPORTED, "an archive inside the archive, not opened"
    if info.file_size > limits.max_entry_bytes:
        return EntryStatus.FAILED, "larger than allowed"
    return None


def read_entries(
    content: bytes, limits: ArchiveLimits, path_rule: PathRule = lambda _path: None
) -> Iterator[tuple[ArchiveEntry, bytes | None]]:
    """Every entry with its status, and the bytes of the accepted ones. Folders are not listed."""
    seen: set[str] = set()
    total = 0
    with open_archive(content, limits) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            path = safe_path(info.filename, limits.max_depth)
            refusal = _before_reading(path, info, seen, limits) or path_rule(path)
            seen.add(path.casefold())
            if refusal:
                yield ArchiveEntry(path, refusal[0], refusal[1], info.file_size), None
                continue
            try:
                data = _read_entry(archive, info, limits.max_entry_bytes)
            except UnsafeArchiveError as error:
                yield ArchiveEntry(path, EntryStatus.FAILED, str(error), info.file_size), None
                continue
            except (zipfile.BadZipFile, NotImplementedError, EOFError, OSError, ValueError, RuntimeError, zlib.error):
                yield ArchiveEntry(path, EntryStatus.FAILED, "damaged", info.file_size), None
                continue
            total += len(data)
            if total > limits.max_total_bytes:
                raise UnsafeArchiveError("ARCHIVE_TOO_LARGE", "The archive is too large when unpacked.")
            digest = hashlib.sha256(data).hexdigest()
            if data.startswith(PROGRAM_SIGNATURES):
                yield ArchiveEntry(path, EntryStatus.QUARANTINED, "a program, never opened", len(data), digest), None
                continue
            yield ArchiveEntry(path, EntryStatus.ACCEPTED, "", len(data), digest), data


def inspect(content: bytes, limits: ArchiveLimits, path_rule: PathRule = lambda _path: None) -> ArchiveReport:
    """The status of every entry. For an unsafe archive only the reason, because nothing of it may be used."""
    report = ArchiveReport()
    try:
        for entry, _data in read_entries(content, limits, path_rule):
            report.entries.append(entry)
    except UnsafeArchiveError as error:
        return ArchiveReport(problem=str(error), entries=[
            ArchiveEntry(entry.path, EntryStatus.REJECTED, "the archive is not safe", entry.size_bytes)
            for entry in report.entries
        ])
    return report
