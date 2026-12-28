"""Reading documents: text with its location, damaged and unusual files, and safe file names.

These tests call the reader directly. tests/test_file_security.py starts the real separate process.
"""

import dataclasses
import io
import zipfile

import docx
import pptx
import pymupdf
import pytest
from pptx.util import Inches

from app.demo.documents import make_pdf
from app.files import archive, reader
from app.models.enums import ExtractionStatus
from app.utils.filenames import make_unique, sanitise_filename

SECTIONS = ("First section with enough text to read.", "Second section, also with enough text.")


def locations(result: reader.Reading) -> list[tuple[str, int]]:
    return [(segment.segment_type, segment.number) for segment in result.segments]


def saved(document: object) -> bytes:
    buffer = io.BytesIO()
    document.save(buffer)  # type: ignore[attr-defined]
    return buffer.getvalue()


def refused_because(content: bytes, extension: str) -> str | None:
    result = reader.read(content, extension)
    assert result.status == "failed" and not result.segments
    return result.reason


def test_the_reader_uses_the_names_of_the_database() -> None:
    assert {"extracted", "empty", "needs_ocr", "failed"} <= {status.value for status in ExtractionStatus}


def test_pdf_has_one_segment_per_page() -> None:
    result = reader.read(make_pdf("Title", SECTIONS), "pdf")
    assert result.status == ExtractionStatus.EXTRACTED
    assert result.page_count == 2
    assert locations(result) == [("page", 1), ("page", 2)]
    assert "Second section" in result.segments[1].text


def test_docx_has_numbered_paragraphs_and_table_rows() -> None:
    document = docx.Document()
    document.add_paragraph("Introduction")
    document.add_paragraph("   ")  # empty paragraphs are not counted
    table = document.add_table(rows=2, cols=2)
    for index, text in enumerate(("Sensor", "Price", "Clamp", "900 rupees")):
        table.cell(index // 2, index % 2).text = text
    document.add_paragraph("Conclusion")

    result = reader.read(saved(document), "docx")
    assert [(s.number, s.text) for s in result.segments] == [
        (1, "Introduction"), (2, "Sensor | Price"), (3, "Clamp | 900 rupees"), (4, "Conclusion"),
    ]


def test_pptx_has_slides_groups_and_speaker_notes() -> None:
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    group = slide.shapes.add_group_shape()
    group.shapes.add_textbox(0, 0, Inches(2), Inches(1)).text_frame.text = "Text inside a group"
    slide.notes_slide.notes_text_frame.text = "Remember the live demo"

    result = reader.read(saved(presentation), "pptx")
    assert locations(result) == [("slide", 1), ("notes", 1)]
    assert [s.text for s in result.segments] == ["Text inside a group", "Remember the live demo"]


def _zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def test_ordinary_zip_is_refused() -> None:
    assert refused_because(_zip({"notes.txt": b"hello"}), "docx") == "TYPE_MISMATCH"


def test_a_word_document_with_the_name_of_a_presentation_is_refused() -> None:
    document = docx.Document()
    document.add_paragraph("Text")
    assert refused_because(saved(document), "pptx") == "TYPE_MISMATCH"


def test_damaged_files_are_refused() -> None:
    assert refused_because(_zip({"[Content_Types].xml": b"broken", "word/document.xml": b"x"}), "docx") == "CORRUPT_FILE"
    assert refused_because(b"PK\x03\x04 not really a zip file", "docx") == "CORRUPT_FILE"
    assert refused_because(b"%PDF-1.7 nothing useful follows", "pdf") == "CORRUPT_FILE"


def test_archive_bombs_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    small = dataclasses.replace(archive.OFFICE_LIMITS, max_total_bytes=1000)
    monkeypatch.setattr(reader, "OFFICE_LIMITS", small)
    assert refused_because(_zip({"[Content_Types].xml": b"0" * 2000, "word/a.xml": b""}), "docx") == "ARCHIVE_TOO_LARGE"
    monkeypatch.setattr(reader, "OFFICE_LIMITS", dataclasses.replace(small, max_entries=2))
    assert refused_because(_zip({f"word/{n}.xml": b"" for n in range(3)}), "docx") == "ARCHIVE_TOO_LARGE"


def test_documents_with_macros_are_refused() -> None:
    """The macro is never opened. The team saves its document without macros and uploads it again."""
    document = docx.Document()
    document.add_paragraph("Text")
    with_macro = io.BytesIO(saved(document))
    with zipfile.ZipFile(with_macro, "a") as container:
        container.writestr("word/vbaProject.bin", b"harmless test content")
    assert refused_because(with_macro.getvalue(), "docx") == "MACROS"


def test_very_long_documents_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reader, "MAX_PAGES", 1)
    assert refused_because(make_pdf("Title", SECTIONS), "pdf") == "TOO_LONG"
    monkeypatch.setattr(reader, "MAX_PAGES", 1000)
    monkeypatch.setattr(reader, "MAX_CHARACTERS", 50)
    assert refused_because(make_pdf("Title", SECTIONS), "pdf") == "TOO_LONG"


def test_documents_without_text_are_reported_as_empty() -> None:
    empty_pdf = pymupdf.open()
    empty_pdf.new_page()
    for content, extension in ((empty_pdf.tobytes(), "pdf"), (saved(docx.Document()), "docx")):
        result = reader.read(content, extension)
        assert result.status == ExtractionStatus.EMPTY
        assert result.error


def test_scanned_pdf_needs_ocr() -> None:
    picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50))
    picture.clear_with(200)
    document = pymupdf.open()
    for _ in range(3):
        document.new_page().insert_image(pymupdf.Rect(50, 50, 500, 700), pixmap=picture)
    assert reader.read(document.tobytes(), "pdf").status == ExtractionStatus.NEEDS_OCR


def locked_pdf() -> bytes:
    document = pymupdf.open(stream=make_pdf("Secret", SECTIONS), filetype="pdf")
    return document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner")


def test_password_protected_pdf_fails_with_a_message() -> None:
    result = reader.read(locked_pdf(), "pdf")
    assert result.status == ExtractionStatus.FAILED and result.reason is None  # kept, with this explanation
    assert "password" in result.error


def test_text_is_normalised() -> None:
    assert reader.normalise_text("ﬁne\u200b  text\x00\t here\r\n\n\nnext") == "fine text here\nnext"


@pytest.mark.parametrize(
    ("raw", "safe"),
    [
        ("report.pdf", "report.pdf"),
        ("../../etc/passwd", "passwd"),
        (r"C:\Users\me\final report (2).docx", "final report (2).docx"),
        ('<img src=x onerror="1">.pdf', "_img src_x onerror__1__.pdf"),
        ("", "document"),
        (None, "document"),
        ("...", "document"),
        ("a" * 300 + ".pdf", "a" * 116 + ".pdf"),
    ],
)
def test_file_names_are_sanitised(raw: str | None, safe: str) -> None:
    assert sanitise_filename(raw) == safe


def test_equal_names_get_a_number() -> None:
    assert make_unique("report.pdf", set()) == "report.pdf"
    assert make_unique("report.pdf", {"Report.pdf"}) == "report (2).pdf"
    assert make_unique("report.pdf", {"report.pdf", "report (2).pdf"}) == "report (3).pdf"
