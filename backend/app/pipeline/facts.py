"""What the files themselves say about a project. Simple patterns, no judgement and no AI.

The patterns find the usual ways of writing things. A project can have more than they find, so the text for the
evaluators says "found", never "missing in the project".
"""

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.pipeline.collect import SourceFile

MAX_LINES = 60  # of every list
MAX_TREE_LINES = 120

# --- AI and machine learning -------------------------------------------------------------

AI_LIBRARIES = {
    "sklearn": "scikit-learn", "tensorflow": "TensorFlow", "torch": "PyTorch", "keras": "Keras", "xgboost": "XGBoost",
    "lightgbm": "LightGBM", "catboost": "CatBoost", "transformers": "Transformers", "sentence_transformers": "Sentence Transformers",
    "spacy": "spaCy", "nltk": "NLTK", "cv2": "OpenCV", "mediapipe": "MediaPipe", "ultralytics": "Ultralytics", "whisper": "Whisper",
    "openai": "OpenAI client", "anthropic": "Anthropic client", "google.generativeai": "Google Gemini client",
    "langchain": "LangChain", "llama_index": "LlamaIndex", "faiss": "FAISS", "chromadb": "Chroma", "statsmodels": "statsmodels",
}
_AI_IMPORT = re.compile(
    r"^[ \t]{0,20}(?:from|import)[ \t]+(" + "|".join(re.escape(name) for name in sorted(AI_LIBRARIES, key=len, reverse=True)) + r")\b"
    r"|\b(?:from|require\()[ \t]{0,3}[\"'](?:@langchain/[\w-]{1,40}|(openai|langchain|@tensorflow/tfjs|@anthropic-ai/sdk))[\"']", re.MULTILINE)


def ai_libraries(text: str) -> set[str]:
    found = set()
    for match in _AI_IMPORT.finditer(text):
        name = match[1] or match[2] or "langchain"
        found.add(AI_LIBRARIES.get(name, {"@tensorflow/tfjs": "TensorFlow.js", "@anthropic-ai/sdk": "Anthropic client"}.get(name, name)))
    return found


def uses_ai(text: str) -> bool:
    return _AI_IMPORT.search(text) is not None


# --- Entry points and addresses of the API -----------------------------------------------

_START_NAMES = {"main", "app", "index", "server", "manage", "program", "application", "wsgi", "asgi", "run"}
_START_CODE = re.compile(
    r"^if __name__ == [\"']__main__[\"']|\bpublic static void main\(|^fun main\(|^func main\(\)|^(?:int|void) main\(", re.MULTILINE)
_ROUTES = (
    re.compile(r"@\w{1,40}(?:\.\w{1,40})?\.(get|post|put|patch|delete|route|websocket)\(\s{0,20}[\"']([^\"'\n]{1,200})[\"']"),  # FastAPI, Flask
    re.compile(r"\b(?:app|router|server|api)\.(get|post|put|patch|delete|all)\(\s{0,20}[\"'`](/[^\"'`\n]{0,200})[\"'`]"),  # Express
    re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\(\s{0,20}(?:value|path)?\s{0,3}=?\s{0,3}\{?\s{0,3}\"([^\"\n]{1,200})\""),  # Spring
    re.compile(r"^\s{0,20}(path|re_path)\(\s{0,20}r?[\"']([^\"'\n]{0,200})[\"']\s{0,5},", re.MULTILINE),  # Django
)


_METHODS = {"get", "post", "put", "patch", "delete", "websocket"}


def _line(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def entry_points(files: Iterable["SourceFile"]) -> list[str]:
    found = []
    for file in files:
        if not file.text or not file.language or file.category.value == "tests":
            continue
        start = _START_CODE.search(file.text)
        if start:
            found.append(f"{file.name}: starts a program in line {_line(file.text, start.start())}")
        elif PurePosixPath(file.path).stem.lower() in _START_NAMES and file.path.count("/") <= 4:
            found.append(f"{file.name}: named like a start file")
    return found[:MAX_LINES]


def defines_routes(text: str) -> bool:
    return any(pattern.search(text) for pattern in _ROUTES)


def routes(files: Iterable["SourceFile"]) -> list[str]:
    found = []
    for file in files:
        if file.category.value == "tests" or not file.language:
            continue
        text = file.text
        by_line: dict[int, str] = {}  # two patterns can find the same line
        for pattern in _ROUTES:
            for match in pattern.finditer(text):
                method = match[1].upper() if match[1].lower() in _METHODS else "ANY"
                line = _line(text, match.start(1))
                by_line.setdefault(line, f"{method} {match[2] or '/'} ({file.name}, line {line})")
        found += [entry for _, entry in sorted(by_line.items())]
    return found[:MAX_LINES]


# --- Overview ----------------------------------------------------------------------------


def counted(number: int, thing: str) -> str:
    return f"{number:,} {thing}{'' if number == 1 else 's'}"


def languages(files: Iterable["SourceFile"]) -> list[tuple[str, int]]:
    counts = Counter(file.language for file in files if file.language and file.files == 1 and file.status.value != "UNSUPPORTED")
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


_NAME = r"(@?[A-Za-z][\w./-]{1,60})"
# The usual files with packages. Only patterns: such a file is never installed, run or opened as a program.
_PACKAGE_FILES = (
    (re.compile(r"^requirements[\w.-]*\.txt$"), re.compile(rf"^\s{{0,4}}{_NAME}(?:\[[\w,. -]{{1,60}}\])?\s{{0,3}}(?:[=<>~!;#@].*)?$", re.MULTILINE)),
    (re.compile(r"^pyproject\.toml$"), re.compile(rf"^\s{{0,8}}\"{_NAME}(?:\[[\w,. -]{{1,60}}\])?\s{{0,3}}(?:[=<>~!;@][^\"\n]*)?\",?\s*$", re.MULTILINE)),
    (re.compile(r"^pubspec\.yaml$"), re.compile(rf"^  {_NAME}:", re.MULTILINE)),
    (re.compile(r"^pom\.xml$"), re.compile(rf"<dependency>[^@]{{0,300}}?<artifactId>\s{{0,20}}{_NAME}\s{{0,20}}</artifactId>")),
    (re.compile(r"^build\.gradle(?:\.kts)?$"), re.compile(r"(?:implementation|api|compile|testImplementation)[ (]{1,3}[\"']([\w.-]{1,80}:[\w.-]{1,80})")),
    (re.compile(r"^go\.mod$"), re.compile(r"^\s{0,8}(?:require )?([\w.-]{1,60}\.[\w./-]{1,100}) v\d", re.MULTILINE)),
    (re.compile(r"\.csproj$"), re.compile(r"<PackageReference Include=\"([\w.-]{1,100})\"")),
)
_NOT_A_PACKAGE = {"flutter", "sdk", "uses-material-design", "assets", "fonts"}


def _package_json(text: str) -> list[str]:
    try:
        data = json.loads(text)
        return [name for part in ("dependencies", "devDependencies") for name in data.get(part) or {}]
    except (ValueError, AttributeError, TypeError, RecursionError):
        return []


def packages(files: Iterable["SourceFile"]) -> list[str]:
    """Names from the usual files (requirements.txt, package.json, ...). A hint for the reader, not a complete list."""
    names: dict[str, None] = {}
    for file in files:
        base = PurePosixPath(file.path).name.lower()
        found = _package_json(file.text) if base == "package.json" else [
            name for kind, pattern in _PACKAGE_FILES if kind.search(base) for name in pattern.findall(file.text)]
        for name in found:
            if name.lower() not in _NOT_A_PACKAGE:
                names.setdefault(name[:100])
    return list(names)[:MAX_LINES]


def folder_tree(files: Iterable["SourceFile"]) -> list[str]:
    """The folders and files of the repository or archive, with what was not read."""
    lines = []
    shown: set[str] = set()
    for file in sorted((file for file in files if file.origin != "upload"), key=lambda file: file.path):
        parts = file.path.strip("/").split("/")
        for depth in range(1, len(parts)):
            folder = "/".join(parts[:depth])
            if folder not in shown:
                shown.add(folder)
                lines.append("  " * (depth - 1) + parts[depth - 1] + "/")
        note = "" if file.segments else f"  [{file.reason or file.status.value.lower()}]"
        count = f" ({counted(file.files, 'file')})" if file.files > 1 else ""
        lines.append("  " * (len(parts) - 1) + parts[-1] + ("/" if file.path.endswith("/") else "") + count + note)
    if len(lines) > MAX_TREE_LINES:
        return lines[:MAX_TREE_LINES] + [f"... and {len(lines) - MAX_TREE_LINES} more lines"]
    return lines
