"""All projects of one hackathon, prepared for the comparison: numbers instead of texts."""

import re
import uuid
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import combinations

from sqlalchemy.orm import Session

from app.models import Hackathon, Rubric
from app.similarity.code import read_tokens, same_code, same_structure
from app.similarity.projects import Part, Project, load, load_starter
from app.similarity.words import MIN_WORDS, cosine, important, passages, read_words, vectors

TEXT_KINDS = ("documents", "presentation", "readme")
MAX_WORDS = 30_000  # of one kind of text of one project
MAX_TOKENS = 60_000  # of the code of one project
# In at least three projects and in more than half of them: a common template, not a copy.
COMMON_FROM = 3
# READMEs that a tool writes. Two teams with the same tool have the same text.
_TOOL_README = re.compile(
    r"bootstrapped with \[|This template provides a minimal setup to get|generated with \[Angular CLI\]|^A new Flutter project\.",
    re.MULTILINE)


@dataclass
class Compared:
    """One project without its texts."""

    id: uuid.UUID
    title: str
    team: str
    words: dict[str, Counter[str]] = field(default_factory=dict)
    passages: dict[str, set[int]] = field(default_factory=dict)
    code: set[int] = field(default_factory=set)
    structure: set[int] = field(default_factory=set)
    files: dict[str, tuple[str, int]] = field(default_factory=dict)
    uploads: dict[str, tuple[str, int]] = field(default_factory=dict)
    code_files: int = 0
    code_files_read: int = 0
    shortened: bool = False


def texts_of(project: Project) -> dict[str, Sequence[Part]]:
    readme = [part for part in project.readme if not _TOOL_README.search(part.text)]
    return {"documents": project.documents, "presentation": project.presentation, "readme": readme}


def _prepare(project: Project, ignored_words: frozenset[str]) -> Compared:
    result = Compared(project.id, project.title, project.team, files=project.equal_files, uploads=project.uploads,
                      code_files=project.code_files, code_files_read=len(project.code))
    for kind, parts in texts_of(project).items():
        words = read_words(parts, MAX_WORDS).words
        result.shortened |= len(words) >= MAX_WORDS
        if len(words) >= MIN_WORDS:
            result.words[kind] = important(words, ignored_words)
            result.passages[kind] = set(passages(words))
    count = 0
    for path, text in project.code.items():
        if count >= MAX_TOKENS:
            result.shortened = True
            break
        tokens = read_tokens(path, text)
        count += len(tokens.names)
        result.code.update(number for _, number in same_code(tokens.names))
        result.structure.update(number for _, number in same_structure(tokens.structure))
    return result


class Shared:
    """How many numbers every two projects share, without the ignored and the common ones."""

    def __init__(self, sets: Sequence[set[int]], ignored: Iterable[int] = ()):
        counts = Counter(number for numbers in sets for number in numbers)
        projects = sum(bool(numbers) for numbers in sets)
        self.common = {number for number, count in counts.items() if count >= COMMON_FROM and count > projects / 2}
        self.not_counted = self.common | set(ignored)
        self.sizes = [len(numbers - self.not_counted) for numbers in sets]
        owners: dict[int, list[int]] = {}
        for index, numbers in enumerate(sets):
            for number in numbers:
                if counts[number] > 1 and number not in self.not_counted:
                    owners.setdefault(number, []).append(index)
        self._pairs: Counter[tuple[int, int]] = Counter()
        for group in owners.values():
            self._pairs.update(combinations(group, 2))

    def count(self, first: int, second: int) -> int:
        return self._pairs[first, second]

    def shares(self, first: int, second: int) -> tuple[float, float] | None:
        """(part of the first project that is in the second one, the other way round)."""
        if not self.sizes[first] or not self.sizes[second]:
            return None
        shared = self.count(first, second)
        return shared / self.sizes[first], shared / self.sizes[second]


class Event:
    def __init__(self, db: Session, hackathon: Hackathon):
        rubric = db.get(Rubric, hackathon.active_rubric_id) if hackathon.active_rubric_id else None
        given = [hackathon.title, hackathon.description or "", hackathon.problem_statement]
        given += [f"{c.name} {c.description} {c.evaluation_guidance}" for c in rubric.criteria] if rubric else []
        starter = load_starter(db, hackathon.id)
        given += [part.text for part in starter.readme] if starter else []  # many teams keep this text
        given_words = [read_words([Part("", "", text)], MAX_WORDS).words for text in given]
        ignored_words = frozenset(word for words in given_words for word in important(words))
        self.starter = _prepare(starter, frozenset()) if starter else Compared(hackathon.id, "", "")
        self.projects = [_prepare(project, ignored_words) for project in load(db, hackathon.id)]
        self.places = {project.id: index for index, project in enumerate(self.projects)}

        ignored = {number for words in given_words for number in passages(words)}
        self.code = Shared([project.code for project in self.projects], self.starter.code)
        self.structure = Shared([project.structure for project in self.projects], self.starter.structure)
        self.passages = {kind: Shared([project.passages.get(kind, set()) for project in self.projects], ignored) for kind in TEXT_KINDS}
        self._vectors = {kind: vectors([project.words.get(kind, Counter()) for project in self.projects]) for kind in TEXT_KINDS}
        files = Counter(key for project in self.projects for key in project.files)
        self.common_files = {key for key, count in files.items() if count >= COMMON_FROM and count > len(self.projects) / 2}
        self.files_not_counted = self.common_files | set(self.starter.files)

    def same_words(self, kind: str, first: int, second: int) -> float | None:
        if any(kind not in self.projects[index].words for index in (first, second)):
            return None
        return cosine(self._vectors[kind][first], self._vectors[kind][second])

    def equal_files(self, first: int, second: int) -> list[str]:
        """Fingerprints of files that are equal byte by byte."""
        shared = self.projects[first].files.keys() & self.projects[second].files.keys()
        return sorted(shared - self.files_not_counted)

    def equal_uploads(self, first: int, second: int) -> list[str]:
        return sorted(self.projects[first].uploads.keys() & self.projects[second].uploads.keys())
