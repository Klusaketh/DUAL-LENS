"""Two projects side by side: the equal passages, the equal code and the equal files, with their places."""

import uuid
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Hackathon
from app.schemas.similarity import EqualFile, PairDetails, Place, SharedCode, SharedPassage
from app.similarity.code import SAME_CODE, SAME_STRUCTURE, line_of, line_starts, read_tokens, same_code, same_structure
from app.similarity.event import MAX_TOKENS, MAX_WORDS, TEXT_KINDS, Event, texts_of
from app.similarity.fingerprints import Run, equal_runs, places_of
from app.similarity.projects import Project, load
from app.similarity.report import LIMITATIONS, compare, prepared, reviews_of
from app.similarity.words import PASSAGE, Words, passages, read_words
from app.utils.errors import NotFoundError

SHOWN = 30  # of every kind
MAX_SHOWN_CHARACTERS = 3000
GAP = 12  # a changed value or name does not cut a piece of equal code into two


def _shown(text: str) -> str:
    return text if len(text) <= MAX_SHOWN_CHARACTERS else text[:MAX_SHOWN_CHARACTERS] + " ..."


# --- Documents -------------------------------------------------------------------------------


def _passage(words: Words, start: int, length: int) -> Place:
    part_index, begin, _ = words.starts[start]
    last_index, _, end = words.starts[start + length - 1]
    part = words.parts[part_index]
    text = part.text[begin:end] if part_index == last_index else part.text[begin:]  # it goes on on the next page
    return Place(file=part.file, place=part.place, text=_shown(text))


def _shared_passages(event: Event, first: Project, second: Project) -> list[SharedPassage]:
    found = []
    first_texts, second_texts = texts_of(first), texts_of(second)
    for kind in TEXT_KINDS:
        a, b = read_words(first_texts[kind], MAX_WORDS), read_words(second_texts[kind], MAX_WORDS)
        ignored = event.passages[kind].not_counted
        starts = [(index, number) for index, number in enumerate(passages(a.words)) if number not in ignored]
        for run in equal_runs(a.words, b.words, starts, places_of(enumerate(passages(b.words))), PASSAGE):
            found.append(SharedPassage(words=run.length, first=_passage(a, run.first, run.length), second=_passage(b, run.second, run.length)))
    return sorted(found, key=lambda passage: -passage.words)[:SHOWN]


# --- Code ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Code:
    """All code of one project as one list. Between two files stands a sign that matches nothing."""

    names: list[str]
    structure: list[str]
    first_token: list[int]  # of every file
    files: list[tuple[str, str, list[int]]]  # path, text, where each token starts


def _code_of(project: Project, marker: str) -> _Code:
    names: list[str] = []
    structure: list[str] = []
    first_token, files = [], []
    for number, (path, text) in enumerate(project.code.items()):
        if len(names) >= MAX_TOKENS:
            break
        tokens = read_tokens(path, text)
        first_token.append(len(names))
        files.append((path, text, tokens.starts))
        separator = f"\0{marker}{number}"
        names += [*tokens.names, separator]
        structure += [*tokens.structure, separator]
    return _Code(names, structure, first_token, files)


def _region(code: _Code, start: int, length: int) -> Place:
    index = bisect_right(code.first_token, start) - 1
    path, text, starts = code.files[index]
    lines = line_starts(text)
    first = line_of(lines, starts[start - code.first_token[index]])
    last = line_of(lines, starts[start + length - 1 - code.first_token[index]])
    shown = "\n".join(text.splitlines()[first - 1:last])
    return Place(file=path, place=f"line {first}-{last}" if last > first else f"line {first}", text=_shown(shown))


def _file_of(code: _Code, position: int) -> int:
    return bisect_right(code.first_token, position)


def _joined(runs: Sequence[Run], a: _Code, b: _Code) -> list[Run]:
    """Two equal pieces that are only a few tokens apart, in the same two files, become one."""
    joined: list[Run] = []
    for run in sorted(runs, key=lambda run: run.first):
        last = joined[-1] if joined else None
        if last and _file_of(a, last.first) == _file_of(a, run.first) and _file_of(b, last.second) == _file_of(b, run.second):
            gap, other_gap = run.first - last.first - last.length, run.second - last.second - last.length
            if gap <= GAP and 0 <= other_gap <= GAP:
                joined[-1] = Run(last.first, last.second, run.first + run.length - last.first)
                continue
        joined.append(run)
    return joined


def _shared_code(event: Event, first: Project, second: Project) -> list[SharedCode]:
    a, b = _code_of(first, "a"), _code_of(second, "b")
    found: list[tuple[Run, bool]] = []
    for names, choose, size, shared in (
        (True, same_code, SAME_CODE[0], event.code), (False, same_structure, SAME_STRUCTURE[0], event.structure),
    ):
        tokens, others = (a.names, b.names) if names else (a.structure, b.structure)
        starts = [(index, number) for index, number in choose(tokens) if number not in shared.not_counted]
        runs = _joined(equal_runs(tokens, others, starts, places_of(choose(others)), size), a, b)
        found += [(run, names) for run in runs]
    longest_first = sorted(found, key=lambda item: (-item[0].length, not item[1]))
    shown: list[tuple[Run, bool]] = []
    for run, names in longest_first:
        if not any(other.first <= run.first and run.first + run.length <= other.first + other.length for other, _ in shown):
            shown.append((run, names))  # a piece inside of a longer one says nothing new
    return [SharedCode(tokens=run.length, same_names=names, first=_region(a, run.first, run.length),
                       second=_region(b, run.second, run.length)) for run, names in shown[:SHOWN]]


# --- Everything about one pair ---------------------------------------------------------------


def pair_details(db: Session, hackathon: Hackathon, first_id: uuid.UUID, second_id: uuid.UUID) -> PairDetails:
    first_id, second_id = sorted((first_id, second_id))
    with prepared(db, hackathon) as event:
        if first_id == second_id or not {first_id, second_id} <= event.places.keys():
            raise NotFoundError("Project not found.")
        first, second = load(db, hackathon.id, only=[first_id, second_id])
        i, j = event.places[first_id], event.places[second_id]
        equal = [(event.projects[i].uploads, event.projects[j].uploads, event.equal_uploads(i, j)),
                 (event.projects[i].files, event.projects[j].files, event.equal_files(i, j))]
        return PairDetails(
            pair=compare(event, i, j, reviews_of(db, hackathon)),
            passages=_shared_passages(event, first, second), code=_shared_code(event, first, second),
            equal_files=[EqualFile(first=a[key][0], second=b[key][0], size_bytes=a[key][1])
                         for a, b, keys in equal for key in keys][:SHOWN],
            limitations=list(LIMITATIONS),
        )
