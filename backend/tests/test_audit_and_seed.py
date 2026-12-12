"""The audit chain, and the complete demo data set with its six expected results."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database.session import write_session
from app.seed import DEMO_HACKATHON, seed_base, seed_demo
from tests.helpers import World, error_code, idempotency, ok

API = "/api/v1"


def chain(world: World) -> dict:
    return ok(world.client.get(f"{API}/audit-logs/verify", headers=world.admin))


def test_every_important_action_is_recorded(world: World) -> None:
    submission_id = world.evaluated("Crop Disease Scanner")
    ok(world.finalize(world.pending_review()["review_id"]))
    hackathon_id = world.submission(submission_id)["hackathon_id"]
    ok(world.client.post(f"{API}/hackathons/{hackathon_id}/release-results", headers=world.organizer))

    path = f"{API}/audit-logs?hackathon_id={hackathon_id}&limit=100"
    entries = ok(world.client.get(path, headers=world.organizer))["items"]
    assert [entry["action"] for entry in reversed(entries)] == [
        "HACKATHON_CREATED", "RUBRIC_CREATED", "RUBRIC_APPROVED", "EVALUATOR_ASSIGNED", "HACKATHON_UPDATED",
        "TEAM_CREATED", "SUBMISSION_CREATED", "FILE_UPLOADED", "SUBMISSION_SUBMITTED", "HACKATHON_UPDATED",
        "EVALUATION_STARTED", "EVALUATION_COMPLETED", "EVALUATION_COMPLETED", "VERIFICATION_DECIDED",
        "EVALUATION_COMPLETED",  # advisory Evaluator C, only after the decision (OD-34)
        "MANUAL_REVIEW_FINALIZED", "RESULTS_RELEASED",
    ]
    assert chain(world) == {"ok": True, "records_checked": 17, "first_broken_sequence_no": None}
    only_one = ok(world.client.get(f"{path}&action=VERIFICATION_DECIDED", headers=world.organizer))["items"]
    assert only_one[0]["details"]["difference"] == "7.00"
    assert error_code(world.client.get(f"{API}/audit-logs", headers=world.organizer), 422)  # hackathon needed
    assert error_code(world.client.get(path, headers=world.student), 403) == "FORBIDDEN"


@pytest.mark.parametrize(
    "attack",
    [
        "UPDATE audit_logs SET details = '{}' WHERE sequence_no = 3",
        "UPDATE audit_logs SET actor_id = NULL, actor_type = 'system' WHERE sequence_no = 3",
        "DELETE FROM audit_logs WHERE sequence_no = 3",
    ],
)
def test_tampering_with_the_log_is_found(world: World, attack: str) -> None:
    world.open_hackathon()
    with write_session() as db:  # someone with full database access removes the protection first
        for trigger in ("trg_audit_logs_no_update", "trg_audit_logs_no_delete"):
            db.execute(text(f"DROP TRIGGER {trigger}"))
        db.execute(text(attack))
        db.commit()
    assert chain(world) == {"ok": False, "records_checked": 2, "first_broken_sequence_no": 3}


def test_demo_data_gives_the_six_expected_results(client: TestClient) -> None:
    with write_session() as db:
        passwords = {}
        users = seed_base(db, passwords)
        assert len(set(passwords.values())) == 4
        seed_demo(db, users)
        seed_base(db, {})  # running the command again changes nothing
        seed_demo(db, users)

    def login(role: str) -> dict[str, str]:
        body = {"email": users[role].email, "password": passwords[role]}
        return {"Authorization": f"Bearer {ok(client.post(f'{API}/auth/login', json=body))['access_token']}"}

    organizer = login("organizer")
    hackathons = ok(client.get(f"{API}/hackathons", headers=organizer))["items"]
    assert len(hackathons) == 2
    demo_id = next(item["id"] for item in hackathons if item["title"] == DEMO_HACKATHON)
    started = client.post(f"{API}/hackathons/{demo_id}/evaluate", headers={**organizer, **idempotency()})
    assert ok(started, 202) == {"jobs_created": 6, "skipped": 0}

    report = ok(client.get(f"{API}/reports/hackathons/{demo_id}", headers=organizer))
    auto, manual = "auto_finalized", "manual_review_required"
    assert [
        (row["total_a"], row["total_b"], row["difference"], row["status"], row["final_score"], row["reasons"])
        for row in report["submissions"]
    ] == [
        ("82.00", "85.00", "3.00", auto, "83.500", []),
        ("80.00", "85.00", "5.00", auto, "82.500", []),
        ("78.00", "85.00", "7.00", manual, None, ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"]),
        ("90.00", "90.00", "0.00", auto, "90.000", []),
        # Its repository link answers "not found or private" (OD-33): a human decides anyway.
        ("84.00", None, None, manual, None, ["EVALUATION_B_FAILED", "REPOSITORY_NOT_READABLE"]),
        (None, "79.00", None, manual, None, ["EVALUATION_A_INVALID"]),
    ]
    assert (report["evaluations_failed"], report["evaluations_validation_failed"]) == (1, 1)
    assert len(ok(client.get(f"{API}/reviews/pending", headers=login("evaluator")))["items"]) == 3
    assert ok(client.get(f"{API}/audit-logs/verify", headers=login("admin")))["ok"] is True
