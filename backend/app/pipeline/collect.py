"""Collects every file of a project: uploaded documents, an uploaded archive and the linked repository.

Secrets and identities are removed here, file by file, before any other step sees the text.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from app.ai.input_package import SourceSegment
from app.files.archive import EntryStatus
from app.models import Submission, SubmissionFile
from app.models.enums import ExtractionStatus, FileCategory
from app.models.submission import RepositorySnapshot
from app.pipeline.classify import Category, classify
from app.pipeline.facts import defines_routes, uses_ai
from app.services.redaction import Redactor
from app.utils.filenames import make_unique

LINES_PER_SEGMENT = 30  # source files are cut into parts of this size
START_LINE = "start line"  # the label of such a part
UPLOAD, ARCHIVE, REPOSITORY = "upload", "archive", "repository"

_UPLOAD_STATUS = {
    ExtractionStatus.EXTRACTED: (EntryStatus.ACCEPTED, ""),
    ExtractionStatus.EMPTY: (EntryStatus.SKIPPED, "no text found"),
    ExtractionStatus.NEEDS_OCR: (EntryStatus.UNSUPPORTED, "only scanned pages: reading text from images (OCR) is not approved"),
    ExtractionStatus.FAILED: (EntryStatus.FAILED, "could not be read"),
    ExtractionStatus.PENDING: (EntryStatus.FAILED, "was never read"),
}


@dataclass(frozen=True)
class SourceFile:
    origin: str
    path: str  # cleaned. Files of a repository start with "repo/", files of an archive with its name
    name: str  # what evidence refers to: the path, but never the same for two files
    category: Category
    language: str
    status: EntryStatus
    reason: str
    size_bytes: int
    fingerprint: str
    files: int = 1  # more than 1: a summary, for example of a skipped folder
    redactions: tuple[tuple[str, int], ...] = ()
    segments: tuple[SourceSegment, ...] = ()

    @property
    def text(self) -> str:
        return "\n".join(segment.text for segment in self.segments)


class Collector:
    def __init__(self, redactor: Redactor):
        self._redactor = redactor
        self._names: set[str] = set()
        self.files: list[SourceFile] = []

    def _unique(self, path: str) -> str:
        """Two paths can become equal when the names of people are replaced."""
        name = make_unique(path, self._names)
        self._names.add(name)
        return name

    def _counted(self, before: Counter[str]) -> tuple[tuple[str, int], ...]:
        return tuple(sorted((self._redactor.counts - before).items()))

    def add_document(self, file: SubmissionFile) -> None:
        before = Counter(self._redactor.counts)
        status, reason = _UPLOAD_STATUS[file.extraction_status]
        path = self._redactor.apply(file.original_filename)
        name = self._unique(path)
        rows = file.segments if status == EntryStatus.ACCEPTED else []
        texts = self._redactor.apply_parts(row.content for row in rows)
        is_talk = file.category == FileCategory.PRESENTATION.value or file.original_filename.lower().endswith(".pptx")
        self.files.append(SourceFile(
            UPLOAD, path, name, Category.PRESENTATION if is_talk else Category.DOCUMENTATION, "", status, reason,
            file.size_bytes, f"sha256:{file.sha256}", redactions=self._counted(before),
            segments=tuple(SourceSegment(row.id, file.id, name, row.segment_type, row.segment_number, text)
                           for row, text in zip(rows, texts, strict=True)),
        ))

    def add_sources(self, origin: str, prefix: str, sources: dict[str, str], listing: Iterable[dict[str, Any]]) -> None:
        """Source files from a repository or an archive. `listing` names all files, `sources` has the text of some."""
        lines = {line["path"]: line for line in listing}
        for path in sorted(set(sources) - set(lines)):  # copies from before version 2.0 have no list
            lines[path] = {"path": path, "status": EntryStatus.ACCEPTED.value}
        for path, line in sorted(lines.items()):
            before = Counter(self._redactor.counts)
            clean_path = self._redactor.apply(prefix + path)
            kind = classify(path)
            text = self._redactor.apply(sources[path]) if path in sources else ""
            is_ai = kind.category == Category.BACKEND and uses_ai(text) and not defines_routes(text)
            name = self._unique(clean_path) if text else clean_path
            self.files.append(SourceFile(
                origin, clean_path, name, Category.AI if is_ai else kind.category, kind.language, EntryStatus(line["status"]), line.get("reason", ""),
                line.get("size_bytes", 0), line.get("fingerprint", ""), line.get("files", 1), self._counted(before),
                numbered_segments(name, text),
            ))


def numbered_segments(name: str, content: str) -> tuple[SourceSegment, ...]:
    lines = content.splitlines()
    return tuple(
        SourceSegment(None, None, name, START_LINE, start + 1, "\n".join(lines[start:start + LINES_PER_SEGMENT]))
        for start in range(0, len(lines), LINES_PER_SEGMENT)
    )


def collect(submission: Submission, snapshot: RepositorySnapshot | None, redactor: Redactor) -> list[SourceFile]:
    """Every file, in an order that never changes: uploads as they were uploaded, then sources by path."""
    collector = Collector(redactor)
    for file in submission.active_files:
        if file.archive:
            collector.add_sources(ARCHIVE, f"{file.original_filename}/", file.archive.sources, file.archive.listing)
        else:
            collector.add_document(file)
    if snapshot:
        collector.add_sources(REPOSITORY, "repo/", snapshot.sources, snapshot.listing or [])
    return collector.files
