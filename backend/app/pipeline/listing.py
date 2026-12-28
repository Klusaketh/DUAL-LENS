"""The list of all files of a repository or an archive: one line for every file, or one line for a whole skipped folder.

This file uses only the standard library, because the separate reading process needs it too.
"""

import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import Any

from app.files.archive import EntryStatus
from app.pipeline.classify import skipped_folder

MAX_LINES = 300
MAX_PATH = 160
OTHERS = "(other files)"


@dataclass(frozen=True)
class ListedFile:
    path: str
    status: EntryStatus
    reason: str = ""
    size_bytes: int = 0
    fingerprint: str = ""
    files: int = 1  # more than 1: a summary, for example of a whole folder


def shown(path: str) -> str:
    """Evaluators and people read this path, so it has only letters, numbers and a few signs."""
    return re.sub(r"[^\w./@()\[\] +-]", "?", path)[:MAX_PATH]


def _whole_folder(path: str) -> str | None:
    """"web/node_modules/react/index.js" -> "web/node_modules/"."""
    parts = PurePosixPath(path).parts
    position = skipped_folder(parts)
    return None if position is None else "/".join(parts[:position + 1]) + "/"


def _summary(path: str, group: list[ListedFile]) -> ListedFile:
    return ListedFile(path, group[0].status, group[0].reason, sum(item.size_bytes for item in group), files=sum(item.files for item in group))


def summarise(files: Iterable[ListedFile]) -> list[dict[str, Any]]:
    """Nothing disappears: the numbers of all lines together are the number of files."""
    single: list[ListedFile] = []
    folders: dict[str, list[ListedFile]] = {}
    for item in sorted(files, key=lambda item: item.path):
        folder = _whole_folder(item.path) if item.status == EntryStatus.SKIPPED else None
        if folder:
            folders.setdefault(folder, []).append(item)
        else:
            single.append(item)
    single.sort(key=lambda item: item.status != EntryStatus.ACCEPTED)  # what was read always has its own line
    lines = single[:MAX_LINES] + [_summary(folder, group) for folder, group in folders.items()]
    rest: dict[tuple[str, str], list[ListedFile]] = {}
    for item in single[MAX_LINES:]:
        rest.setdefault((item.status, item.reason), []).append(item)
    lines += [_summary(OTHERS, group) for group in rest.values()]
    return [{**asdict(line), "status": line.status.value} for line in lines]
