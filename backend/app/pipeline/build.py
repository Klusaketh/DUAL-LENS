"""Puts the steps together: collect, clean, choose, write, list.

The same files always give the same text. Both evaluators receive exactly this text, and the list of files (the
manifest) says for every single file what happened to it.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.ai.input_package import SourceSegment
from app.models import EvidencePackage, Submission
from app.models.submission import RepositorySnapshot
from app.pipeline.collect import REPOSITORY, START_LINE, UPLOAD, SourceFile, collect
from app.pipeline.facts import counted
from app.pipeline.markdown import Document, ProjectText
from app.services.redaction import Redactor
from app.services.retrieval import select_chunks

PIPELINE_VERSION = "p2"  # raise it when the same files would give another text
LABEL_CHARACTERS = 90  # the label and the fences around one block
RESERVE = 2_000  # for the sentence about the size limit, and one sentence before the evidence of every section
EVIDENCE_SHARE = 0.6  # at least this part of the limit is for the evidence itself, not for our lists
CHARACTERS_PER_TOKEN = 4  # a rough rule for English text and source code


@dataclass(frozen=True)
class Evidence:
    markdown: str
    segments: tuple[SourceSegment, ...]  # the chosen blocks, to check the quotes of the evaluators
    truncated: bool
    manifest: list[dict[str, Any]]  # one entry for every file
    summary: dict[str, Any]  # numbers and limitations


def anonymous_code(submission: Submission) -> str:
    """The name that judges and evaluators see instead of the team."""
    return _code(submission.id)


def _code(submission_id: UUID) -> str:
    return "DL-" + submission_id.hex[:10].upper()


def build(submission: Submission, snapshot: RepositorySnapshot | None, redactor: Redactor, queries: list[str], limit: int) -> Evidence:
    files = collect(submission, snapshot, redactor)
    document = Document(anonymous_code(submission), ProjectText(
        redactor.apply(submission.project_title or ""), redactor.apply(submission.project_description or ""),
        redactor.apply(submission.problem_statement or ""), redactor.apply(submission.proposed_solution or ""),
        redactor.apply(submission.tech_stack or ""),
    ), files, _limitations(submission, snapshot, files))
    segments = [segment for file in files for segment in file.segments]
    room = max(limit - len(document.render([])) - RESERVE, int(limit * EVIDENCE_SHARE))
    chosen, truncated = select_chunks(segments, queries, room, LABEL_CHARACTERS)
    if truncated:
        document.limitations.insert(0, f"The evidence is longer than the limit of {limit:,} characters. The parts that fit best to "
                                       "the words of the rubric were chosen. The list of files says what is missing.")
    markdown = document.render(chosen)
    manifest = _manifest(files, chosen)
    return Evidence(markdown, tuple(chosen), truncated, manifest, {
        "version": PIPELINE_VERSION,
        "files": sum(file.files for file in files),
        "files_read": sum(bool(file.segments) for file in files),
        "files_used": sum(entry["characters_used"] > 0 for entry in manifest),
        "characters": len(markdown),
        "estimated_tokens": -(-len(markdown) // CHARACTERS_PER_TOKEN),
        "truncated": truncated,
        "limitations": document.limitations,
    })


def _limitations(submission: Submission, snapshot: RepositorySnapshot | None, files: list[SourceFile]) -> list[str]:
    sentences = []
    has_sources = any(file.origin != UPLOAD and file.segments for file in files)
    if submission.github_url and not any(file.origin == REPOSITORY and file.segments for file in files):
        sentences.append("A code repository is linked, but no file of it was read.")
    if snapshot and snapshot.sources and not snapshot.listing:
        sentences.append("The copy of the repository is older than version 2.0 and has no list of the files that were not read.")
    if shortened := sum(file.reason.startswith("the first ") for file in files if file.segments):
        sentences.append(f"Only the beginning was read of {counted(shortened, 'long file')}.")
    if unread := sum(file.files for file in files if file.origin == UPLOAD and not file.segments):
        sentences.append(f"No text was found in {counted(unread, 'uploaded document')}.")
    if submission.demo_url:
        sentences.append("A demo is linked. Our program does not look at it.")
    if has_sources:
        sentences.append("Entry points, API definitions, libraries and packages were found with simple patterns. The lists can be incomplete.")
        sentences.append("No code was executed or installed, so nothing here shows that the program works.")
    return sentences


def _manifest(files: list[SourceFile], chosen: Iterable[SourceSegment]) -> list[dict[str, Any]]:
    used: Counter[str] = Counter()
    places: dict[str, dict[str, list[int]]] = {}
    for segment in chosen:
        used[segment.file_name] += len(segment.text)
        places.setdefault(segment.file_name, {}).setdefault(segment.segment_type, []).append(segment.number)
    return [{
        "id": f"F{number:03}",
        "path": file.path,
        "origin": file.origin,
        "category": file.category.value,
        "language": file.language,
        "status": file.status.value,
        "reason": file.reason,
        "files": file.files,
        "size_bytes": file.size_bytes,
        "fingerprint": file.fingerprint,
        "redactions": dict(file.redactions),
        "characters_read": sum(len(segment.text) for segment in file.segments),
        "characters_used": used[file.name] if file.segments else 0,
        "evidence": [_places(file, kind, numbers) for kind, numbers in places.get(file.name, {}).items()] if file.segments else [],
    } for number, file in enumerate(files, start=1)]


def processing_manifest(package: EvidencePackage) -> dict[str, Any]:
    """The content of processing_manifest.json: for every file whether the evaluators got it, and why not. No text, no
    name of a person and no removed value. The same package always gives the same content, so it has no date."""
    numbers = dict(package.summary)
    return {
        "anonymous_id": _code(package.submission_id),
        "submission_md_sha256": package.markdown_sha256,
        "pipeline_version": numbers.pop("version"),
        **numbers,
        "assets": [_asset(entry) for entry in package.manifest],
    }


def _asset(entry: dict[str, Any]) -> dict[str, Any]:
    included = entry["characters_used"] > 0
    left_out = "left out because of the size limit" if entry["characters_read"] else entry["reason"]
    return {
        **{name: entry[name] for name in ("id", "path", "origin", "category", "language")},
        "processing_status": entry["status"],
        "included": included,
        "exclusion_reason": None if included else left_out,
        "note": entry["reason"] if included and entry["reason"] else None,
        "source_references": entry["evidence"],
        **{name: entry[name] for name in (
            "files", "size_bytes", "fingerprint", "redactions", "characters_read", "characters_used")},
    }


def _places(file: SourceFile, kind: str, numbers: list[int]) -> str:
    """Pages 1, 2, 3 and 7 -> "page 1-3, 7". For source files the lines of the chosen blocks."""
    last_line = {segment.number: segment.number + segment.text.count("\n") for segment in file.segments}
    ranges: list[list[int]] = []
    for number in sorted(set(numbers)):
        end = last_line[number] if kind == START_LINE else number
        if ranges and ranges[-1][1] + 1 == number:
            ranges[-1][1] = end
        else:
            ranges.append([number, end])
    name = "line" if kind == START_LINE else kind
    return f"{name} " + ", ".join(str(first) if first == last else f"{first}-{last}" for first, last in ranges)
