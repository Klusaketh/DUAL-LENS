from tests.helpers import HUMAN_SCORES, JUSTIFICATION, idempotency, ok


def test_criterion_means_and_isolation(world):
    sid = world.evaluated("Rural Telehealth Connect")
    event = world.submission(sid)["hackathon_id"]
    url = f"/api/v1/reports/hackathons/{event}/metrics"
    for role in (world.student, world.evaluator):
        assert world.client.get(url, headers=role).status_code == 403
    data = ok(world.client.get(url, headers=world.organizer))
    assert data["by_criterion"][0]["average"] == "16.50"
    assert data["by_criterion"][0]["count"] == 1
    assert data["judge_comparisons"] == []
    another = world.create_hackathon()
    empty = ok(world.client.get(url.replace(event, another), headers=world.organizer))
    assert empty["by_criterion"] == empty["judge_comparisons"] == []


def test_judge_feedback_separate_and_comparisons(world):
    sid = world.evaluated("Crop Disease Scanner")
    event = world.submission(sid)["hackathon_id"]
    path = f"/api/v1/reports/submissions/{sid}?include_feedback=true"
    body = {"justification": JUSTIFICATION, "student_feedback": "Measure recall on more crops.",
            "criterion_scores": [{"criterion_key": k, "score": s} for k, s in HUMAN_SCORES.items()]}
    review = world.pending_review()["review_id"]
    ok(world.client.post(f"/api/v1/reviews/{review}/finalize",
                         headers={**world.evaluator, **idempotency()}, json=body))
    assert world.client.get(path, headers=world.student).status_code == 404
    data = ok(world.client.get(f"/api/v1/reports/hackathons/{event}/metrics", headers=world.organizer))
    assert data["by_criterion"][0]["average"] == "17.00"
    samples = data["judge_comparisons"]
    assert len(samples) == 12
    a = next(r for r in samples if r["name"] == "Innovation" and r["provider"] == "openai")
    assert a["mean_difference"] == "-1.00" and a["mean_absolute_difference"] == "1.00"
    ok(world.client.post(f"/api/v1/hackathons/{event}/release-results", headers=world.organizer))
    released = ok(world.client.get(path, headers=world.student))
    assert released["judge_feedback"] == body["student_feedback"]
    assert released["weaknesses"] and JUSTIFICATION not in str(released)
    assert "justification" not in released and "raw_response" not in released


def test_timeout_never_counts_as_a_zero_in_comparisons(world):
    sid = world.evaluated("Flood Alert Mesh Network")
    ok(world.finalize(world.pending_review()["review_id"]))
    event = world.submission(sid)["hackathon_id"]
    data = ok(world.client.get(f"/api/v1/reports/hackathons/{event}/metrics", headers=world.organizer))
    assert len(data["judge_comparisons"]) == 6
    assert {r["provider"] for r in data["judge_comparisons"]} == {"openai"}


def test_export_only_selected_results_in_current_event(world):
    import csv
    import io

    sid = world.evaluated("Rural Telehealth Connect")
    event = world.submission(sid)["hackathon_id"]
    url = f"/api/v1/reports/hackathons/{event}/export.csv"
    for role in (world.student, world.evaluator):
        assert world.client.get(url, params={"project": sid}, headers=role).status_code == 403
    response = world.client.get(url, params={"project": [sid, sid]}, headers=world.organizer)
    assert response.status_code == 200
    items = list(csv.DictReader(io.StringIO(response.text)))
    assert [row["project"] for row in items] == ["Rural Telehealth Connect"]
    other = world.create_hackathon()
    assert world.client.get(url.replace(event, other), params={"project": sid}, headers=world.organizer).status_code == 404
