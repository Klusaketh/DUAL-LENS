"""GitHub repository snapshots (OD-28), the repository red flag (OD-33) and similarity (OD-37)."""

import io
import socket
import tarfile
from typing import Any

import httpx
import pytest

from app.ai.mock_provider import register_scripts
from app.ai.mock_scripts import MockScript, scores
from app.demo.documents import make_pdf
from app.demo.repositories import DEMO_OWNER
from app.models.enums import RepositoryStatus, UserRole
from app.services import link_checker
from app.services.repository_reader import MAX_FILE_BYTES, GitHubReader, parse_github_url, read_archive
from tests.helpers import REPORT_PAGES, World, error_code, ok

API = "/api/v1"
SHA = "a" * 40
ENERGY = f"https://github.com/{DEMO_OWNER}/campus-energy-monitor"
LOST = f"https://github.com/{DEMO_OWNER}/lost-and-found"
PRIVATE = f"https://github.com/{DEMO_OWNER}/flood-mesh-firmware"


def tarball(files: dict[str, bytes], links: tuple[str, ...] = ()) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for path, content in files.items():
            info = tarfile.TarInfo(f"owner-repo-{SHA[:7]}/{path}")
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
        for path in links:
            info = tarfile.TarInfo(f"owner-repo-{SHA[:7]}/{path}")
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            archive.addfile(info)
    return buffer.getvalue()


# --- Reading links and archives ----------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://github.com/octo/hello-world", ("octo", "hello-world")),
        ("https://github.com/octo/hello-world.git", ("octo", "hello-world")),
        ("https://www.github.com/octo/hello.world/tree/main/src", ("octo", "hello.world")),
        ("https://github.com/octo", None),
        ("https://github.com/-bad/repo", None),
        ("https://github.com/two--hyphens/repo", None),
        ("https://github.com/octo/..", None),
        ("https://gitlab.com/octo/repo", None),
        ("http://github.com/octo/repo", None),
    ],
)
def test_only_real_github_repository_links_are_understood(url: str, expected: Any) -> None:
    assert parse_github_url(url) == expected


def test_archive_keeps_useful_text_files_only() -> None:
    files = {
        "src/app.py": b"print('hello')\n",
        "README.md": b"# Project\n",
        "node_modules/lib/index.js": b"module.exports = 1;\n",
        "package-lock.json": b"{}",
        "logo.png": b"\x89PNG\r\n",
        "data/blob.py": b"abc\x00def",  # binary despite the extension
        "big.py": b"x" * (MAX_FILE_BYTES + 1),
        ".github/workflows/ci.yml": b"on: push\n",
    }
    kept, wanted, truncated = read_archive(tarball(files, links=("evil.py",)))
    assert [item.path for item in kept] == ["README.md", "src/app.py"]  # README first
    assert (wanted, truncated) == (4, True)  # big.py was too large


class FakeGitHub:
    """api.github.com and codeload.github.com inside the test process."""

    def __init__(self, archive: bytes, *, repo_status: int = 200, private: bool = False,
                 redirect_to: str = "https://codeload.github.com/o/r/tar.gz/x") -> None:
        self.archive, self.repo_status, self.private, self.redirect_to = archive, repo_status, private, redirect_to
        self.hosts: list[str] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.hosts.append(request.url.host)
        path = request.url.path
        if request.url.host == "codeload.github.com":
            return httpx.Response(200, content=self.archive)
        if path == "/repos/octo/demo":
            body = {"name": "demo", "owner": {"login": "octo"}, "default_branch": "main",
                    "private": self.private, "size": 12}
            return httpx.Response(self.repo_status, json=body)
        if path == "/repos/octo/demo/commits/main":
            return httpx.Response(200, text=SHA)
        if path == f"/repos/octo/demo/tarball/{SHA}":
            return httpx.Response(302, headers={"location": self.redirect_to})
        return httpx.Response(404)

    def reader(self) -> GitHubReader:
        return GitHubReader(transport=httpx.MockTransport(self.handle))


def test_repository_is_read_at_one_fixed_commit() -> None:
    github = FakeGitHub(tarball({"README.md": b"# Demo\n", "main.py": b"x = 1\n"}))
    result = github.reader().capture("https://github.com/octo/demo")
    assert (result.status, result.commit_sha, result.default_branch) == (RepositoryStatus.CAPTURED, SHA, "main")
    assert [item.path for item in result.files] == ["README.md", "main.py"]
    assert set(github.hosts) == {"api.github.com", "codeload.github.com"}


@pytest.mark.parametrize(
    ("github", "status"),
    [
        (FakeGitHub(b"", repo_status=404), RepositoryStatus.NOT_FOUND),
        (FakeGitHub(b"", private=True), RepositoryStatus.NOT_FOUND),
        (FakeGitHub(b"", repo_status=403), RepositoryStatus.FAILED),  # rate limit
        (FakeGitHub(b"not a tar"), RepositoryStatus.FAILED),
        (FakeGitHub(b"", redirect_to="https://evil.example/x.tgz"), RepositoryStatus.UNREACHABLE),
    ],
)
def test_problems_while_reading_become_a_status(github: FakeGitHub, status: RepositoryStatus) -> None:
    assert github.reader().capture("https://github.com/octo/demo").status == status
    assert "evil.example" not in github.hosts


def test_github_that_does_not_answer_is_unreachable() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow")

    reader = GitHubReader(transport=httpx.MockTransport(timeout))
    assert reader.capture("https://github.com/octo/demo").status == RepositoryStatus.UNREACHABLE


# --- Demo link check: no requests to private networks ------------------------------------


def resolve_to(monkeypatch: pytest.MonkeyPatch, addresses: dict[str, str]) -> None:
    def fake(host: str, *args: Any, **kwargs: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addresses[host], 443))]

    monkeypatch.setattr(socket, "getaddrinfo", fake)


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.8", "192.168.1.1", "169.254.169.254", "::1"])
def test_links_to_private_addresses_are_never_requested(monkeypatch: pytest.MonkeyPatch, address: str) -> None:
    resolve_to(monkeypatch, {"demo.example": address})
    requested: list[str] = []
    transport = httpx.MockTransport(lambda request: requested.append(str(request.url)) or httpx.Response(200))
    result = link_checker.check_link("https://demo.example/app", transport)
    assert (result["status"], requested) == ("blocked", [])


def test_a_redirect_to_a_private_address_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, {"demo.example": "93.184.216.34", "inside.example": "10.1.2.3"})
    requested: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.host)
        return httpx.Response(302, headers={"location": "https://inside.example/admin"})

    result = link_checker.check_link("https://demo.example", httpx.MockTransport(handle))
    assert (result["status"], requested) == ("blocked", ["demo.example"])


def test_a_public_demo_is_only_called_reachable(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, {"demo.example": "93.184.216.34"})
    result = link_checker.check_link("https://demo.example", httpx.MockTransport(lambda r: httpx.Response(200)))
    assert (result["status"], result["http_status"]) == ("reachable", 200)
    assert link_checker.check_link("http://demo.example")["status"] == "blocked"
    assert link_checker.check_link(None) is None


# --- Through the API ---------------------------------------------------------------------


def submit_with_link(world: World, hackathon_id: str, title: str, url: str | None,
                     student: dict[str, str] | None = None, pages: tuple[str, ...] = REPORT_PAGES) -> str:
    submission_id = world.draft(hackathon_id, title, student)
    body = {"project_title": title, "project_description": "Description.", "github_url": url}
    ok(world.client.patch(f"{API}/submissions/{submission_id}", json=body, headers=student or world.student))
    ok(world.upload(submission_id, make_pdf(title, pages), student=student), 201)
    ok(world.submit(submission_id, student))
    return submission_id


def agreeing(title: str) -> None:
    register_scripts(
        title, MockScript(scores("16", "20", "16", "12", "8", "8")), MockScript(scores("16", "21", "16", "12", "8", "8"))
    )


def test_repository_is_read_after_submitting_and_given_to_both_models(world: World) -> None:
    agreeing("With code")
    hackathon_id = world.open_hackathon()
    submission_id = submit_with_link(world, hackathon_id, "With code", ENERGY)

    snapshot = ok(world.client.get(f"{API}/submissions/{submission_id}/repository", headers=world.evaluator))
    assert (snapshot["status"], snapshot["files_read"], snapshot["is_demo_fixture"]) == ("captured", 4, True)
    readme = snapshot["files"][0]
    content = ok(world.client.get(
        f"{API}/submissions/{submission_id}/repository/files/{readme['id']}", headers=world.evaluator
    ))
    assert content["content"].startswith("# Smart Campus Energy Monitor")
    # Students never see the internal snapshot.
    assert error_code(world.client.get(f"{API}/submissions/{submission_id}/repository", headers=world.student), 404)

    ok(world.set_status(hackathon_id, "closed"))
    ok(world.evaluate(submission_id), 202)
    verification = world.verification(submission_id)
    assert (verification["decision"], verification["reasons"]) == ("auto_finalize_eligible", [])


@pytest.mark.parametrize(
    ("url", "reasons"),
    [
        (PRIVATE, ["REPOSITORY_NOT_READABLE"]),  # private or deleted: the code could not be checked
        ("https://github.com/someone/unknown-in-mock-mode", []),  # reading is off in mock mode: no flag
        (None, []),
    ],
)
def test_unreadable_repository_sends_agreeing_scores_to_a_human(
    world: World, url: str | None, reasons: list[str]
) -> None:
    agreeing("Flag check")
    hackathon_id = world.open_hackathon()
    submission_id = submit_with_link(world, hackathon_id, "Flag check", url)
    ok(world.set_status(hackathon_id, "closed"))
    ok(world.evaluate(submission_id), 202)
    verification = world.verification(submission_id)
    assert verification["difference"] == "1.00"
    assert verification["reasons"] == reasons


def test_repository_link_without_any_snapshot_goes_to_a_human(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    agreeing("Never read")
    monkeypatch.setattr("app.services.repository_service.capture_for_submission", lambda *args: None)
    hackathon_id = world.open_hackathon()
    submission_id = submit_with_link(world, hackathon_id, "Never read", ENERGY)
    ok(world.set_status(hackathon_id, "closed"))
    ok(world.evaluate(submission_id), 202)
    assert world.verification(submission_id)["reasons"] == ["REPOSITORY_NOT_READABLE"]


def test_organizer_can_read_again_only_before_evaluation(world: World) -> None:
    hackathon_id = world.open_hackathon()
    submission_id = submit_with_link(world, hackathon_id, "Again", ENERGY)
    path = f"{API}/submissions/{submission_id}/repository/capture"
    ok(world.client.post(path, headers=world.organizer), 202)
    assert error_code(world.client.post(path, headers=world.evaluator), 403) == "FORBIDDEN"
    ok(world.set_status(hackathon_id, "closed"))
    ok(world.evaluate(submission_id), 202)
    assert error_code(world.client.post(path, headers=world.organizer), 409) == "INVALID_STATE"


def test_similarity_report_finds_copied_text_and_code(world: World) -> None:
    hackathon_id = world.open_hackathon()
    copied = (*REPORT_PAGES[:3], "Our unique offline queue merges conflicting edits with vector clocks per device.")
    other = ("A completely different idea about recycling bins that report their fill level by radio.",)
    second_student = world.add_user(UserRole.STUDENT, "second@test.example")
    third_student = world.add_user(UserRole.STUDENT, "third@test.example")
    submit_with_link(world, hackathon_id, "Original", ENERGY, pages=copied)
    submit_with_link(world, hackathon_id, "Copy", LOST, second_student, pages=copied)
    submit_with_link(world, hackathon_id, "Different", None, third_student, pages=other)

    report = ok(world.client.get(f"{API}/reports/hackathons/{hackathon_id}/similarity", headers=world.organizer))
    assert (report["submissions_compared"], report["repositories_compared"]) == (3, 2)
    top = report["pairs"][0]
    assert {top["submission_a"]["project_title"], top["submission_b"]["project_title"]} == {"Original", "Copy"}
    assert top["document_level"] in {"medium", "high"} and top["code_level"] == "high"
    assert any("timetable check that no other meter" in text for text in top["shared_passages"])
    assert report["pairs"][-1]["document_level"] == "low"
    assert "not proof" in report["notice"]
    for role in (world.evaluator, world.student):
        assert error_code(world.client.get(f"{API}/reports/hackathons/{hackathon_id}/similarity", headers=role), 403)
