"""File checks by content, text extraction with locations, and safe file names."""

import io
import zipfile

import docx
import pptx
import pymupdf
import pytest
from pptx.util import Inches

from app.demo.documents import make_docx, make_pdf, make_pptx
from app.models.enums import ExtractionStatus
from app.services import document_processor as processor
from app.utils.errors import FileRejectedError
from app.utils.filenames import make_unique, sanitise_filename

SECTIONS = ("First section with enough text to read.", "Second section, also with enough text.")


def extract(content: bytes) -> processor.ExtractionResult:
    return processor.extract(content, processor.detect_type(content))


def locations(result: processor.ExtractionResult) -> list[tuple[str, int]]:
    return [(segment.segment_type, segment.number) for segment in result.segments]


def rejected_because(content: bytes) -> str:
    with pytest.raises(FileRejectedError) as error:
        processor.detect_type(content)
    return error.value.details["reason"]


def test_pdf_has_one_segment_per_page() -> None:
    result = extract(make_pdf("Title", SECTIONS))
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
    buffer = io.BytesIO()
    document.save(buffer)

    result = extract(buffer.getvalue())
    assert [(s.number, s.text) for s in result.segments] == [
        (1, "Introduction"), (2, "Sensor | Price"), (3, "Clamp | 900 rupees"), (4, "Conclusion"),
    ]


def test_pptx_has_slides_groups_and_speaker_notes() -> None:
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    group = slide.shapes.add_group_shape()
    group.shapes.add_textbox(0, 0, Inches(2), Inches(1)).text_frame.text = "Text inside a group"
    slide.notes_slide.notes_text_frame.text = "Remember the live demo"
    buffer = io.BytesIO()
    presentation.save(buffer)

    result = extract(buffer.getvalue())
    assert locations(result) == [("slide", 1), ("notes", 1)]
    assert [s.text for s in result.segments] == ["Text inside a group", "Remember the live demo"]


def test_type_comes_from_the_content() -> None:
    assert processor.detect_type(make_pdf("T", SECTIONS)) == processor.PDF
    assert processor.detect_type(make_docx("T", SECTIONS)) == processor.DOCX
    assert processor.detect_type(make_pptx("T", SECTIONS)) == processor.PPTX


@pytest.mark.parametrize("content", [b"MZ\x90\x00 this is a program", b"", b"plain text", b"\xff\xd8\xff image"])
def test_other_content_is_rejected(content: bytes) -> None:
    assert rejected_because(content) == "UNSUPPORTED_TYPE"


def _zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def test_ordinary_zip_is_rejected() -> None:
    assert rejected_because(_zip({"notes.txt": b"hello"})) == "UNSUPPORTED_TYPE"


def test_damaged_files_are_rejected() -> None:
    assert rejected_because(_zip({"[Content_Types].xml": b"broken", "word/document.xml": b"x"})) == "CORRUPT_FILE"
    assert rejected_because(b"PK\x03\x04 not really a zip file") == "CORRUPT_FILE"
    assert rejected_because(b"%PDF-1.7 nothing useful follows") == "CORRUPT_FILE"


def test_archive_bombs_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(processor, "MAX_UNCOMPRESSED_BYTES", 1000)
    assert rejected_because(_zip({"[Content_Types].xml": b"0" * 2000, "word/a.xml": b""})) == "ARCHIVE_TOO_LARGE"
    monkeypatch.setattr(processor, "MAX_ARCHIVE_ENTRIES", 2)
    assert rejected_because(_zip({f"word/{n}.xml": b"" for n in range(3)})) == "ARCHIVE_TOO_LARGE"


def test_documents_without_text_are_reported_as_empty() -> None:
    empty_pdf = pymupdf.open()
    empty_pdf.new_page()
    buffer = io.BytesIO()
    docx.Document().save(buffer)
    for content in (empty_pdf.tobytes(), buffer.getvalue()):
        result = extract(content)
        assert result.status == ExtractionStatus.EMPTY
        assert result.error


def test_scanned_pdf_needs_ocr() -> None:
    picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50))
    picture.clear_with(200)
    document = pymupdf.open()
    for _ in range(3):
        document.new_page().insert_image(pymupdf.Rect(50, 50, 500, 700), pixmap=picture)
    assert extract(document.tobytes()).status == ExtractionStatus.NEEDS_OCR


def locked_pdf() -> bytes:
    document = pymupdf.open(stream=make_pdf("Secret", SECTIONS), filetype="pdf")
    return document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner")


def test_password_protected_pdf_fails_with_a_message() -> None:
    result = extract(locked_pdf())
    assert result.status == ExtractionStatus.FAILED
    assert "password" in result.error


def test_text_is_normalised() -> None:
    assert processor.normalise_text("ﬁne\u200b  text\x00\t here\r\n\n\nnext") == "fine text here\nnext"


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
