import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import AfterValidator, Field, StringConstraints, field_validator, model_validator

from app.models.enums import HackathonStatus, RubricStatus
from app.schemas.common import RequestModel, ResponseModel, Score, UtcInput, text_field
from app.schemas.users import PersonOut
from app.utils.time import utc_now


def _clean_terms(values: list[str]) -> list[str]:
    cleaned = []
    for value in values:
        value = " ".join(value.split())
        if len(value) >= 3 and value.casefold() not in {item.casefold() for item in cleaned}:
            cleaned.append(value)
    return cleaned


# Institution names hidden from the AI (OD-30). Very short terms would hide normal words.
BlindTerms = Annotated[
    list[Annotated[str, StringConstraints(max_length=200)]], Field(max_length=30), AfterValidator(_clean_terms)
]


def _must_be_future(value: datetime | None) -> datetime | None:
    if value is not None and value <= utc_now():
        raise ValueError("The deadline must be in the future")
    return value


class HackathonCreate(RequestModel):
    title: Annotated[str, text_field(3, 200)]
    description: Annotated[str, text_field(0, 5000)] = ""
    problem_statement: Annotated[str, text_field(1, 20000)]
    submission_deadline: UtcInput
    blind_terms: BlindTerms = []

    check_deadline = field_validator("submission_deadline")(_must_be_future)


class HackathonUpdate(RequestModel):
    """Only the fields that are sent are changed."""

    title: Annotated[str, text_field(3, 200)] | None = None
    description: Annotated[str, text_field(0, 5000)] | None = None
    problem_statement: Annotated[str, text_field(1, 20000)] | None = None
    submission_deadline: UtcInput | None = None
    status: HackathonStatus | None = None
    blind_terms: BlindTerms | None = None

    check_deadline = field_validator("submission_deadline")(_must_be_future)


class ActiveRubricOut(ResponseModel):
    id: uuid.UUID
    version: int
    title: str
    content_hash: str


class HackathonOut(ResponseModel):
    id: uuid.UUID
    title: str
    description: str | None
    problem_statement: str
    submission_deadline: datetime
    status: HackathonStatus
    results_released_at: datetime | None
    submissions_open: bool
    blind_terms: list[str] = []
    active_rubric: ActiveRubricOut | None = None
    created_at: datetime


class EvaluatorAssign(RequestModel):
    user_id: uuid.UUID


class EvaluatorsOut(ResponseModel):
    assigned: list[PersonOut]
    available: list[PersonOut]


class TeamCreate(RequestModel):
    name: Annotated[str, text_field(2, 120)]


class MemberAdd(RequestModel):
    email: Annotated[str, text_field(3, 320)]


class TeamMemberOut(ResponseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    member_role: str


class TeamOut(ResponseModel):
    id: uuid.UUID
    hackathon_id: uuid.UUID
    name: str
    members: list[TeamMemberOut]


# --- Rubrics -----------------------------------------------------------------


class ScoringBand(RequestModel):
    min: Score
    max: Score
    label: Annotated[str, text_field(1, 60)]
    descriptor: Annotated[str, text_field(0, 500)] = ""


class CriterionIn(RequestModel):
    criterion_key: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,49}$")]
    name: Annotated[str, text_field(1, 120)]
    description: Annotated[str, text_field(1, 2000)]
    max_score: Annotated[Decimal, Field(gt=0, le=100, multiple_of=Decimal("0.5"))]
    evaluation_guidance: Annotated[str, text_field(1, 4000)]
    scoring_bands: list[ScoringBand] | None = None


class RubricIn(RequestModel):
    title: Annotated[str, text_field(1, 200)]
    total_max_score: Decimal = Decimal("100")
    criteria: Annotated[list[CriterionIn], Field(max_length=30)]

    @field_validator("total_max_score")
    @classmethod
    def total_is_100(cls, value: Decimal) -> Decimal:
        if value != 100:
            raise ValueError("The rubric total must be 100")
        return value

    @model_validator(mode="after")
    def keys_are_unique(self) -> "RubricIn":
        keys = [criterion.criterion_key for criterion in self.criteria]
        if len(keys) != len(set(keys)):
            raise ValueError("Each criterion_key must be used only once")
        return self


class CriterionOut(ResponseModel):
    id: uuid.UUID
    criterion_key: str
    name: str
    description: str
    max_score: Score
    evaluation_guidance: str
    scoring_bands: list[dict[str, Any]] | None


class RubricOut(ResponseModel):
    id: uuid.UUID
    hackathon_id: uuid.UUID
    version: int
    title: str
    total_max_score: Score
    status: RubricStatus
    content_hash: str | None
    approved_at: datetime | None
    criteria: list[CriterionOut]
