"""Gets the text out of a document. Runs in a separate process without any key or database address.

Only text is read: no macro, script, link or embedded file of a document is ever opened.
The parent process (isolation.py) sends the file to the standard input and receives JSON.
"""

import io
import json
import os
import re
import sys
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from typing import Any

from app.files.archive import OFFICE_LIMITS, PROJECT_LIMITS, EntryStatus, UnsafeArchiveError, open_archive, read_entries
from app.pipeline.classify import classify
from app.pipeline.listing import ListedFile, shown, summarise
from app.pipeline.texts import UnreadableTextError, text_of

MAX_PAGES = 1000
MAX_CHARACTERS = 3_000_000
MIN_PAGE_CHARACTERS = 20  # a page with less text is probably a scanned image


@dataclass(frozen=True)
class Segment:
    segment_type: str  # page, paragraph, slide or notes
    number: int
    text: str


@dataclass
class Reading:
    """`status` is one of the values of ExtractionStatus. `reason` is set only when the file must be refused."""

    status: str = "extracted"
    page_count: int = 0
    segments: list[Segment] = field(default_factory=list)
    sources: dict[str, str] = field(default_factory=dict)  # only for a project archive: path -> text
    listing: list[dict[str, Any]] = field(default_factory=list)  # and every file with a status and a reason
    error: str | None = None
    reason: str | None = None


class RefusedFile(Exception):
    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def _damaged(error: Exception | None = None) -> RefusedFile:
    refusal = RefusedFile("CORRUPT_FILE", "The file is damaged and cannot be opened.")
    refusal.__cause__ = error
    return refusal


def normalise_text(text: str) -> str:
    """Unicode NFKC, no control or invisible characters, no repeated spaces or blank lines."""
    text = unicodedata.normalize("NFKC", text).replace("\r", "\n").replace("\t", " ")
    visible = "".join(c for c in text if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf"))
    lines = (re.sub(r"\s+", " ", line).strip() for line in visible.split("\n"))
    return "\n".join(line for line in lines if line)


def _check_pages(number: int) -> None:
    if number > MAX_PAGES:
        raise RefusedFile("TOO_LONG", f"The document has more than {MAX_PAGES} pages or slides.")


def _finish(segments: Iterable[Segment], page_count: int | None = None) -> Reading:
    collected, characters = [], 0
    for segment in segments:
        characters += len(segment.text)
        if characters > MAX_CHARACTERS:
            raise RefusedFile("TOO_LONG", f"The document has more than {MAX_CHARACTERS:,} characters of text.")
        collected.append(segment)
    pages = len(collected) if page_count is None else page_count
    if not collected:
        return Reading("empty", pages, error="No text was found in this file.")
    return Reading("extracted", pages, collected)


# --- PDF -------------------------------------------------------------------------


def _read_pdf(content: bytes) -> Reading:
    import pymupdf

    try:
        document = pymupdf.open(stream=content, filetype="pdf")
    except Exception as error:
        raise _damaged(error) from error
    with document:
        if document.needs_pass:
            return Reading("failed", error="The PDF is protected with a password.")
        if document.page_count == 0:
            raise _damaged()
        _check_pages(document.page_count)
        pages = [normalise_text(page.get_text()) for page in document]
        has_images = any(page.get_images() for page in document)

    reading = _finish((Segment("page", number, text) for number, text in enumerate(pages, start=1) if text), len(pages))
    almost_empty = sum(len(text) < MIN_PAGE_CHARACTERS for text in pages)
    if has_images and almost_empty * 2 > len(pages):
        reading.status = "needs_ocr"
        reading.error = "Most pages look like scanned images. Please upload a PDF with selectable text."
    return reading


# --- DOCX and PPTX ---------------------------------------------------------------


def _check_container(content: bytes, main_folder: str, ending: str) -> None:
    """An office file is a ZIP archive with known parts. Macros and programs are not known parts."""
    try:
        with open_archive(content, OFFICE_LIMITS) as archive:
            names = {name.replace("\\", "/") for name in archive.namelist()}
    except UnsafeArchiveError as error:
        raise RefusedFile(error.reason, str(error)) from error
    if "[Content_Types].xml" not in names or not any(name.startswith(main_folder) for name in names):
        raise RefusedFile("TYPE_MISMATCH", f"The file is named {ending}, but its content is something else.")
    if any(name.lower().endswith("vbaproject.bin") for name in names):
        raise RefusedFile("MACROS", "The document contains macros. Please save it without macros and upload it again.")


def _read_docx(content: bytes) -> Reading:
    """One segment per paragraph that has text. A table row counts as one paragraph."""
    import docx

    _check_container(content, "word/", ".docx")
    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as error:
        raise _damaged(error) from error
    texts = filter(None, (normalise_text(text) for text in _docx_blocks(document)))
    return _finish(Segment("paragraph", number, text) for number, text in enumerate(texts, start=1))


def _docx_blocks(document: Any) -> Iterator[str]:
    from docx.table import Table

    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = {id(cell._tc): cell.text for cell in row.cells}  # merged cells appear once
                yield " | ".join(cells.values()).strip(" |")
        else:
            yield block.text


def _read_pptx(content: bytes) -> Reading:
    import pptx

    _check_container(content, "ppt/", ".pptx")
    try:
        presentation = pptx.Presentation(io.BytesIO(content))
        slide_count = len(presentation.slides)
    except Exception as error:
        raise _damaged(error) from error
    _check_pages(slide_count)
    return _finish(_pptx_segments(presentation), slide_count)


def _pptx_segments(presentation: Any) -> Iterator[Segment]:
    for number, slide in enumerate(presentation.slides, start=1):
        if text := normalise_text("\n".join(_shape_texts(slide.shapes))):
            yield Segment("slide", number, text)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            if notes := normalise_text(slide.notes_slide.notes_text_frame.text):
                yield Segment("notes", number, notes)


def _shape_texts(shapes: Iterable) -> Iterator[str]:
    for shape in shapes:
        if hasattr(shape, "shapes"):  # a group of shapes
            yield from _shape_texts(shape.shapes)
        elif getattr(shape, "has_table", False):
            for row in shape.table.rows:
                yield " | ".join(cell.text for cell in row.cells)
        elif shape.has_text_frame:
            yield shape.text_frame.text


# --- Project archives ------------------------------------------------------------


def _path_rule(path: str) -> tuple[EntryStatus, str] | None:
    kind = classify(path)
    return None if kind.status == EntryStatus.ACCEPTED else (kind.status, kind.reason)


def _read_zip(content: bytes) -> Reading:
    """The text of the source files, and a list of all files. Nothing is unpacked to the disk or executed."""
    sources: dict[str, str] = {}
    files: list[ListedFile] = []
    characters = 0
    try:
        for entry, data in read_entries(content, PROJECT_LIMITS, _path_rule):
            path, status, reason = shown(entry.path), entry.status, entry.reason
            if data is not None:
                try:
                    text, reason = text_of(entry.path, data)
                    characters += len(text)
                    if path in sources:
                        status, reason = EntryStatus.REJECTED, "the same path appears twice"
                    elif characters > MAX_CHARACTERS:
                        status, reason = EntryStatus.SKIPPED, f"more than {MAX_CHARACTERS:,} characters in the whole project"
                    else:
                        sources[path] = text
                except UnreadableTextError as problem:
                    status, reason = EntryStatus.FAILED, str(problem)
            files.append(ListedFile(path, status, reason, entry.size_bytes, f"sha256:{entry.sha256}" if entry.sha256 else ""))
    except UnsafeArchiveError as error:
        raise RefusedFile(error.reason, str(error)) from error
    if not sources:
        return Reading("empty", len(files), listing=summarise(files), error="No source code or text was found in this archive.")
    return Reading("extracted", len(files), sources=sources, listing=summarise(files))


# --- The separate process --------------------------------------------------------

READERS = {"pdf": _read_pdf, "docx": _read_docx, "pptx": _read_pptx, "zip": _read_zip}


def read(content: bytes, extension: str) -> Reading:
    """Never raises for a bad document: the result says what happened, so nothing is lost silently."""
    try:
        return READERS[extension](content)
    except RefusedFile as refusal:
        return Reading("failed", error=str(refusal), reason=refusal.reason)
    except MemoryError:
        return Reading("failed", error="The document needs too much memory to read.", reason="TOO_COMPLEX")
    except ForbiddenActionError as error:
        print(error, file=sys.stderr)
        return Reading("failed", error="Something in this document is not safe, so it was not saved.", reason="UNSAFE_CONTENT")
    except Exception as error:
        print(f"Reading failed: {type(error).__name__}", file=sys.stderr)  # only the kind: a message can hold text
        return Reading("failed", error="The text of this file could not be read.")


def _limit_resources(memory_mb: int, seconds: int) -> None:
    try:
        import resource
    except ImportError:  # Windows has no such limits. The time limit of the parent process still works there.
        return
    os.nice(10)  # answering visitors is more important
    memory = memory_mb * 1024 * 1024
    for name, value in (("RLIMIT_AS", memory), ("RLIMIT_CPU", seconds), ("RLIMIT_FSIZE", 0), ("RLIMIT_CORE", 0)):
        resource.setrlimit(getattr(resource, name), (value, value))


class ForbiddenActionError(Exception):
    pass


FORBIDDEN_EVENTS = (
    "socket.", "subprocess.", "shutil.", "urllib.", "ftplib.", "smtplib.", "webbrowser.",
    "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.startfile", "os.kill",
    "os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.truncate", "os.link", "os.symlink", "os.chmod", "os.chown",
)
WRITING = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def _refuse_side_effects() -> None:
    """A second lock: reading a document never needs the network, another program or a change of a file."""

    def watch(event: str, arguments: tuple) -> None:
        if event.startswith(FORBIDDEN_EVENTS) or (event == "open" and arguments[2] & WRITING):
            raise ForbiddenActionError(f"Not allowed while a document is read: {event}")

    sys.addaudithook(watch)


def main() -> None:
    extension, memory_mb, seconds = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    _limit_resources(memory_mb, seconds)
    _refuse_side_effects()
    reading = read(sys.stdin.buffer.read(), extension)
    sys.stdout.buffer.write(json.dumps(asdict(reading), ensure_ascii=False).encode("utf-8", "replace"))
