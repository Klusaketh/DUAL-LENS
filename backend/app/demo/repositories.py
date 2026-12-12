"""Built-in demo repositories, used instead of GitHub for the demo projects.

The owner "dual-lens--demo" can never exist on GitHub (two hyphens in a row are not
allowed in GitHub names), so these links can never reach a real person's repository.
"""

from app.models.enums import RepositoryStatus
from app.services.repository_reader import CaptureResult, RepositoryText

DEMO_OWNER = "dual-lens--demo"
DEMO_SHA = "0d1e5a7c0ffee0d1e5a7c0ffee0d1e5a7c0ffee0"

# The same small login helper appears in two demo repositories, so that the similarity
# check has something to show. Copying a helper is not proof of anything.
_SHARED_AUTH = '''"""Session login helper for the staff dashboard."""
import hashlib
import hmac
import os


def hash_password(password: str, salt: bytes | None = None) -> tuple[bytes, bytes]:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt, digest


def check_password(password: str, salt: bytes, expected: bytes) -> bool:
    _, digest = hash_password(password, salt)
    return hmac.compare_digest(digest, expected)


def staff_only(user: dict) -> bool:
    return user.get("role") in {"staff", "admin"} and user.get("active", False)
'''


def _repo(name: str, files: dict[str, str]) -> CaptureResult:
    texts = [RepositoryText(path, len(content.encode()), content) for path, content in files.items()]
    return CaptureResult(
        RepositoryStatus.CAPTURED, "Built-in demo repository, not read from GitHub.",
        DEMO_OWNER, name, "main", DEMO_SHA, texts, len(texts), False,
    )


DEMO_REPOSITORIES: dict[str, CaptureResult] = {
    f"https://github.com/{DEMO_OWNER}/campus-energy-monitor": _repo("campus-energy-monitor", {
        "README.md": "# Smart Campus Energy Monitor\n\nESP32 clamp sensors publish room power readings over "
                     "MQTT every ten seconds. The FastAPI service compares each room with its booking calendar "
                     "and raises an alert when power use does not fit the timetable.\n",
        "server/alerts.py": '"""Alert rule: power use outside the booked hours of a room."""\n\n\n'
                            "def needs_alert(watts: float, booked: bool, idle_limit: float = 150.0) -> bool:\n"
                            "    return not booked and watts > idle_limit\n",
        "server/auth.py": _SHARED_AUTH,
        "firmware/main.cpp": "// Reads the clamp sensor and publishes one MQTT message every ten seconds.\n"
                             "void loop() { publishReading(readClampSensor()); delay(10000); }\n",
    }),
    f"https://github.com/{DEMO_OWNER}/exam-reader": _repo("exam-reader", {
        "README.md": "# Accessible Exam Reader\n\nQuestion papers are converted to MathML and read with a local "
                     "speech engine. The student moves inside a formula step by step with eight keys.\n",
        "reader/formula.py": '"""Speaks a MathML formula one part at a time."""\n\n\n'
                             "def parts(formula: list[str]) -> list[str]:\n"
                             "    return [part.strip() for part in formula if part.strip()]\n",
    }),
    f"https://github.com/{DEMO_OWNER}/lost-and-found": _repo("lost-and-found", {
        "README.md": "# Campus Lost and Found AI\n\nA Django application that compares photos and descriptions "
                     "of lost and found items and suggests the five most similar ones.\n",
        "app/matching.py": '"""Ranks found items by similarity to a lost-item report."""\n\n\n'
                           "def top_five(scores: dict[str, float]) -> list[str]:\n"
                           "    return sorted(scores, key=scores.get, reverse=True)[:5]\n",
        "app/auth.py": _SHARED_AUTH,
    }),
    # A link that GitHub would answer with 404: private or deleted (OD-33 red flag).
    f"https://github.com/{DEMO_OWNER}/flood-mesh-firmware": CaptureResult(
        RepositoryStatus.NOT_FOUND, "The repository does not exist or is private. (Built-in demo answer.)",
        DEMO_OWNER, "flood-mesh-firmware",
    ),
}

def demo_repository(url: str | None) -> CaptureResult | None:
    return DEMO_REPOSITORIES.get((url or "").rstrip("/"))
