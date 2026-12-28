"""Read only bounded public GitHub text. No shell, clone, checkout or code execution.

One project costs two GitHub API requests: the newest commit and its file list. The
files themselves come from raw.githubusercontent.com, which has no hourly API limit.
Every file is compared with the hash in the file list, so it belongs to that commit.
"""
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
from collections import Counter
from dataclasses import dataclass
from time import monotonic
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from app.config import get_settings
from app.files.archive import EntryStatus
from app.pipeline.classify import Category, classify
from app.pipeline.listing import ListedFile, shown, summarise
from app.pipeline.texts import MAX_CHARACTERS, UnreadableTextError, text_of
from app.utils.errors import RateLimitedError, RequestValidationFailed

REPO = re.compile(r"https://github\.com/([A-Za-z0-9-]{1,39})/([\w.-]{1,100})/?", re.ASCII)
SHA = re.compile("[0-9a-f]{40}")
PATH = re.compile(r"[\w./@()\[\] +-]{1,160}")

MAIN_NAMES = {"main", "app", "index", "server", "model", "models", "train", "predict", "routes", "views", "api"}

MAX_FILES = 20
MAX_FILE_BYTES = 200_000  # of these, the first 32,000 characters are kept (pipeline/texts.py)
MAX_NOTEBOOK_BYTES = 1_500_000  # a notebook holds images, and only its text is kept
TIME_LIMIT_SECONDS = 25
NOT_CHOSEN = f"not among the {MAX_FILES} most important files"
LINK, SUBMODULE = "120000", "160000"  # how Git marks them
README, MAIN, FIRST_OF_KIND, CODE, PROJECT, REST = range(6)  # the order in which files are chosen


@dataclass(frozen=True)
class RepositoryCopy:
    revision: str | None
    sources: dict[str, str]  # path -> text of the files that were read
    listing: list[dict[str, Any]]  # every file of the repository, with a status and a reason


def reachable(url: str) -> bool:
    """One HEAD, with TLS to the original name and a pinned public IPv4 address."""
    try:
        target = urlsplit(url)
        host = target.hostname
        if not host or target.scheme != "https" or target.username is not None or target.port not in (None, 443):
            return False
        addresses = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        ips = [ipaddress.IPv4Address(item[4][0]) for item in addresses]
        if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
            return False
        path = target.path or "/"
        if target.query:
            path += "?" + target.query
        with socket.create_connection((str(ips[0]), 443), timeout=3) as raw:
            with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as secure:
                connection = http.client.HTTPConnection(host, timeout=3)
                connection.sock = secure
                try:
                    connection.request("HEAD", path)
                    return 200 <= connection.getresponse().status < 300
                finally:
                    connection.close()
    except (ValueError, OSError, http.client.HTTPException):
        return False


def choose_files(tree: list[dict]) -> list[dict]:
    """README and main files first, then one file of every kind, then the largest files of every folder in turn.

    One of every kind: so the evaluators see that there are tests, a database or a list of packages.
    Taking turns keeps one big folder, such as the website, from hiding the rest.
    """
    ranked = sorted((entry for entry in tree if _refusal(entry) is None), key=_rank)
    kinds: set[Category] = set()
    taken: Counter[tuple[int, str]] = Counter()
    turns: dict[str, tuple[int, int]] = {}
    for entry in ranked:
        path, group = entry["path"], _rank(entry)[0]
        kind, folder = classify(path).category, path.rpartition("/")[0]
        if group > MAIN and kind not in kinds:
            turns[path] = (FIRST_OF_KIND, 0)
        else:
            turns[path] = (group, taken[group, folder])
            taken[group, folder] += 1
        kinds.add(kind)
    return sorted(ranked, key=lambda entry: (*turns[entry["path"]], _rank(entry)))[:MAX_FILES]


def _refusal(entry: dict) -> tuple[EntryStatus, str] | None:
    """Why a file is not read, or None when it may be read."""
    path = entry.get("path", "")
    if entry.get("mode") == LINK:
        return EntryStatus.REJECTED, "a link, never followed"
    if entry.get("mode") == SUBMODULE:
        return EntryStatus.UNSUPPORTED, "another repository inside this one"
    if entry.get("mode") not in ("100644", "100755") or not PATH.fullmatch(path) or not SHA.fullmatch(entry.get("sha", "")):
        return EntryStatus.REJECTED, "unusual path or kind of entry"
    kind = classify(path)
    if kind.status != EntryStatus.ACCEPTED:
        return kind.status, kind.reason
    limit = MAX_NOTEBOOK_BYTES if path.lower().endswith(".ipynb") else MAX_FILE_BYTES
    if entry.get("size", 0) > limit:
        return EntryStatus.FAILED, f"larger than {limit // 1000:,} KB"
    return None if entry.get("size", 0) > 0 else (EntryStatus.SKIPPED, "empty")


def _rank(entry: dict) -> tuple:
    path = entry["path"].lower()
    parts = path.split("/")
    name, stem, category = parts[-1], parts[-1].split(".")[0], classify(path).category
    is_code = category not in (Category.DOCUMENTATION, Category.CONFIGURATION, Category.DATA, Category.DEPLOYMENT, Category.DEPENDENCIES)
    is_main_code = is_code and category != Category.TESTS and not {"types", "migrations"} & set(parts[:-1])
    group = (
        README if name.startswith("readme") and len(parts) == 1
        else MAIN if is_main_code and stem in MAIN_NAMES
        else CODE if is_main_code and not name.endswith((".css", ".scss"))
        else PROJECT if category in (Category.DEPENDENCIES, Category.DEPLOYMENT)
        else REST
    )
    return group, len(parts), -min(entry["size"], MAX_CHARACTERS), path


def read_repository(url: str) -> RepositoryCopy:
    match = REPO.fullmatch(url.removesuffix(".git"))
    if not match or match[2].strip(".") == "":
        raise RequestValidationFailed("Use a public GitHub repository URL.")
    api = f"https://api.github.com/repos/{match[1]}/{match[2]}"
    deadline = monotonic() + TIME_LIMIT_SECONDS
    token = get_settings().github_token.get_secret_value()
    api_headers = {"Authorization": f"Bearer {token}"} if token else {}
    with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as client:

        def fetch(address: str, limit: int, headers: dict[str, str]) -> bytes:
            with client.stream("GET", address, headers={"Accept-Encoding": "identity", **headers}) as response:
                _check_rate_limit(response)
                response.raise_for_status()
                body = bytearray()
                for part in response.iter_bytes(16384):
                    body.extend(part)
                    if len(body) > limit or monotonic() > deadline:
                        raise ValueError("too large or too slow")
                return bytes(body)

        try:
            commit = json.loads(fetch(api + "/commits/HEAD", 2_000_000, api_headers))["sha"]
            if not SHA.fullmatch(commit):
                raise ValueError("not a commit")
            answer = json.loads(fetch(f"{api}/git/trees/{commit}?recursive=1", 7_000_000, api_headers))
            tree = answer["tree"]
            raw = f"https://raw.githubusercontent.com/{match[1]}/{match[2]}/{commit}/"
            files: dict[str, str] = {}
            results: dict[str, tuple[EntryStatus, str]] = {}
            for entry in choose_files(tree):
                content = fetch(raw + quote(entry["path"]), MAX_NOTEBOOK_BYTES, {})
                try:
                    files[entry["path"]], note = _file_text(entry, content)
                    results[entry["path"]] = EntryStatus.ACCEPTED, note
                except UnreadableTextError as problem:
                    results[entry["path"]] = EntryStatus.FAILED, str(problem)
            return RepositoryCopy(commit, files, _listing(tree, results, answer.get("truncated") is True))
        except (KeyError, ValueError, TypeError, AttributeError, httpx.HTTPError) as error:
            raise RequestValidationFailed(
                "This repository could not be read. Check that it exists, is public and is not empty."
            ) from error


def _check_rate_limit(response: httpx.Response) -> None:
    if response.status_code == 429 or (
        response.status_code == 403 and response.headers.get("x-ratelimit-remaining") == "0"
    ):
        raise RateLimitedError(
            "GitHub's hourly limit is reached. Try again later, or set GITHUB_TOKEN on the server for a higher limit."
        )


def _file_text(entry: dict, content: bytes) -> tuple[str, str]:
    """The readable text of one file and a note. An error when it is not the file from the list."""
    if hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest() != entry["sha"]:
        raise UnreadableTextError("changed while it was read")
    return text_of(entry["path"], content)


def _listing(tree: list[dict], results: dict[str, tuple[EntryStatus, str]], cut_off: bool) -> list[dict[str, Any]]:
    files = [ListedFile("(more files)", EntryStatus.FAILED, "GitHub shows only a part of this large list", files=0)] if cut_off else []
    for entry in tree:
        if entry.get("type") == "tree" or entry.get("mode") == "040000":
            continue  # a folder
        path = str(entry.get("path", ""))
        status, reason = results.get(path) or _refusal(entry) or (EntryStatus.SKIPPED, NOT_CHOSEN)
        files.append(ListedFile(shown(path), status, reason, entry.get("size") or 0, f"git:{str(entry.get('sha', ''))[:40]}"))
    return summarise(files)
