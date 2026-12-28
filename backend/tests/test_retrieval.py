from tests.helpers import make_package
from app.services.retrieval import select_chunks


def test_late_evidence_and_reproducibility():
    pages = make_package(("intro " * 900, "sensors " * 10, "sustainability " * 5)).segments
    queries = ["sensors", "sustainability"]
    chosen, limited = select_chunks(list(pages), queries, 200)
    assert limited
    assert {s.number for s in chosen} >= {2, 3}
    assert sum(len(s.text) for s in chosen) <= 200
    assert select_chunks(list(pages), queries, 200)[0] == chosen


def test_small_input_preserved():
    pages = list(make_package().segments)
    assert select_chunks(pages, ["technical"], 10000) == (pages, False)


def test_private_demo_and_invalid_repository():
    import pytest
    from app.services.repository import reachable, read_repository
    from app.utils.errors import RequestValidationFailed
    assert not reachable("https://127.0.0.1/")
    assert not reachable("https://169.254.169.254/")
    with pytest.raises(RequestValidationFailed):
        read_repository("https://github.com.example.org/org/project")


def test_snapshot(world, monkeypatch):
    import uuid
    from app.services import repository
    from app.services.package_builder import build_package
    from app.database.session import write_session
    from app.models import Submission, Rubric
    from app.demo.documents import make_pdf
    from tests.helpers import REPORT_PAGES, ok

    event = world.open_hackathon()
    item = world.draft(event, "Test Student build")
    ok(world.upload(item, make_pdf("Test Student build", REPORT_PAGES)), 201)
    ok(world.client.patch("/api/v1/submissions/" + item, headers=world.student, json={
        "project_title": "Test Student build", "project_description": "Description.",
        "github_url": "https://github.com/team/project"}))
    ok(world.submit(item))
    path = f"/api/v1/submissions/{item}/snapshot"
    assert world.client.post(path, headers=world.student).status_code == 403
    assert world.client.post(path, headers=world.organizer).status_code == 409
    ok(world.client.patch("/api/v1/hackathons/" + event, headers=world.organizer, json={"status":"closed"}))
    monkeypatch.setattr(repository, "read_repository", lambda url: repository.RepositoryCopy(
        "a"*40, {"x.py":"# Test Student\nprint(5)"}, []))
    first = ok(world.client.post(path, headers=world.organizer))
    assert first["files"] == 1
    assert ok(world.client.post(path, headers=world.organizer)) == first
    with write_session() as db:
        sub = db.get_one(Submission, uuid.UUID(item))
        rubric = db.get_one(Rubric, sub.hackathon.active_rubric_id)
        package = build_package(db, sub, rubric, uuid.uuid4()).package
        assert package.segments[-1].file_name == "repo/x.py"
        assert "Test Student" not in package.segments[-1].text
        assert "Test Student" not in package.project_title and "Test Student" not in package.markdown


def test_judge_receives_only_masked_evidence(world):
    from tests.helpers import ok
    event = world.open_hackathon()
    item = world.submitted(event, "Test Student example")
    path = "/api/v1/submissions/" + item
    assert world.client.get(path+"/evidence", headers=world.student).status_code == 404
    assert ok(world.client.get(path+"/evidence", headers=world.evaluator))["sources"] == []
    result = ok(world.client.get(path, headers=world.evaluator))
    assert result["team_name"].startswith("DL-")
    assert "Test Student" not in result["project_title"]
    download = path + "/files/" + result["files"][0]["id"] + "/download"
    response = world.client.get(download, headers=world.evaluator)
    assert response.headers["content-type"].startswith("text/plain")
    assert "Test Student" not in response.text
