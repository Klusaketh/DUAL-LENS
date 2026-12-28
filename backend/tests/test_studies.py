from datetime import timedelta
from decimal import Decimal

from app.config import get_settings
from app.models import Evaluation, ModelRate
from app.models.enums import AIProvider
from app.services.model_options import recorded_cost
from app.utils.time import utc_now
from tests.helpers import idempotency, ok

ROOT = "/api/v1/studies"


def test_models_lock_to_first_job(world):
    event = world.open_hackathon()
    path = f"{ROOT}/events/{event}"
    options = ok(world.client.get(path, headers=world.admin))
    choice = {k: options[k] for k in ("model_a", "model_b")}
    assert not options["locked"]
    assert world.client.put(path, headers=world.admin, json={**choice, "model_a": "unlisted"}).status_code == 409
    ok(world.client.put(path, headers=world.admin, json=choice))
    item = world.submitted(event, "Rural Telehealth Connect")
    ok(world.set_status(event, "closed"))
    ok(world.evaluate(item), 202)
    assert ok(world.client.get(path, headers=world.admin))["locked"]
    assert world.client.put(path, headers=world.admin, json=choice).status_code == 409


def test_price_estimates_use_call_time_and_exact_decimal():
    when = utc_now()
    call = Evaluation(provider=AIProvider.OPENAI, model_id="example", input_tokens=100,
                      output_tokens=200, created_at=when)
    history = [ModelRate(slot="A", model="example", created_at=when + timedelta(days=days),
                         incoming=Decimal(cost), outgoing=Decimal(cost))
               for days, cost in [(1, "9"), (-1, "1.5")]]
    assert recorded_cost(history, call) == Decimal("0.00045")
    call.input_tokens = None
    assert recorded_cost(history, call) is None


def test_studies_are_separate_and_bounded(world, monkeypatch):
    sid = world.evaluated("Crop Disease Scanner")
    before = world.verification(sid)
    review = world.pending_review()["review_id"]
    url = f"{ROOT}/reviews/{review}"
    from app.ai import advisory
    seen = []
    original = advisory.scripted_opinion

    def observe(package):
        seen.append(package.sha256())
        return original(package)

    monkeypatch.setattr(advisory, "scripted_opinion", observe)
    def third():
        return ok(world.client.post(url, headers={**world.evaluator, **idempotency()}))
    first = third()
    assert first == third() and len(seen) == 1
    assert first[0]["slot"] == "C" and first[0]["total"] == "75.00"
    assert len(first[0]["criteria"]) == 6
    assert world.report(sid)["evaluation_a"]["input_package_hash"] == seen[0]
    path = f"{ROOT}/submissions/{sid}"
    admin = {**world.admin, **idempotency()}
    assert ok(world.client.get(path, headers=admin))["estimate_usd"] == "0.00"
    assert world.client.post(path, headers={**world.organizer, **idempotency()}).status_code == 403
    assert ok(world.client.post(path, headers=admin)) == ok(world.client.post(path, headers=admin))
    for _ in range(4):
        ok(world.client.post(path, headers={**world.admin, **idempotency()}))
    assert world.client.post(path, headers={**world.admin, **idempotency()}).status_code == 409
    assert len(ok(world.client.get(path, headers=admin))["trials"]) == 5
    assert world.verification(sid) == before
    assert world.report(sid)["final_result"] is None
    ok(world.finalize(review))
    assert world.client.post(url, headers={**world.evaluator, **idempotency()}).status_code == 409


def test_studies_reject_real_mode(world):
    sid = world.evaluated("Crop Disease Scanner")
    get_settings().ai_mode = "real"
    response = world.client.post(f"{ROOT}/submissions/{sid}", headers={**world.admin, **idempotency()})
    assert response.status_code == 409
