"""Checks uploaded files by their content and extracts their text. Nothing is ever executed."""

import io
import logging
import re
import threading
import unicodedata
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

import docx
import pptx
import pymupdf
from docx.table import Table

from app.models.enums import ExtractionStatus
from app.utils.errors import FileRejectedError

logger = logging.getLogger(__name__)

MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 5000
MIN_PAGE_CHARACTERS = 20  # a page with less text is probably a scanned image

_pdf_lock = threading.Lock()  # PyMuPDF must not be used by two threads at once


@dataclass(frozen=True)
class DocumentType:
    extension: str
    mime_type: str


PDF = DocumentType("pdf", "application/pdf")
DOCX = DocumentType("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
PPTX = DocumentType("pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation")


@dataclass(frozen=True)
class Segment:
    segment_type: str  # page, paragraph, slide or notes
    number: int
    text: str


@dataclass
class ExtractionResult:
    status: ExtractionStatus
    page_count: int = 0
    segments: list[Segment] = field(default_factory=list)
    error: str | None = None


# --- 1. What kind of file is it really? ---------------------------------------


def detect_type(content: bytes) -> DocumentType:
    """Look at the content. The file extension and the browser's MIME type are ignored."""
    if content.startswith(b"%PDF-"):
        _check_pdf_opens(content)
        return PDF
    if content.startswith(b"PK\x03\x04"):
        return _detect_office_type(content)
    raise FileRejectedError("Only real PDF, DOCX and PPTX files are accepted.", {"reason": "UNSUPPORTED_TYPE"})


def _corrupt() -> FileRejectedError:
    return FileRejectedError("The file is damaged and cannot be opened.", {"reason": "CORRUPT_FILE"})


def _check_pdf_opens(content: bytes) -> None:
    try:
        with _pdf_lock, pymupdf.open(stream=content, filetype="pdf") as document:
            page_count = document.page_count
            locked = document.needs_pass
    except Exception as error:
        raise _corrupt() from error
    if page_count == 0 and not locked:
        raise _corrupt()


def _detect_office_type(content: bytes) -> DocumentType:
    """DOCX and PPTX files are ZIP archives with known parts inside."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
    except zipfile.BadZipFile as error:
        raise _corrupt() from error
    if len(entries) > MAX_ARCHIVE_ENTRIES or sum(e.file_size for e in entries) > MAX_UNCOMPRESSED_BYTES:
        raise FileRejectedError("The file is too large when unpacked.", {"reason": "ARCHIVE_TOO_LARGE"})

    names = {entry.filename for entry in entries}
    if "[Content_Types].xml" in names:
        try:
            if any(name.startswith("word/") for name in names):
                docx.Document(io.BytesIO(content))
                return DOCX
            if any(name.startswith("ppt/") for name in names):
                pptx.Presentation(io.BytesIO(content))
                return PPTX
        except Exception as error:
            raise _corrupt() from error
    raise FileRejectedError("Only real PDF, DOCX and PPTX files are accepted.", {"reason": "UNSUPPORTED_TYPE"})


# --- 2. Get the text ----------------------------------------------------------


def normalise_text(text: str) -> str:
    """Unicode NFKC, no control or invisible characters, no repeated spaces or blank lines."""
    text = unicodedata.normalize("NFKC", text).replace("\r", "\n").replace("\t", " ")
    visible = "".join(c for c in text if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf"))
    lines = (re.sub(r"\s+", " ", line).strip() for line in visible.split("\n"))
    return "\n".join(line for line in lines if line)


def extract(content: bytes, document_type: DocumentType) -> ExtractionResult:
    """Never raises: problems are reported in the result, so content is never lost silently."""
    try:
        if document_type == PDF:
            return _extract_pdf(content)
        if document_type == DOCX:
            return _extract_docx(content)
        return _extract_pptx(content)
    except Exception:
        logger.exception("Text extraction failed")
        return ExtractionResult(ExtractionStatus.FAILED, error="The text of this file could not be read.")


def _finish(segments: list[Segment], page_count: int) -> ExtractionResult:
    if not segments:
        return ExtractionResult(ExtractionStatus.EMPTY, page_count, error="No text was found in this file.")
    return ExtractionResult(ExtractionStatus.EXTRACTED, page_count, segments)


def _extract_pdf(content: bytes) -> ExtractionResult:
    with _pdf_lock, pymupdf.open(stream=content, filetype="pdf") as document:
        if document.needs_pass:
            return ExtractionResult(ExtractionStatus.FAILED, error="The PDF is protected with a password.")
        pages = [normalise_text(page.get_text()) for page in document]
        has_images = any(page.get_images() for page in document)

    segments = [Segment("page", number, text) for number, text in enumerate(pages, start=1) if text]
    almost_empty = sum(len(text) < MIN_PAGE_CHARACTERS for text in pages)
    if has_images and almost_empty * 2 > len(pages):
        return ExtractionResult(
            ExtractionStatus.NEEDS_OCR, len(pages), segments,
            error="Most pages look like scanned images. Please upload a PDF with selectable text.",
        )
    return _finish(segments, len(pages))


def _extract_docx(content: bytes) -> ExtractionResult:
    """One segment per paragraph that has text. A table row counts as one paragraph."""
    texts = (normalise_text(text) for text in _docx_blocks(docx.Document(io.BytesIO(content))))
    segments = [Segment("paragraph", n, text) for n, text in enumerate(filter(None, texts), start=1)]
    return _finish(segments, len(segments))


def _docx_blocks(document: "docx.document.Document") -> Iterator[str]:
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = {id(cell._tc): cell.text for cell in row.cells}  # merged cells appear once
                yield " | ".join(cells.values()).strip(" |")
        else:
            yield block.text


def _extract_pptx(content: bytes) -> ExtractionResult:
    presentation = pptx.Presentation(io.BytesIO(content))
    segments: list[Segment] = []
    for number, slide in enumerate(presentation.slides, start=1):
        text = normalise_text("\n".join(_shape_texts(slide.shapes)))
        if text:
            segments.append(Segment("slide", number, text))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = normalise_text(slide.notes_slide.notes_text_frame.text)
            if notes:
                segments.append(Segment("notes", number, notes))
    return _finish(segments, len(presentation.slides))


def _shape_texts(shapes: Iterable) -> Iterator[str]:
    for shape in shapes:
        if hasattr(shape, "shapes"):  # a group of shapes
            yield from _shape_texts(shape.shapes)
        elif getattr(shape, "has_table", False):
            for row in shape.table.rows:
                yield " | ".join(cell.text for cell in row.cells)
        elif shape.has_text_frame:
            yield shape.text_frame.text
