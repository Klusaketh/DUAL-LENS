"""Builds the frozen input package from the database."""

import uuid
from dataclasses import replace

from typing import Any

from sqlalchemy.orm import Session, object_session
from app.models.submission import RepositorySnapshot

from app.ai.input_package import CriterionSpec, EvaluationInputPackage, SourceSegment
from app.ai.prompts import PROMPT_VERSION
from app.config import get_settings
from app.models import Rubric, Submission
from app.models.enums import ExtractionStatus
from app.services.injection_scanner import scan
from app.services.retrieval import mask_for, select_chunks
from app.utils.hashing import canonical_json


def build_package(
    db: Session, submission: Submission, rubric: Rubric, job_id: uuid.UUID
) -> EvaluationInputPackage:
    """The same database content always gives the same package and the same hash."""
    mask = mask_for(submission)
    sources = [replace(s, text=mask(s.text), file_name=mask(s.file_name)) for s in _all_segments(submission)]
    queries = [f"{c.name} {c.description} {c.evaluation_guidance}" for c in rubric.criteria]
    segments, truncated = select_chunks(sources, queries, get_settings().max_input_characters)
    return EvaluationInputPackage(
        job_id=job_id,
        submission_id=submission.id,
        prompt_version=PROMPT_VERSION,
        rubric_id=rubric.id,
        rubric_version=rubric.version,
        rubric_hash=rubric.content_hash or "",
        problem_statement=submission.hackathon.problem_statement,
        project_title=mask(submission.project_title or ""),
        project_description=mask(submission.project_description or ""),
        criteria=tuple(
            CriterionSpec(
                criterion_id=criterion.id,
                criterion_key=criterion.criterion_key,
                name=criterion.name,
                description=criterion.description,
                max_score=criterion.max_score,
                evaluation_guidance=criterion.evaluation_guidance,
                scoring_bands_json=canonical_json(criterion.scoring_bands) if criterion.scoring_bands else None,
            )
            for criterion in rubric.criteria
        ),
        segments=tuple(segments),
        truncated=truncated,
        team_problem=mask(submission.problem_statement or ""),
        proposed_solution=mask(submission.proposed_solution or ""),
        tech_stack=mask(submission.tech_stack or ""),
    )


def _all_segments(submission: Submission) -> list[SourceSegment]:
    segments = [
        SourceSegment(
            segment_id=segment.id,
            file_id=file.id,
            file_name=file.original_filename,
            segment_type=segment.segment_type,
            number=segment.segment_number,
            text=segment.content,
        )
        for file in submission.active_files
        if file.extraction_status == ExtractionStatus.EXTRACTED
        for segment in file.segments
    ]

    db = object_session(submission)
    snapshot = db.get(RepositorySnapshot, submission.id) if db else None
    if snapshot:
        for path, content in sorted(snapshot.sources.items()):
            lines = content.splitlines()
            for start in range(0, len(lines), 30):
                segments.append(SourceSegment(None, None, f"repo/{path}", "start line", start + 1,
                                              "\n".join(lines[start:start + 30])))
    return segments


def find_injection(submission: Submission) -> list[dict[str, Any]]:
    """Scan everything the team wrote, including text that was cut off."""
    sources = [
        ("project_title", None, submission.project_title),
        ("project_description", None, submission.project_description),
        ("problem_statement", None, submission.problem_statement or ""),
        ("proposed_solution", None, submission.proposed_solution or ""),
        ("tech_stack", None, submission.tech_stack or ""),
    ]
    mask = mask_for(submission)
    sources += [(f"{mask(s.file_name)} ({s.segment_type})", s.number, s.text) for s in _all_segments(submission)]
    return [
        {"source": source, "location": location, "patterns": patterns}
        for source, location, text in sources
        if (patterns := scan(text))
    ]
