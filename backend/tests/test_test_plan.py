"""The security documents must stay true: every test, file and document they name exists, and every required
case of the test plan has a test."""

import re
import socket
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = {path.name: path.read_text(encoding="utf-8") for path in (ROOT / "docs").glob("*.md")}
PLAN = DOCUMENTS["SECURITY_TEST_PLAN.md"]
# These describe the program as it is now. Older documents, for example the changelog, may name files of the past.
CURRENT = ["ACCESS_CONTROL_MATRIX.md", "AI_SECURITY.md", "BACKUP_AND_RECOVERY.md", "DATABASE_SECURITY.md",
           "FILE_PROCESSING_SECURITY.md", "PLAGIARISM_DETECTION.md", "RISKS_AND_LIMITATIONS.md", "SECURITY_DESIGN.md",
           "SECURITY_SUMMARY.md", "SECURITY_TEST_PLAN.md", "SUBMISSION_PROCESSING.md"]
MADE_WHILE_RUNNING = ("backend/backups", "backend/data", "backend/.env", "frontend/.env", "frontend/e2e/.state")
OWN_TESTS = {name for file in Path(__file__).parent.glob("test_*.py")
             for name in re.findall(r"^def (test_\w+)", file.read_text(encoding="utf-8"), re.MULTILINE)}


@pytest.mark.parametrize("name", CURRENT)
def test_every_named_test_and_file_exists(name: str) -> None:
    text = DOCUMENTS[name]
    named = {test for test in re.findall(r"`(test_\w+)(?:\.py)?`", text)
             if not (Path(__file__).parent / f"{test}.py").is_file()}
    assert named - OWN_TESTS == set()
    paths = [path.rstrip("/") for path in re.findall(r"`((?:backend|frontend|supabase|docs|\.github)/[^`\s]+)`", text)
             if not path.startswith(MADE_WHILE_RUNNING)]
    assert [path for path in paths if not list(ROOT.glob(path))] == []


def test_every_named_browser_test_exists() -> None:
    browser = {name for file in (ROOT / "frontend" / "e2e").glob("*.spec.ts")
               for name in re.findall(r'^test\("([^"]+)"', file.read_text(encoding="utf-8"), re.MULTILINE)}
    named = set(re.findall(r'Browser: "([^"]+)"', PLAN))
    assert len(named) >= 4 and named - browser == set()


def test_no_test_can_reach_another_computer(no_other_computer: list[str]) -> None:
    for call in (lambda: socket.create_connection(("192.0.2.1", 443), timeout=1),
                 lambda: socket.getaddrinfo("api.example.com", 443),
                 lambda: httpx.get("https://api.example.com", trust_env=False)):
        with pytest.raises((OSError, httpx.HTTPError)):
            call()
    assert no_other_computer == ["192.0.2.1", "api.example.com", "api.example.com"]
    no_other_computer.clear()  # otherwise this test itself fails afterwards


def test_every_link_between_the_documents_works() -> None:
    texts = {**{f"docs/{name}": text for name, text in DOCUMENTS.items()},
             "README.md": (ROOT / "README.md").read_text(encoding="utf-8")}
    for name, text in texts.items():
        for target in re.findall(r"\]\((?!https?://|#|mailto:)([^)#\s]+)", text):
            assert ((ROOT / name).parent / target).exists(), f"{name} points to {target}"


def test_every_case_has_a_test() -> None:
    cases = 0
    for section in re.split(r"^## ", PLAN, flags=re.MULTILINE):
        if "| Case | Tests |" not in section:
            continue
        for line in section.split("|---|---|\n", 1)[1].splitlines():
            if line.startswith("| "):
                case, tests = (cell.strip() for cell in line.strip("|").split("|"))
                assert "`test_" in tests or "Browser: " in tests, case
                cases += 1
    assert cases >= 58  # the required cases and our own
