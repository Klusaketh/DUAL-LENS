"""Builds the frozen input package from the database."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.ai.input_package import CriterionSpec, EvaluationInputPackage, SourceSegment
from app.ai.prompts import PROMPT_VERSION
from app.config import get_settings
from app.models import Rubric, Submission
from app.models.enums import ExtractionStatus
from app.services.injection_scanner import scan
from app.utils.hashing import canonical_json


def build_package(
    db: Session, submission: Submission, rubric: Rubric, job_id: uuid.UUID
) -> EvaluationInputPackage:
    """The same database content always gives the same package and the same hash."""
    segments, truncated = _limit_length(_all_segments(submission), get_settings().max_input_characters)
    return EvaluationInputPackage(
        job_id=job_id,
        submission_id=submission.id,
        prompt_version=PROMPT_VERSION,
        rubric_id=rubric.id,
        rubric_version=rubric.version,
        rubric_hash=rubric.content_hash or "",
        problem_statement=submission.hackathon.problem_statement,
        project_title=submission.project_title,
        project_description=submission.project_description,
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
    )


def _all_segments(submission: Submission) -> list[SourceSegment]:
    return [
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


def _limit_length(segments: list[SourceSegment], limit: int) -> tuple[list[SourceSegment], bool]:
    """Cut long submissions once, here, so both models get exactly the same text (OD-13)."""
    kept, remaining = [], limit
    for segment in segments:
        if len(segment.text) > remaining:
            if remaining > 0:
                shortened = {**segment.__dict__, "text": segment.text[:remaining]}
                kept.append(SourceSegment(**shortened))
            return kept, True
        kept.append(segment)
        remaining -= len(segment.text)
    return kept, False


def find_injection(submission: Submission) -> list[dict[str, Any]]:
    """Scan everything the team wrote, including text that was cut off."""
    sources = [
        ("project_title", None, submission.project_title),
        ("project_description", None, submission.project_description),
    ]
    sources += [(f"{s.file_name} ({s.segment_type})", s.number, s.text) for s in _all_segments(submission)]
    return [
        {"source": source, "location": location, "patterns": patterns}
        for source, location, text in sources
        if (patterns := scan(text))
    ]
