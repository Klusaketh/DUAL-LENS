"""The same versions on every computer: all packages and all actions of the automatic checks are fixed."""

import json
import re
from pathlib import Path

from app import __version__

BACKEND = Path(__file__).resolve().parent.parent
PIN = re.compile(r"^([A-Za-z0-9_.-]+)(\[[a-z,]+\])?==([^\s;\\]+)")


def pins(name: str) -> dict[str, str]:
    """Package name -> version. A line that is not fixed to one version is an error."""
    found = {}
    for line in (BACKEND / name).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith(("#", " ")):
            match = PIN.match(line)
            assert match, f"{name}: this version is not fixed: {line}"
            found.setdefault(match[1].lower().replace("_", "-"), match[3])
    return found


def test_the_list_that_is_installed_belongs_to_the_list_that_we_edit() -> None:
    chosen, installed = pins("requirements.in"), pins("requirements.txt")
    assert len(installed) > len(chosen) > 10
    assert {name: installed.get(name) for name in chosen} == chosen, "Make requirements.txt again, see requirements.in"


def test_server_and_website_have_the_same_version() -> None:
    frontend = BACKEND.parent / "frontend"
    package = json.loads((frontend / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((frontend / "package-lock.json").read_text(encoding="utf-8"))
    assert package["version"] == lock["version"] == lock["packages"][""]["version"] == __version__


def test_every_package_has_a_fingerprint() -> None:
    entries = re.split(r"\n(?=[A-Za-z])", (BACKEND / "requirements.txt").read_text(encoding="utf-8"))[1:]
    assert len(entries) >= len(pins("requirements.txt"))
    assert all("--hash=sha256:" in entry for entry in entries)


def test_the_automatic_checks_use_exact_versions() -> None:
    workflows = list((BACKEND.parent / ".github" / "workflows").glob("*.yml"))
    used = [line.split("uses:")[1].strip() for file in workflows
            for line in file.read_text(encoding="utf-8").splitlines() if "uses:" in line]
    assert used and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40} # v[\d.]+", action) for action in used), used
