"""Builds the frozen input package from the database.

The order matters: read everything the team wrote, remove secrets and identities, choose the
evidence, write submission.md, check once more, freeze. Both evaluators receive exactly this package.
"""

import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session, object_session

from app.ai.input_package import CriterionSpec, EvaluationInputPackage
from app.ai.prompts import PROMPT_VERSION
from app.config import get_settings
from app.models import Rubric, Submission
from app.models.enums import ExtractionStatus
from app.models.submission import RepositorySnapshot
from app.pipeline.build import PIPELINE_VERSION, Evidence, build
from app.pipeline.collect import numbered_segments
from app.services.injection_scanner import scan
from app.services.redaction import (
    REDACTION_VERSION,
    SECRET_KINDS,
    RedactionError,
    has_known_secret,
    redactor_for,
    remove_secrets,
)
from app.utils.hashing import canonical_json

MAX_LISTED_SOURCES = 20


@dataclass(frozen=True)
class BuiltPackage:
    package: EvaluationInputPackage
    evidence: Evidence
    redaction: dict[str, Any]  # numbers and cleaned file names, never a removed value


def build_package(db: Session, submission: Submission, rubric: Rubric, job_id: uuid.UUID) -> BuiltPackage:
    """The same database content always gives the same package and the same hash.

    Raises RedactionError when the text cannot be cleaned. Then nothing may be sent.
    """
    redactor = redactor_for(submission)
    queries = [f"{c.name} {c.description} {c.evaluation_guidance}" for c in rubric.criteria]
    evidence = build(submission, db.get(RepositorySnapshot, submission.id), redactor, queries, get_settings().max_input_characters)
    package = EvaluationInputPackage(
        job_id=job_id,
        submission_id=submission.id,
        prompt_version=PROMPT_VERSION,
        rubric_id=rubric.id,
        rubric_version=rubric.version,
        rubric_hash=rubric.content_hash or "",
        # Written by the organizer: no identities to hide, but a secret can be there by mistake.
        problem_statement=remove_secrets(submission.hackathon.problem_statement),
        project_title=redactor.apply(submission.project_title or ""),
        markdown=evidence.markdown,
        criteria=tuple(
            CriterionSpec(
                criterion_id=criterion.id,
                criterion_key=criterion.criterion_key,
                name=criterion.name,
                description=remove_secrets(criterion.description),
                max_score=criterion.max_score,
                evaluation_guidance=remove_secrets(criterion.evaluation_guidance),
                scoring_bands_json=canonical_json(criterion.scoring_bands) if criterion.scoring_bands else None,
            )
            for criterion in rubric.criteria
        ),
        segments=evidence.segments,
        truncated=evidence.truncated,
        redaction_version=REDACTION_VERSION,
        pipeline_version=PIPELINE_VERSION,
    )
    _refuse_known_secrets(package)
    return BuiltPackage(package, evidence, {**redactor.summary(), "status": "done", "sources": _with_secrets(evidence)})


def _with_secrets(evidence: Evidence) -> list[str]:
    """The cleaned names of the files in which a secret was found."""
    return [entry["path"] for entry in evidence.manifest if set(entry["redactions"]) & set(SECRET_KINDS)][:MAX_LISTED_SOURCES]


def _refuse_known_secrets(package: EvaluationInputPackage) -> None:
    """A second look at the finished package. A mistake above must stop here, not at the provider."""
    texts = [package.problem_statement, package.project_title, package.markdown]
    texts += [text or "" for c in package.criteria
              for text in (c.name, c.description, c.evaluation_guidance, c.scoring_bands_json)]
    if any(has_known_secret(text) for text in texts):
        raise RedactionError("A secret is still in the evaluation package.")


def find_injection(submission: Submission) -> list[dict[str, Any]]:
    """Scan everything the team wrote, including text that was cut off. Only names of patterns are returned."""
    redactor = redactor_for(submission)
    db = object_session(submission)
    snapshot = db.get(RepositorySnapshot, submission.id) if db else None
    sources: list[tuple[str, int | None, str]] = [
        ("project_title", None, submission.project_title),
        ("project_description", None, submission.project_description),
        ("problem_statement", None, submission.problem_statement or ""),
        ("proposed_solution", None, submission.proposed_solution or ""),
        ("tech_stack", None, submission.tech_stack or ""),
    ]
    folders = [("repo", snapshot.sources, snapshot.listing or [])] if snapshot else []
    for file in submission.active_files:
        name = redactor.apply(file.original_filename)
        sources.append((f"{name} (file name)", None, _as_words(file.original_filename)))
        if file.archive:
            folders.append((name, file.archive.sources, file.archive.listing))
        elif file.extraction_status == ExtractionStatus.EXTRACTED:
            sources += [(f"{name} ({row.segment_type})", row.segment_number, row.content) for row in file.segments]
    for folder, texts, listing in folders:
        for path, content in sorted(texts.items()):
            name = redactor.apply(f"{folder}/{path}")
            sources += [(f"{s.file_name} ({s.segment_type})", s.number, s.text) for s in numbered_segments(name, content)]
        sources += [(f"{redactor.apply(folder + '/' + path)} (file name)", None, _as_words(path))
                    for path in sorted({*texts, *(line["path"] for line in listing)})]
    return [
        {"source": source, "location": location, "patterns": patterns}
        for source, location, text in sources
        if (patterns := scan(text))
    ]


def _as_words(path: str) -> str:
    """The evaluators see the names of all files, so an instruction could hide in one: "ignore_the_rubric.md"."""
    return re.sub(r"[_./()-]+", " ", path)
