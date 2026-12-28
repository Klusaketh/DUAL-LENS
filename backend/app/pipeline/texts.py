"""The readable text of one source file. Only decoding and cutting: nothing is parsed as a program or executed.

This file uses only the standard library, because the separate reading process needs it too.
"""

import codecs
import json
import unicodedata

MAX_CHARACTERS = 32_000  # of one file. The rest is cut off, and the list of files says so
TABLE_ROWS = 20


class UnreadableTextError(Exception):
    pass


def text_of(path: str, content: bytes) -> tuple[str, str]:
    """(text, note). The note says what is missing, for example the rest of a long file."""
    if content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):  # PowerShell: pip freeze > requirements.txt
        content = content.decode("utf-16", "replace").encode()
    if b"\0" in content[:8000]:
        raise UnreadableTextError("no text inside")
    lower = path.lower()
    if lower.endswith(".ipynb"):
        text, note = _notebook(content), "cells only, without results and images"
    else:
        text, note = content.decode("utf-8", "replace"), ""
    if lower.endswith((".csv", ".tsv")):
        lines = text.splitlines()
        if len(lines) > TABLE_ROWS + 1:
            text, note = "\n".join(lines[:TABLE_ROWS + 1]), f"the first {TABLE_ROWS} of {len(lines) - 1:,} rows"
    text = _visible(text)
    if not text.strip():
        raise UnreadableTextError("empty")
    if len(text) > MAX_CHARACTERS:
        text, note = text[:MAX_CHARACTERS], f"the first {MAX_CHARACTERS:,} of {len(text):,} characters"
    return text, note


def _visible(text: str) -> str:
    """Without control and invisible characters, which could hide instructions. Line breaks and tabs stay."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf"))


def _notebook(content: bytes) -> str:
    """The code and text cells of a Jupyter notebook, without outputs and images."""
    try:
        cells = json.loads(content)["cells"]
        parts = []
        for number, cell in enumerate(cells, start=1):
            source = cell.get("source", "")
            text = source if isinstance(source, str) else "".join(source)
            if text.strip():
                parts.append(f"# [{cell.get('cell_type', 'cell')} {number}]\n{text}")
        return "\n\n".join(parts)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise UnreadableTextError("not a valid notebook") from error
