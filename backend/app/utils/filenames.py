"""Make uploaded file names safe to show. Files are stored under generated names instead."""

import re
import unicodedata

MAX_LENGTH = 120


def sanitise_filename(name: str | None) -> str:
    """Keep only the last path part, with letters, numbers, spaces and . _ - ( )"""
    last_part = re.split(r"[\\/]", unicodedata.normalize("NFKC", name or ""))[-1]
    cleaned = re.sub(r"[^\w .()\-]", "_", last_part)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if len(cleaned) > MAX_LENGTH:
        cleaned = cleaned[-MAX_LENGTH:].strip(" .")  # keep the end, which has the extension
    return cleaned or "document"


def make_unique(name: str, existing: set[str]) -> str:
    """Evidence is matched by file name, so names within a submission must differ."""
    taken = {item.casefold() for item in existing}
    if name.casefold() not in taken:
        return name
    stem, dot, extension = name.rpartition(".")
    if not dot:
        stem, extension = name, ""
    number = 2
    while f"{stem} ({number}){dot}{extension}".casefold() in taken:
        number += 1
    return f"{stem} ({number}){dot}{extension}"
