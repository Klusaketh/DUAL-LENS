"""The frozen package of data that both evaluators receive.

"Frozen" means nobody can change it after it is built. Both adapters get the same
object, and its hash proves later that both models saw the same input. Secrets and
identities are removed before it is built (app/services/redaction.py).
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
    markdown: str  # submission.md: everything about the project that an evaluator reads (app/pipeline)
    criteria: tuple[CriterionSpec, ...]  # tuples, not lists: they cannot be changed
    segments: tuple[SourceSegment, ...]  # the blocks inside the Markdown text, to check the quotes later
    truncated: bool
    redaction_version: str = ""  # the rules that removed secrets and identities before this package was built
    pipeline_version: str = ""  # the rules that built the Markdown text

    def sha256(self) -> str:
        return sha256_text(canonical_json(asdict(self)))
