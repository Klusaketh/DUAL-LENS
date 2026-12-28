"""Only allow configured model identifiers. Selecting a model never selects its credentials."""
from decimal import Decimal
from typing import Literal

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import EventModels, Evaluation, EvaluationJob, Hackathon, ModelRate, Submission
from app.models.enums import AIProvider
from app.schemas.common import RequestModel
from app.utils.errors import InvalidStateError, RequestValidationFailed


class Selection(RequestModel):
    model_a: str = Field(min_length=1, max_length=120)
    model_b: str = Field(min_length=1, max_length=120)


class Price(RequestModel):
    slot: Literal["A", "B"]
    model: str = Field(min_length=1, max_length=120)
    incoming: Decimal = Field(ge=0, max_digits=14, decimal_places=6, allow_inf_nan=False)
    outgoing: Decimal = Field(ge=0, max_digits=14, decimal_places=6, allow_inf_nan=False)


def available(settings: Settings) -> dict[str, list[str]]:
    if settings.ai_mode == "mock":
        return {"A": ["mock-openai"], "B": ["mock-claude"]}
    return {
        "A": list(dict.fromkeys([settings.openai_model_id, *settings.allowed_models_a])),
        "B": list(dict.fromkeys([settings.anthropic_model_id, *settings.allowed_models_b])),
    }


def started(db: Session, event: Hackathon) -> bool:
    return db.scalar(select(EvaluationJob.id).join(Submission)
                     .where(Submission.hackathon_id == event.id).limit(1)) is not None


def pick(db: Session, event: Hackathon, choice: Selection | None = None) -> EventModels:
    """The settings endpoint and the first job take the same event lock."""
    event = db.get_one(Hackathon, event.id, with_for_update=True, populate_existing=True)
    settings = get_settings()
    choices = available(settings)
    row = db.get(EventModels, event.id, populate_existing=True)
    if choice and started(db, event):
        raise InvalidStateError("Model selection is locked after the first job.")
    if row is None:
        a, b = choices["A"][0], choices["B"][0]
        if not choice and started(db, event):
            # Old events may predate the selection table. Never silently change their provider models.
            for provider, model in db.execute(
                select(Evaluation.provider, Evaluation.model_id).join(Submission, Submission.id == Evaluation.submission_id)
                .where(Submission.hackathon_id == event.id).distinct()
            ):
                if model != (a if provider == AIProvider.OPENAI else b):
                    raise InvalidStateError("The configured models differ from earlier evaluations.")
        row = EventModels(hackathon_id=event.id, model_a=a, model_b=b, mode=settings.ai_mode)
        db.add(row)
    if choice:
        row.model_a, row.model_b, row.mode = choice.model_a, choice.model_b, settings.ai_mode
    if row.mode != settings.ai_mode or row.model_a not in choices["A"] or row.model_b not in choices["B"]:
        raise InvalidStateError("The selected models must be on the server allowlist for this mode.")
    db.flush()
    return row


def for_job(db: Session, job: EvaluationJob) -> Settings:
    settings = get_settings()
    row = db.get(EventModels, job.submission.hackathon_id)
    if not row:  # jobs queued before this migration
        return settings
    allowed = available(settings)
    if row.mode != settings.ai_mode or row.model_a not in allowed["A"] or row.model_b not in allowed["B"]:
        raise InvalidStateError("The event models are unavailable. Check the server configuration.")
    return settings.model_copy(update={"openai_model_id": row.model_a, "anthropic_model_id": row.model_b})


def rate_history(db: Session) -> list[ModelRate]:
    return list(db.scalars(select(ModelRate).order_by(ModelRate.created_at.desc(), ModelRate.id.desc())))


def recorded_cost(history: list[ModelRate], evaluation: Evaluation) -> Decimal | None:
    """Apply the USD rate in effect at the time of the call, never a later rate."""
    if evaluation.input_tokens is None or evaluation.output_tokens is None or evaluation.model_id.startswith("mock-"):
        return None
    slot = "A" if evaluation.provider == AIProvider.OPENAI else "B"
    for rate in history:
        if rate.slot == slot and rate.model == evaluation.model_id and rate.created_at <= evaluation.created_at:
            return (evaluation.input_tokens * rate.incoming + evaluation.output_tokens * rate.outgoing) / Decimal(1_000_000)
    prices = get_settings().model_prices_usd.get(f"{evaluation.provider.value}:{evaluation.model_id}")
    if not prices or any(not n.is_finite() or n < 0 for n in prices):
        return None
    return (evaluation.input_tokens * prices[0] + evaluation.output_tokens * prices[1]) / Decimal(1_000_000)
