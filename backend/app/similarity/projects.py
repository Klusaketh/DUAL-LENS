"""What is compared of every project of one hackathon."""

import re
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from itertools import groupby
from pathlib import PurePosixPath

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.files.archive import EntryStatus
from app.models import RepositorySnapshot, StarterProject, Submission, SubmissionFile
from app.models.enums import ExtractionStatus, FileCategory, SubmissionStatus
from app.pipeline.classify import Category, classify
from app.services.redaction import clean_together, remove_secrets
from app.utils.errors import InvalidStateError

MAX_PROJECTS = 200
LOADED_TOGETHER = 20
MIN_FILE_BYTES = 200  # smaller files are often equal by chance
CODE = {Category.BACKEND, Category.FRONTEND, Category.DATABASE, Category.AI, Category.TESTS}

# Files that a tool writes into every new project. They are the same everywhere.
_FROM_A_TOOL = re.compile(
    r"(?:^|/)(?:(?:manage|wsgi|asgi|setup|conftest)\.py|(?:reportwebvitals|setuptests|serviceworker|registerserviceworker)\.[jt]sx?"
    r"|[\w.-]+\.config\.[cm]?[jt]s|[\w.-]*-env\.d\.ts|main(?:activity|application)\.(?:java|kt)|(?:app|scene)delegate\.swift"
    r"|generatedpluginregistrant\.\w+|(?:gulpfile|gruntfile|karma\.conf)\.js|favicon\.\w+|logo(?:192|512)?\.(?:png|svg)|(?:vite|react|next|vercel|globe|window|file)\.svg"
    r"|robots\.txt|manifest\.json|\.git(?:ignore|attributes)|gradlew(?:\.bat)?|gradle-wrapper\.\w+|ic_launcher[\w-]*\.\w+)$")


@dataclass(frozen=True)
class Part:
    """A piece of text and where it stands."""

    file: str
    place: str  # "page 3", or empty
    text: str


@dataclass
class Project:
    id: uuid.UUID
    title: str
    team: str
    documents: list[Part] = field(default_factory=list)
    presentation: list[Part] = field(default_factory=list)
    readme: list[Part] = field(default_factory=list)
    code: dict[str, str] = field(default_factory=dict)
    code_files: int = 0  # all files with code that exist, also the ones that were not read
    equal_files: dict[str, tuple[str, int]] = field(default_factory=dict)  # fingerprint -> (path, size)
    uploads: dict[str, tuple[str, int]] = field(default_factory=dict)

    def add_sources(self, prefix: str, sources: dict[str, str], listing: list[dict]) -> None:
        read = {path: text for path, text in sources.items() if not _FROM_A_TOOL.search(path.lower())}
        for path, text in sorted(read.items()):
            if PurePosixPath(path).name.lower().startswith("readme"):
                self.readme.append(Part(prefix + path, "", text))
            elif classify(path).category in CODE:
                self.code[prefix + path] = text
        for line in listing or [{"path": path} for path in sources]:
            path = line["path"]
            if line.get("files", 1) != 1 or path.endswith("/") or _FROM_A_TOOL.search(path.lower()):
                continue
            kind = classify(path)
            if kind.status == EntryStatus.SKIPPED:  # installed, generated or licence files
                continue
            self.code_files += kind.category in CODE
            if line.get("fingerprint") and line.get("size_bytes", 0) >= MIN_FILE_BYTES:
                self.equal_files.setdefault(line["fingerprint"], (prefix + path, line["size_bytes"]))


def _project(submission: Submission, snapshot: RepositorySnapshot | None) -> Project:
    project = Project(submission.id, submission.project_title, submission.team.name)
    project.documents = [Part(name, "", text) for name, text in (
        ("Project description", submission.project_description), ("Proposed solution", submission.proposed_solution)) if text]
    for file in submission.active_files:
        if file.purged_at:
            continue
        project.uploads[f"sha256:{file.sha256}"] = (file.original_filename, file.size_bytes)
        if file.archive:
            project.add_sources(f"{file.original_filename}/", file.archive.sources, file.archive.listing)
        elif file.extraction_status == ExtractionStatus.EXTRACTED:
            is_talk = file.category == FileCategory.PRESENTATION.value or file.original_filename.lower().endswith(".pptx")
            parts = [Part(file.original_filename, f"{row.segment_type} {row.segment_number}", row.content) for row in file.segments]
            (project.presentation if is_talk else project.documents).extend(parts)
    if snapshot:
        project.add_sources("repo/", snapshot.sources, snapshot.listing)
    return project


def _without_secrets(project: Project) -> Project:
    """Every file is cleaned as a whole, before anything is compared. In a piece alone, nothing would say that
    its first word is a password."""
    def clean(parts: Sequence[Part]) -> list[Part]:
        files = [list(group) for _, group in groupby(parts, key=lambda part: part.file)]
        return [replace(part, text=text) for file in files
                for part, text in zip(file, clean_together(part.text for part in file), strict=True)]

    return replace(project, documents=clean(project.documents), presentation=clean(project.presentation),
                   readme=clean(project.readme), code={path: remove_secrets(text) for path, text in project.code.items()})


def load(db: Session, hackathon_id: uuid.UUID, only: list[uuid.UUID] | None = None) -> Iterator[Project]:
    """One project after the other, so that their texts are not all in the memory at the same time. Without secrets."""
    ids = list(db.scalars(
        select(Submission.id).where(Submission.hackathon_id == hackathon_id, Submission.status != SubmissionStatus.DRAFT)
        .order_by(Submission.id).limit(MAX_PROJECTS + 1)))
    if len(ids) > MAX_PROJECTS:
        raise InvalidStateError(f"The comparison is limited to hackathons with up to {MAX_PROJECTS} projects.")
    if only is not None:
        ids = [item for item in ids if item in only]
    for start in range(0, len(ids), LOADED_TOGETHER):
        group = ids[start:start + LOADED_TOGETHER]
        snapshots = {row.submission_id: row for row in db.scalars(
            select(RepositorySnapshot).where(RepositorySnapshot.submission_id.in_(group)))}
        submissions = db.scalars(select(Submission).where(Submission.id.in_(group)).order_by(Submission.id).options(
            selectinload(Submission.team), selectinload(Submission.files).selectinload(SubmissionFile.segments),
            selectinload(Submission.files).selectinload(SubmissionFile.archive),
        )).all()
        db.commit()  # the comparison takes some seconds, and the database must not wait for it
        for submission in submissions:
            yield _without_secrets(_project(submission, snapshots.get(submission.id)))


def load_starter(db: Session, hackathon_id: uuid.UUID) -> Project | None:
    starter = db.get(StarterProject, hackathon_id)
    if starter is None:
        return None
    project = Project(hackathon_id, "Starter project", "")
    project.add_sources("starter/", starter.sources, starter.listing)
    return _without_secrets(project)
