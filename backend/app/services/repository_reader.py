"""Reads a public GitHub repository at one fixed commit (OD-28). No database here.

How it stays safe:
- Only github.com links. We talk only to api.github.com and codeload.github.com; the
  student's link gives us nothing but the owner and the repository name.
- One commit: the newest commit of the default branch, found once and stored.
- The archive is read in memory with hard limits (download size, unpacked size, number of
  files, size per file). Nothing is written to disk, nothing is executed.
- Only text files with known extensions are kept; binary, vendored and generated files are skipped.
"""

import io
import logging
import re
import tarfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath

import httpx

from app.models.enums import RepositoryStatus

logger = logging.getLogger(__name__)

API = "https://api.github.com"
ARCHIVE_HOST = "codeload.github.com"
TIMEOUT_SECONDS = 15.0
MAX_REPOSITORY_KB = 200_000  # GitHub reports the size in KB
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_UNPACKED_BYTES = 200 * 1024 * 1024
MAX_MEMBERS = 10_000
MAX_FILES = 60
MAX_FILE_BYTES = 100 * 1024
MAX_TOTAL_BYTES = 600 * 1024

# owner: letters, digits and single hyphens; repository: letters, digits, ".", "_", "-"
_GITHUB_URL = re.compile(
    r"^https://(?:www\.)?github\.com/(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/"
    r"(?P<name>[A-Za-z0-9._-]{1,100}?)(?:\.git)?(?:/.*)?/?$"
)
_SHA = re.compile(r"^[0-9a-f]{40}$")

TEXT_EXTENSIONS = {
    ".py", ".ipynb", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rs", ".c", ".h", ".cpp", ".hpp",
    ".cs", ".php", ".rb", ".swift", ".dart", ".scala", ".sql", ".html", ".css", ".scss", ".vue", ".svelte",
    ".md", ".txt", ".rst", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".sh", ".ino", ".r", ".m",
}
SPECIAL_NAMES = {"dockerfile", "makefile", "requirements.txt", "package.json", "pyproject.toml"}
SKIPPED_FOLDERS = {
    "node_modules", ".git", "dist", "build", "vendor", "__pycache__", ".venv", "venv", "env", ".next",
    "target", "out", "coverage", ".idea", ".vscode", "bin", "obj",
}
SKIPPED_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "composer.lock", "cargo.lock"}


@dataclass(frozen=True)
class RepositoryText:
    path: str
    size_bytes: int
    content: str


@dataclass
class CaptureResult:
    status: RepositoryStatus
    detail: str | None = None
    owner: str | None = None
    name: str | None = None
    default_branch: str | None = None
    commit_sha: str | None = None
    files: list[RepositoryText] = field(default_factory=list)
    files_total: int = 0
    truncated: bool = False

    @property
    def languages(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.files:
            extension = PurePosixPath(item.path).suffix.lower() or PurePosixPath(item.path).name.lower()
            counts[extension] = counts.get(extension, 0) + 1
        return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))


def parse_github_url(url: str | None) -> tuple[str, str] | None:
    match = _GITHUB_URL.match(url or "")
    if not match or "--" in match["owner"] or match["owner"].endswith("-"):
        return None
    name = match["name"]
    return None if name in (".", "..") else (match["owner"], name)


def is_github_link(url: str | None) -> bool:
    return bool(url) and re.match(r"^https://(?:www\.)?github\.com/", url or "") is not None


def _is_wanted(path: PurePosixPath) -> bool:
    if any(part in SKIPPED_FOLDERS or part.startswith(".") for part in path.parts[:-1]):
        return False
    name = path.name.lower()
    if name in SKIPPED_FILES or name.endswith((".min.js", ".min.css", ".map")):
        return False
    return path.suffix.lower() in TEXT_EXTENSIONS or name in SPECIAL_NAMES


def _priority(path: str) -> tuple[int, int, str]:
    """README first, then short paths, so the most telling files fit inside the limits."""
    name = PurePosixPath(path).name.lower()
    is_readme = name.startswith("readme")
    is_doc = PurePosixPath(path).suffix.lower() in {".md", ".txt", ".rst", ".json", ".yaml", ".yml", ".toml"}
    return (0 if is_readme else 2 if is_doc else 1, path.count("/"), path.lower())


def read_archive(data: bytes) -> tuple[list[RepositoryText], int, bool]:
    """(files kept, number of wanted text files, truncated). Reads in memory only."""
    candidates: list[tuple[str, int, bytes]] = []
    unpacked = members = wanted = 0
    truncated = False
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        while (member := archive.next()) is not None:
            members += 1
            unpacked += max(member.size, 0)
            if members > MAX_MEMBERS or unpacked > MAX_UNPACKED_BYTES:
                truncated = True
                break
            if not member.isfile():  # links, folders and devices are never followed
                continue
            parts = PurePosixPath(member.name).parts[1:]  # drop the "owner-repo-sha/" folder
            if not parts:
                continue
            path = PurePosixPath(*parts)
            if not _is_wanted(path):
                continue
            wanted += 1
            if member.size > MAX_FILE_BYTES:
                truncated = True
                continue
            handle = archive.extractfile(member)
            if handle is not None:
                candidates.append((path.as_posix(), member.size, handle.read(MAX_FILE_BYTES + 1)))

    kept: list[RepositoryText] = []
    total = 0
    for path, size, raw in sorted(candidates, key=lambda item: _priority(item[0])):
        if b"\x00" in raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if len(kept) >= MAX_FILES or total + len(raw) > MAX_TOTAL_BYTES:
            truncated = True
            break
        kept.append(RepositoryText(path, size, text))
        total += len(raw)
    return kept, wanted, truncated


class GitHubReader:
    def __init__(self, token: str = "", transport: httpx.BaseTransport | None = None):
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "DualLens-Evaluator"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(
            headers=headers, timeout=TIMEOUT_SECONDS, follow_redirects=False, transport=transport
        )

    def capture(self, url: str | None) -> CaptureResult:
        if not is_github_link(url):
            return CaptureResult(RepositoryStatus.UNSUPPORTED_HOST, "Only github.com repositories are read.")
        parsed = parse_github_url(url)
        if parsed is None:
            return CaptureResult(RepositoryStatus.INVALID_URL, "The link does not name a GitHub repository.")
        owner, name = parsed
        try:
            with self._client:
                return self._capture(owner, name)
        except httpx.TimeoutException:
            return CaptureResult(RepositoryStatus.UNREACHABLE, "GitHub did not answer in time.", owner, name)
        except httpx.TransportError:
            return CaptureResult(RepositoryStatus.UNREACHABLE, "GitHub could not be reached.", owner, name)
        except (tarfile.TarError, OSError, EOFError):
            return CaptureResult(RepositoryStatus.FAILED, "The repository archive could not be read.", owner, name)

    def _capture(self, owner: str, name: str) -> CaptureResult:
        info = self._client.get(f"{API}/repos/{owner}/{name}")
        if info.status_code == 404:
            return CaptureResult(RepositoryStatus.NOT_FOUND, "The repository does not exist or is private.", owner, name)
        if info.status_code != 200:
            return CaptureResult(RepositoryStatus.FAILED, _status_text(info), owner, name)
        body = info.json()
        if body.get("private"):
            return CaptureResult(RepositoryStatus.NOT_FOUND, "The repository is private.", owner, name)
        owner, name = body.get("owner", {}).get("login", owner), body.get("name", name)
        branch = str(body.get("default_branch") or "main")
        if int(body.get("size") or 0) > MAX_REPOSITORY_KB:
            return CaptureResult(RepositoryStatus.TOO_LARGE, "The repository is larger than 200 MB.", owner, name, branch)

        commit = self._client.get(
            f"{API}/repos/{owner}/{name}/commits/{branch}", headers={"Accept": "application/vnd.github.sha"}
        )
        sha = commit.text.strip()
        if commit.status_code != 200 or not _SHA.match(sha):
            return CaptureResult(RepositoryStatus.FAILED, "The newest commit could not be found.", owner, name, branch)

        data = self._download(f"{API}/repos/{owner}/{name}/tarball/{sha}")
        if data is None:
            return CaptureResult(
                RepositoryStatus.TOO_LARGE, "The repository archive is larger than 25 MB.", owner, name, branch, sha
            )
        files, wanted, truncated = read_archive(data)
        return CaptureResult(
            RepositoryStatus.CAPTURED, None, owner, name, branch, sha, files, wanted, truncated
        )

    def _download(self, url: str) -> bytes | None:
        """Follows one redirect, and only to GitHub's archive host. None when too large."""
        response = self._client.get(url)
        if response.status_code in (301, 302, 307, 308):
            target = httpx.URL(response.headers.get("location", ""))
            if target.scheme != "https" or target.host != ARCHIVE_HOST:
                raise httpx.TransportError("Unexpected redirect target")
            url = str(target)
        elif response.status_code != 200:
            raise httpx.TransportError(_status_text(response))
        else:
            return response.content if len(response.content) <= MAX_ARCHIVE_BYTES else None
        with self._client.stream("GET", url) as stream:
            if stream.status_code != 200:
                raise httpx.TransportError(_status_text(stream))
            chunks, size = [], 0
            for chunk in stream.iter_bytes():
                size += len(chunk)
                if size > MAX_ARCHIVE_BYTES:
                    return None
                chunks.append(chunk)
            return b"".join(chunks)


def _status_text(response: httpx.Response) -> str:
    if response.status_code in (403, 429):
        return f"GitHub refused the request (HTTP {response.status_code}), probably its rate limit."
    return f"GitHub answered with HTTP {response.status_code}."
