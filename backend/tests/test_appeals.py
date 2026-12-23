from tests.helpers import ok


def test_appeal_and_usage(world):
    submission = world.evaluated("Rural Telehealth Connect")
    event = world.submission(submission)["hackathon_id"]
    path = f"/api/v1/submissions/{submission}/appeal"
    report = f"/api/v1/reports/hackathons/{event}/metrics"
    message = {"message": "Please review the sensor evidence on page two."}
    assert world.client.post(path, headers=world.student, json=message).status_code == 409
    assert world.client.get(report, headers=world.student).status_code == 403
    ok(world.client.post(f"/api/v1/hackathons/{event}/release-results", headers=world.organizer))
    ok(world.client.post(path, headers=world.student, json=message))
    assert world.client.post(path, headers=world.student, json=message).status_code == 409
    info = ok(world.client.get(report, headers=world.organizer))
    assert info["agreement_percent"] == "100.00"
    assert len(info["models"]) == 2 and info["appeals"][0]["id"] == submission
    assert world.client.get(path, headers=world.evaluator).status_code == 404
    ok(world.client.post(path, headers=world.organizer, json=message))
    assert world.client.post(path, headers=world.organizer, json=message).status_code == 409
    assert ok(world.client.get(path, headers=world.student))["response"] == message["message"]
    final = ok(world.client.get(f"/api/v1/reports/submissions/{submission}", headers=world.student))
    assert final["final_score_display"] == "82.50"


def test_similarity_access_and_code_overlap(world):
    from app.services.similarity import fingerprints
    from app.models.enums import UserRole
    path = "/api/v1/reports/hackathons/" + world.open_hackathon() + "/similarity"
    assert ok(world.client.get(path, headers=world.organizer)) == []
    for role in (world.evaluator, world.student):
        assert world.client.get(path, headers=role).status_code == 403
    other = world.add_user(UserRole.ORGANIZER, "another@test.example")
    assert world.client.get(path, headers=other).status_code == 404
    sample = {"main.py": "print(42)\n" * 10}
    assert fingerprints(sample) and fingerprints(sample) == fingerprints({"other.py": sample["main.py"]})


def test_stale_rubric_save(world):
    from tests.test_api_rules import create_rubric, rubric_body
    draft = create_rubric(world, world.create_hackathon(), rubric_body())
    path = "/api/v1/rubrics/" + draft["id"]
    headers = {**world.organizer, "If-Match": draft["updated_at"]}
    ok(world.client.patch(path, headers=headers, json=rubric_body()))
    assert world.client.patch(path, headers=headers, json=rubric_body()).status_code == 409


def test_worker_drains_queue_once(world):
    from app.config import get_settings
    from app.worker import run_batch
    event = world.open_hackathon()
    item = world.submitted(event, "Rural Telehealth Connect")
    ok(world.set_status(event, "closed"))
    get_settings().job_mode = "worker"
    ok(world.evaluate(item), 202)
    assert world.submission(item)["status"] == "awaiting_evaluations"
    assert run_batch()
    assert not run_batch()
    assert world.submission(item)["status"] == "auto_finalized"


def test_private_certificate_issue_and_public_verification(world):
    from app.models.enums import UserRole
    submission = world.evaluated("Rural Telehealth Connect")
    event = world.submission(submission)["hackathon_id"]
    path = f"/api/v1/reports/submissions/{submission}/certificate"
    client = world.client
    assert client.post(path, headers=world.student).status_code == 409
    workspace = ok(client.post("/api/v1/workspaces", json={"name":"College"}, headers=world.organizer))
    link = f"/api/v1/workspaces/{workspace['id']}/events/{event}"
    other = world.add_user(UserRole.ORGANIZER, "other@test.example")
    assert client.post(link, headers=other).status_code == 404
    ok(client.post(link, headers=world.organizer))
    ok(client.post(f"/api/v1/hackathons/{event}/release-results", headers=world.organizer))
    stranger = world.add_user(UserRole.STUDENT, "stranger@test.example")
    assert client.post(path, headers=stranger).status_code == 404
    certificate = ok(client.post(path, headers=world.student))
    assert certificate == ok(client.post(path, headers=world.student))
    public = ok(client.get("/api/v1/reports/certificates/" + certificate["id"]))
    assert public["organization"] == "College"
    assert set(public) == {"recipient","event","organization","issued"}


def test_cost_and_deployment_guards():
    from decimal import Decimal
    import pytest
    from app.config import get_settings
    from app.services.report_service import estimate_usd
    settings = get_settings()
    settings.model_prices_usd = {"openai:test": (Decimal("2"), Decimal("4"))}
    assert estimate_usd("openai", "test", 500, 100) == "0.001400"
    assert estimate_usd("openai", "test", 500, None) is None
    assert estimate_usd("openai", "other", 500, 100) is None
    settings.deployment_mode = "hosted"
    with pytest.raises(RuntimeError, match="Hosted deployment"):
        settings.check_deployment()
