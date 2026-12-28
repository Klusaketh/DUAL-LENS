"""The overview: which projects of a hackathon are similar, what was compared, and what this cannot find."""

import csv
import io
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Hackathon, SimilarityReview, StarterProject, User
from app.schemas.similarity import (
    CodeMeasure,
    Coverage,
    Level,
    NotCounted,
    SimilarityReport,
    SimilarityReviewOut,
    SimilarPair,
    SimilarProject,
    TextMeasure,
)
from app.services.report_service import csv_safe
from app.similarity.event import TEXT_KINDS, Event
from app.utils.errors import ServiceUnavailableError
from app.utils.time import utc_now

SHOWN_PAIRS = 50
LEVELS: tuple[Level, ...] = ("low", "medium", "high")
WAIT_SECONDS = 20

LIMITATIONS = (
    "Only the projects of this hackathon are compared with each other. Nothing is compared with the internet, with older "
    "hackathons or with other colleges.",
    "Text that was written again in other words, and a short program with other names, can stay unnoticed.",
    "Similar code can have good reasons: the same library, the same tutorial or the same tool.",
    "Images, videos, data and trained models are only checked for exactly equal files.",
)

_one_at_a_time = threading.BoundedSemaphore(1)  # it needs the processor for some seconds


@contextmanager
def prepared(db: Session, hackathon: Hackathon) -> Iterator[Event]:
    if not _one_at_a_time.acquire(timeout=WAIT_SECONDS):
        raise ServiceUnavailableError("Another comparison is running. Please try again in a minute.")
    try:
        yield Event(db, hackathon)
    finally:
        _one_at_a_time.release()


def _percent(value: float) -> float:
    return round(100 * min(value, 1.0), 1)


def _text_level(same_words: float, word_for_word: float, shared: int) -> Level:
    if same_words >= 0.80 or (word_for_word >= 0.40 and shared >= 30):
        return "high"
    return "medium" if same_words >= 0.50 or (word_for_word >= 0.10 and shared >= 15) else "low"


def _code_level(share: float, shared: int) -> Level:
    if share >= 0.50 and shared >= 10:
        return "high"
    return "medium" if (share >= 0.20 and shared >= 5) or shared >= 40 else "low"


def _text(event: Event, kind: str, first: int, second: int) -> TextMeasure | None:
    same_words = event.same_words(kind, first, second)
    if same_words is None:
        return None
    passages = event.passages[kind]
    word_for_word = max(passages.shares(first, second) or (0.0, 0.0))
    return TextMeasure(same_words=_percent(same_words), word_for_word=_percent(word_for_word),
                       level=_text_level(same_words, word_for_word, passages.count(first, second)))


def _code(event: Event, first: int, second: int) -> CodeMeasure | None:
    """The higher one of the two comparisons counts (app/similarity/code.py)."""
    code, structure = event.code.shares(first, second), event.structure.shares(first, second)
    if code is None and structure is None:
        return None
    by_structure = code is None or (structure is not None and max(structure) > max(code)
                                    and event.structure.count(first, second) >= 5)
    shares = (structure if by_structure else code) or (0.0, 0.0)
    shared = (event.structure if by_structure else event.code).count(first, second)
    return CodeMeasure(of_first=_percent(shares[0]), of_second=_percent(shares[1]), same_names=not by_structure,
                       level=_code_level(max(shares), shared))


def compare(event: Event, first: int, second: int, reviews: dict[tuple[uuid.UUID, uuid.UUID], SimilarityReviewOut]) -> SimilarPair:
    a, b = event.projects[first], event.projects[second]
    texts = {kind: _text(event, kind, first, second) for kind in TEXT_KINDS}
    code = _code(event, first, second)
    documents = len(event.equal_uploads(first, second))
    levels = [measure.level for measure in (*texts.values(), code) if measure] + (["high"] if documents else [])
    return SimilarPair(
        first=SimilarProject(id=a.id, title=a.title, team=a.team), second=SimilarProject(id=b.id, title=b.title, team=b.team),
        level=max(levels, key=LEVELS.index, default="low"), **texts, code=code,
        equal_documents=documents, equal_files=len(event.equal_files(first, second)), review=reviews.get((a.id, b.id)),
    )


def reviews_of(db: Session, hackathon: Hackathon) -> dict[tuple[uuid.UUID, uuid.UUID], SimilarityReviewOut]:
    rows = db.execute(select(SimilarityReview, User.full_name).join(User, User.id == SimilarityReview.reviewed_by)
                      .where(SimilarityReview.hackathon_id == hackathon.id))
    return {(row.first_id, row.second_id): SimilarityReviewOut(
        status=row.status, note=row.note, reviewer=name, reviewed_at=row.reviewed_at) for row, name in rows}


def _strength(pair: SimilarPair) -> tuple[int, float]:
    numbers = [value for text in (pair.documents, pair.presentation, pair.readme) if text
               for value in (text.same_words, text.word_for_word)]
    numbers += [pair.code.of_first, pair.code.of_second] if pair.code else []
    return LEVELS.index(pair.level), 100.0 if pair.equal_documents else max(numbers, default=0.0)


def _limitations(coverage: Coverage) -> list[str]:
    found = []
    if unknown := coverage.pairs - coverage.compared:
        found.append(f"{unknown} of {coverage.pairs} pairs could not be compared: the two projects have no text and no code of "
                     "the same kind that could be read. That does not mean 0 percent.")
    if without := coverage.projects - coverage.with_code:
        found.append(f"{without} of {coverage.projects} projects have no code that could be read.")
    if coverage.code_files > coverage.code_files_read:
        found.append(f"{coverage.code_files_read} of {coverage.code_files} code files were compared. Of a linked repository "
                     "only the most important files are read.")
    if coverage.shortened:
        found.append(f"{coverage.shortened} projects are very long. Only the first part of them was compared.")
    return [*found, *LIMITATIONS]


def similarity_report(db: Session, hackathon: Hackathon) -> SimilarityReport:
    with prepared(db, hackathon) as event:
        reviews = reviews_of(db, hackathon)
        pairs = [compare(event, first, second, reviews) for first, second in combinations(range(len(event.projects)), 2)]
        comparable = [pair for pair in pairs if pair.documents or pair.presentation or pair.readme or pair.code
                      or pair.equal_documents or pair.equal_files]
        starter = db.get(StarterProject, hackathon.id)
        coverage = Coverage(
            projects=len(event.projects), pairs=len(pairs), compared=len(comparable),
            with_text=sum(bool(project.words) for project in event.projects),
            with_code=sum(bool(project.code or project.structure) for project in event.projects),
            code_files=sum(project.code_files for project in event.projects),
            code_files_read=sum(project.code_files_read for project in event.projects),
            shortened=sum(project.shortened for project in event.projects),
        )
        not_counted = NotCounted(
            starter_project=starter.url if starter else None, starter_code=len(event.starter.code),
            common_code=len(event.code.common), common_files=len(event.common_files),
            common_passages=sum(len(shared.common) for shared in event.passages.values()),
        )
    comparable.sort(key=_strength, reverse=True)
    return SimilarityReport(
        created_at=utc_now(), coverage=coverage, not_counted=not_counted,
        levels={level: sum(pair.level == level for pair in comparable) for level in LEVELS},
        pairs=comparable[:SHOWN_PAIRS], limitations=_limitations(coverage),
    )


def as_csv(report: SimilarityReport) -> str:
    target = io.StringIO()
    writer = csv.writer(target)
    writer.writerow(["first_project", "first_team", "second_project", "second_team", "level", "documents_same_words_percent",
                     "documents_word_for_word_percent", "presentation_same_words_percent", "readme_same_words_percent",
                     "code_of_first_percent", "code_of_second_percent", "equal_documents", "equal_files", "review", "note"])
    for pair in report.pairs:
        writer.writerow([csv_safe(value) if isinstance(value, str) else "not compared" if value is None else value for value in (
            pair.first.title, pair.first.team, pair.second.title, pair.second.team, pair.level,
            pair.documents and pair.documents.same_words, pair.documents and pair.documents.word_for_word,
            pair.presentation and pair.presentation.same_words, pair.readme and pair.readme.same_words,
            pair.code and pair.code.of_first, pair.code and pair.code.of_second, pair.equal_documents, pair.equal_files,
            pair.review.status if pair.review else "open", pair.review.note if pair.review else "",
        )])
    writer.writerow([])
    writer.writerow(["A high number is a reason to look, never a proof."])
    for sentence in report.limitations:
        writer.writerow([sentence])
    return target.getvalue()
