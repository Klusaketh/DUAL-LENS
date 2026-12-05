"""Creates real PDF, DOCX and PPTX files from text, for the demo data and the tests."""

import io
from collections.abc import Sequence

import docx
import pptx
import pymupdf
from pptx.util import Inches


def make_pdf(title: str, sections: Sequence[str]) -> bytes:
    """One page per section."""
    document = pymupdf.open()
    for number, section in enumerate(sections, start=1):
        page = document.new_page()
        page.insert_textbox(pymupdf.Rect(60, 50, 535, 90), title, fontsize=16)
        page.insert_textbox(pymupdf.Rect(60, 100, 535, 700), section, fontsize=12)
        page.insert_textbox(pymupdf.Rect(60, 780, 535, 810), f"Page {number}", fontsize=9)
    content = document.tobytes()
    document.close()
    return content


def make_docx(title: str, sections: Sequence[str]) -> bytes:
    """One paragraph per section."""
    document = docx.Document()
    document.add_heading(title, level=1)
    for section in sections:
        document.add_paragraph(section)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_pptx(title: str, sections: Sequence[str]) -> bytes:
    """One slide per section."""
    presentation = pptx.Presentation()
    blank_layout = presentation.slide_layouts[6]
    for section in sections:
        slide = presentation.slides.add_slide(blank_layout)
        heading = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(1))
        heading.text_frame.text = title
        body = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(5))
        body.text_frame.word_wrap = True
        body.text_frame.text = section
    buffer = io.BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


MAKERS = {"pdf": make_pdf, "docx": make_docx, "pptx": make_pptx}
