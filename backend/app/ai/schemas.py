"""The exact structure each AI model must return."""

from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema

# The model writes a normal JSON number; we read it as an exact Decimal.
JsonNumber = Annotated[Decimal, WithJsonSchema({"type": "number"})]


class StrictModel(BaseModel):
    # extra="forbid": an unexpected field (e.g. "provider") makes the output invalid.
    model_config = ConfigDict(extra="forbid")


class EvidenceItem(StrictModel):
    source_file: str = Field(description="Exact file name from the segment label")
    location: int = Field(ge=1, description="Page, slide or paragraph number from the segment label")
    excerpt: str = Field(
        min_length=20, max_length=500, description="Text copied word for word from that segment, 20-500 characters"
    )


class CriterionResult(StrictModel):
    criterion_id: str = Field(description="criterion_id exactly as written in the rubric")
    score: JsonNumber = Field(description="Between 0 and maximum_score, in steps of 0.5")
    maximum_score: JsonNumber = Field(description="Maximum score copied from the rubric")
    # No min_length here: a missing quote gets its own error code (EVIDENCE_MISSING).
    evidence: list[EvidenceItem] = Field(description="Supporting quotes, empty only for zero with insufficient evidence")
    feedback: str = Field(min_length=1, description="Why this score was given")


class ModelEvaluationOutput(StrictModel):
    rubric_version: int
    criteria: list[CriterionResult] = Field(description="Every rubric criterion exactly once")
    total_score: JsonNumber = Field(description="Sum of all criterion scores")
    strengths: list[str]
    weaknesses: list[str]
    recommendations: list[str]
    limitations: list[str] = Field(description="What could not be judged from the provided text")


# Both providers support only a subset of JSON Schema. These rules are left out of the
# request and checked by our own validator afterwards.
_UNSUPPORTED_KEYWORDS = {"title", "minimum", "maximum", "minLength", "maxLength", "minItems"}


def provider_json_schema() -> dict[str, Any]:
    """The same JSON schema for OpenAI and Anthropic."""

    def clean(node: Any, is_property_map: bool = False) -> Any:
        if isinstance(node, list):
            return [clean(item) for item in node]
        if not isinstance(node, dict):
            return node
        return {
            key: clean(value, is_property_map=key in ("properties", "$defs"))
            for key, value in node.items()
            if is_property_map or key not in _UNSUPPORTED_KEYWORDS
        }

    return clean(ModelEvaluationOutput.model_json_schema())
