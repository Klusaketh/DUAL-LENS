"""Management of evaluator settings and isolated local studies."""
from uuid import UUID

from fastapi import APIRouter

from app.api.deps import Db, IdempotencyKey
from app.config import get_settings
from app.models import EventModels, ModelRate
from app.security.permissions import AdminUser, EvaluatorUser, get_visible_hackathon, get_visible_submission
from app.services import audit_service, model_options, studies
from app.services.manual_review_service import can_finalize, get_review
from app.utils.errors import InvalidStateError, RequestValidationFailed

router = APIRouter(prefix="/studies", tags=["Model settings and studies"])


@router.get("/events/{event_id}")
def options(event_id: UUID, user: AdminUser, db: Db) -> dict:
    event = get_visible_hackathon(db, user, event_id)
    choices = model_options.available(get_settings())
    selected = db.get(EventModels, event.id)
    return {"choices": choices, "locked": model_options.started(db, event),
            "mode": get_settings().ai_mode,
            "model_a": selected.model_a if selected else choices["A"][0],
            "model_b": selected.model_b if selected else choices["B"][0],
            "prices": [{"slot": row.slot, "model": row.model, "incoming": str(row.incoming),
                        "outgoing": str(row.outgoing), "valid_from": row.created_at}
                       for row in model_options.rate_history(db)]}


@router.put("/events/{event_id}")
def choose_models(event_id: UUID, data: model_options.Selection, user: AdminUser, db: Db) -> dict:
    event = get_visible_hackathon(db, user, event_id)
    model_options.pick(db, event, data)
    audit_service.record(db, "EVENT_MODELS_SELECTED", "hackathon", event.id, actor=user,
                         hackathon_id=event.id, details=data.model_dump())
    db.commit()
    return {"saved": True}


@router.post("/prices")
def price(data: model_options.Price, user: AdminUser, db: Db) -> dict:
    if data.model not in model_options.available(get_settings())[data.slot]:
        raise RequestValidationFailed("Select a model from the approved list.")
    row = ModelRate(**data.model_dump(), created_by=user.id)
    db.add(row)
    db.flush()
    audit_service.record(db, "MODEL_PRICE_RECORDED", "model_rate", row.id, actor=user,
                         details=data.model_dump(mode="json"))
    db.commit()
    return {"valid_from": row.created_at}


@router.get("/submissions/{submission_id}")
def consistency(submission_id: UUID, user: AdminUser, db: Db) -> dict:
    sub = get_visible_submission(db, user, submission_id)
    local = get_settings().ai_mode == "mock" and get_settings().deployment_mode == "local"
    return {"enabled": local, "estimate_usd": "0.00" if local else None,
            "trials": [{"number": row.trial, "readings": row.readings}
                       for row in studies.history(db, sub.id) if row.trial > 0]}


@router.post("/submissions/{submission_id}")
def repeat(submission_id: UUID, user: AdminUser, key: IdempotencyKey, db: Db) -> list[dict]:
    return studies.run(db, user, get_visible_submission(db, user, submission_id), key)


@router.post("/reviews/{review_id}")
def third_opinion(review_id: UUID, user: EvaluatorUser, key: IdempotencyKey, db: Db) -> list[dict]:
    review = get_review(db, user, review_id)
    if not can_finalize(db, user, review):
        raise InvalidStateError("This review is no longer open.")
    return studies.run(db, user, review.submission, key, third=True)
