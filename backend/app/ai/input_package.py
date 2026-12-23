"""The frozen package of data that both evaluators receive.

"Frozen" means nobody can change it after it is built. Both adapters get the same
object, and its hash proves later that both models saw the same input.
"""

from dataclasses import asdict, dataclass
from decimal import Decimal
from uuid import UUID

from app.utils.hashing import canonical_json, sha256_text


@dataclass(frozen=True)
class CriterionSpec:
    criterion_id: UUID  # database ID, not sent to the models
    criterion_key: str
    name: str
    description: str
    max_score: Decimal
    evaluation_guidance: str
    scoring_bands_json: str | None  # JSON text, because a list could be changed


@dataclass(frozen=True)
class SourceSegment:
    segment_id: UUID | None  # database IDs, not sent to the models
    file_id: UUID | None
    file_name: str
    segment_type: str
    number: int
    text: str


@dataclass(frozen=True)
class EvaluationInputPackage:
    job_id: UUID
    submission_id: UUID
    prompt_version: str
    rubric_id: UUID
    rubric_version: int
    rubric_hash: str
    problem_statement: str
    project_title: str
    project_description: str
    criteria: tuple[CriterionSpec, ...]  # tuples, not lists: they cannot be changed
    segments: tuple[SourceSegment, ...]
    truncated: bool
    # Written by the team (Phase 2.5). Empty when the team left them out.
    team_problem: str = ""
    proposed_solution: str = ""
    tech_stack: str = ""

    def sha256(self) -> str:
        return sha256_text(canonical_json(asdict(self)))
