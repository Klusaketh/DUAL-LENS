"""Similarity check inside one hackathon (OD-37). For investigation, never proof.

Two separate measures, both plain deterministic Python (no AI, no extra provider):
- Documents: TF-IDF cosine similarity of the project text (title, description, documents).
  Words of the problem statement are left out, because every team repeats them.
- Code: share of identical 5-token sequences (Jaccard) between repository snapshots.
  Common boilerplate (licences, lock files, configuration) is not compared.

The result is shown only to organizers and admins. It never changes a score or a decision.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import PurePosixPath

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Hackathon, Submission
from app.models.enums import ExtractionStatus, RepositoryStatus, SubmissionStatus
from app.services.repository_service import latest_snapshot

WORD = re.compile(r"[a-z][a-z0-9]{2,}")
CODE_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]")
SHINGLE = 5
PASSAGE = 8
STOP_WORDS = frozenset(
    "the and for with that this from are was were has have had our their they them its can will not but "
    "all any one two three each into more than when which who what where how also only such then there "
    "these those been being about over after before under very most some other used uses using use".split()
)
CODE_SKIPPED = {".md", ".txt", ".rst", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".lock"}
DOCUMENT_LEVELS = ((0.80, "high"), (0.50, "medium"))
CODE_LEVELS = ((0.50, "high"), (0.20, "medium"))
SHOWN_PAIRS = 25


@dataclass(frozen=True)
class Entry:
    submission_id: str
    title: str
    team_name: str
    anonymous_code: str
    words: Counter[str]
    tokens: tuple[str, ...]  # every word in reading order, to find shared passages
    passages: frozenset[int]  # hashes of all 8-word sequences
    code: frozenset[int]


def _words(text: str, ignored: frozenset[str]) -> Counter[str]:
    return Counter(w for w in WORD.findall(text.casefold()) if w not in STOP_WORDS and w not in ignored)


def _grams(tokens: tuple[str, ...], size: int) -> list[int]:
    return [hash(tokens[i:i + size]) for i in range(len(tokens) - size + 1)]


def _shared_passages(first: Entry, second: Entry, common: set[int]) -> list[str]:
    """Runs of at least 8 words that appear word for word in both projects."""
    covered = [False] * len(first.tokens)
    for start, gram in enumerate(_grams(first.tokens, PASSAGE)):
        if gram in second.passages and gram not in common:
            covered[start:start + PASSAGE] = [True] * PASSAGE
    runs, current = [], []
    for token, is_covered in zip(first.tokens, covered):
        if is_covered:
            current.append(token)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    runs.sort(key=len, reverse=True)
    return [" ".join(run)[:300] for run in runs[:3]]


def _code_shingles(files: list[tuple[str, str]]) -> frozenset[int]:
    shingles: set[int] = set()
    for path, content in files:
        if PurePosixPath(path).suffix.lower() in CODE_SKIPPED:
            continue
        tokens = CODE_TOKEN.findall(content)
        shingles.update(hash(tuple(tokens[i:i + SHINGLE])) for i in range(len(tokens) - SHINGLE + 1))
    return frozenset(shingles)


def _entry(db: Session, submission: Submission, ignored: frozenset[str]) -> Entry:
    texts = [submission.project_title, submission.project_description]
    texts += [
        segment.content
        for file in submission.active_files
        if file.extraction_status == ExtractionStatus.EXTRACTED
        for segment in file.segments
    ]
    snapshot = latest_snapshot(db, submission.id)
    files = (
        [(file.path, file.content) for file in snapshot.files]
        if snapshot and snapshot.status == RepositoryStatus.CAPTURED else []
    )
    text = "\n".join(texts)
    tokens = tuple(re.findall(r"[a-z0-9]+", text.casefold()))
    return Entry(
        str(submission.id), submission.project_title, submission.team.name, submission.anonymous_code,
        _words(text, ignored), tokens, frozenset(_grams(tokens, PASSAGE)), _code_shingles(files),
    )


def _tf_idf(entries: list[Entry]) -> list[dict[str, float]]:
    documents = len(entries)
    frequency = Counter(word for entry in entries for word in entry.words)
    vectors = []
    for entry in entries:
        vector = {
            word: (1 + math.log(count)) * (math.log((1 + documents) / (1 + frequency[word])) + 1)
            for word, count in entry.words.items()
        }
        length = math.sqrt(sum(value * value for value in vector.values())) or 1.0
        vectors.append({word: value / length for word, value in vector.items()})
    return vectors


def _cosine(first: dict[str, float], second: dict[str, float]) -> float:
    if len(first) > len(second):
        first, second = second, first
    return sum(value * second.get(word, 0.0) for word, value in first.items())


def _level(value: float | None, levels: tuple[tuple[float, str], ...]) -> str:
    if value is None:
        return "none"
    return next((name for limit, name in levels if value >= limit), "low")


def similarity_report(db: Session, hackathon: Hackathon) -> dict:
    submissions = list(db.scalars(
        select(Submission)
        .where(Submission.hackathon_id == hackathon.id, Submission.status != SubmissionStatus.DRAFT)
        .order_by(Submission.anonymous_code)
    ))
    ignored = frozenset(_words(hackathon.problem_statement, frozenset()))
    entries = [_entry(db, submission, ignored) for submission in submissions]
    # A passage in at least three projects and in more than half of them is boilerplate (a template).
    passage_counts = Counter(gram for entry in entries for gram in entry.passages)
    common = {gram for gram, count in passage_counts.items() if count >= 3 and count > len(entries) / 2}
    vectors = _tf_idf(entries)

    pairs = []
    for (i, first), (j, second) in combinations(enumerate(entries), 2):
        document = round(_cosine(vectors[i], vectors[j]), 3)
        code = None
        if first.code and second.code:
            code = round(len(first.code & second.code) / len(first.code | second.code), 3)
        shared = _shared_passages(first, second, common)
        pairs.append({
            "submission_a": _side(first),
            "submission_b": _side(second),
            "document_similarity": document,
            "document_level": _level(document, DOCUMENT_LEVELS),
            "code_similarity": code,
            "code_level": _level(code, CODE_LEVELS),
            "shared_passages": shared,
        })
    pairs.sort(key=lambda pair: max(pair["document_similarity"], pair["code_similarity"] or 0), reverse=True)
    return {
        "hackathon_id": str(hackathon.id),
        "submissions_compared": len(entries),
        "repositories_compared": sum(1 for entry in entries if entry.code),
        "pairs": pairs[:SHOWN_PAIRS],
        "method": "TF-IDF cosine on documents (problem-statement words removed); "
                  "Jaccard of 5-token sequences on repository code.",
        "notice": "For investigation, not proof. Similar text can have innocent reasons "
                  "(shared templates, libraries, the same tutorial). Talk to the teams before any conclusion.",
    }


def _side(entry: Entry) -> dict:
    return {
        "submission_id": entry.submission_id, "project_title": entry.title,
        "team_name": entry.team_name, "anonymous_code": entry.anonymous_code,
    }
