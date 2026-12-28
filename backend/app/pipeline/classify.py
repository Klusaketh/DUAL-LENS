"""What kind of file is this, and may we read it? Only the path and the size decide, never the content.

This file uses only the standard library, because the separate reading process needs it too.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

from app.files.archive import EntryStatus


class Category(StrEnum):
    DOCUMENTATION = "documentation"
    PRESENTATION = "presentation"
    BACKEND = "backend"
    FRONTEND = "frontend"
    DATABASE = "database"
    AI = "ai"
    TESTS = "tests"
    DEPENDENCIES = "dependencies"
    CONFIGURATION = "configuration"
    DEPLOYMENT = "deployment"
    DATA = "data"
    OTHER = "other"


@dataclass(frozen=True)
class Classification:
    category: Category
    language: str = ""
    status: EntryStatus = EntryStatus.ACCEPTED
    reason: str = ""


LANGUAGES = {
    "py": "Python", "java": "Java", "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript", "vue": "Vue", "svelte": "Svelte", "html": "HTML", "htm": "HTML",
    "css": "CSS", "scss": "CSS", "sql": "SQL", "c": "C", "h": "C", "cc": "C++", "cpp": "C++", "hpp": "C++", "cs": "C#",
    "kt": "Kotlin", "scala": "Scala", "go": "Go", "rs": "Rust", "php": "PHP", "rb": "Ruby", "swift": "Swift",
    "dart": "Dart", "r": "R", "sh": "Shell", "ino": "Arduino", "ipynb": "Jupyter notebook", "prisma": "Prisma",
}
SCREEN_LANGUAGES = {"html", "htm", "css", "scss", "jsx", "tsx", "vue", "svelte", "dart", "swift"}
TEXTS = {"md", "txt", "rst"}
SETTINGS = {"json", "yaml", "yml", "xml", "toml", "ini", "cfg", "properties", "gradle", "conf"}
TABLES = {"csv", "tsv"}
READABLE = set(LANGUAGES) | TEXTS | SETTINGS | TABLES

# --- Not needed for the evaluation -------------------------------------------------------

SKIPPED_FOLDERS = {
    **dict.fromkeys((".git", ".svn", ".hg"), "internal folder of the version control"),
    **dict.fromkeys(("node_modules", "bower_components", "vendor", "site-packages", "pods", "third_party", "bootstrap"), "installed packages"),
    **dict.fromkeys((".venv", "venv", "env", "virtualenv"), "virtual environment"),
    **dict.fromkeys(("dist", "build", "out", "target", "bin", "obj", ".next", ".nuxt", ".output", "deriveddata"), "build output"),
    **dict.fromkeys(("__pycache__", ".cache", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".gradle", ".dart_tool",
                     ".ipynb_checkpoints", "coverage", ".nyc_output"), "cache"),
    **dict.fromkeys((".idea", ".vscode", ".vs", ".settings"), "settings of the editor"),
    **dict.fromkeys(("tmp", "temp", "logs"), "temporary files"),
    "__macosx": "system files",
}
# "env" is also a good name for own code, for example for the environment of a learning agent.
_INSIDE_A_VIRTUAL_ENVIRONMENT = {"lib", "lib64", "scripts", "bin", "include", "share", "etc", "pyvenv.cfg"}
GENERATED_NAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "npm-shrinkwrap.json", "poetry.lock", "pipfile.lock", "uv.lock",
    "composer.lock", "cargo.lock", "gemfile.lock", "go.sum", "pubspec.lock", "podfile.lock", "flake.lock",
}
GENERATED = re.compile(r"\.(?:min\.(?:js|css)|map|d\.ts|bundle\.js|chunk\.js|pyc|pyo|class|log)$|(?:^|/)(?:\.ds_store|thumbs\.db|desktop\.ini)$")
COPIED_LIBRARY = re.compile(
    r"(?:^|/)(?:(?:jquery|bootstrap|popper|font-?awesome|tailwindcss?|normalize|modernizr|p5|katex)(?:[.-][\w.-]+)?"
    r"|(?:d3|three|chart|moment|lodash|underscore|angular|react|vue|axios|socket\.io|leaflet|plotly)[.-]v?\d[\w.-]*)\.(?:js|css)$")
SECRET_FILES = re.compile(
    r"(?:^|/)(?:\.env(?:\.(?!example$|sample$|template$)[\w.-]+)?|id_(?:rsa|dsa|ecdsa|ed25519)(?:\.pub)?|\.npmrc|\.pypirc|\.netrc|"
    r"\.htpasswd|credentials(?:\.json)?|service[-_]?account[\w-]*\.json|firebase-adminsdk[\w-]*\.json|secrets?\.(?:json|ya?ml|toml|txt|py))$"
    r"|\.(?:pem|key|p12|pfx|jks|keystore|ppk|kdbx)$")
LICENCE = re.compile(r"(?:^|/)(?:licen[sc]e|copying|notice|copyright)(?:\.(?:md|txt))?$")

# --- Not readable ------------------------------------------------------------------------

UNREADABLE = {
    **dict.fromkeys(("exe", "dll", "so", "dylib", "bin", "msi", "apk", "ipa", "app", "deb", "rpm", "o", "a", "lib", "wasm", "elf",
                     "hex", "bat", "cmd", "ps1", "vbs", "scr", "com"), "a program, never opened"),
    **dict.fromkeys(("png", "jpg", "jpeg", "gif", "webp", "bmp", "ico", "tif", "tiff", "svg", "psd", "ai", "fig", "xcf", "heic"),
                    "an image: reading text from images (OCR) is not approved"),
    **dict.fromkeys(("mp4", "mov", "avi", "mkv", "webm", "mp3", "wav", "ogg", "m4a", "flac"), "audio or video"),
    **dict.fromkeys(("pkl", "pickle", "h5", "hdf5", "pt", "pth", "onnx", "joblib", "keras", "safetensors", "tflite", "pb", "npy",
                     "npz", "model", "weights"), "a trained model or stored data, never loaded"),
    **dict.fromkeys(("xlsx", "xls", "ods", "db", "sqlite", "sqlite3", "mdb", "parquet", "feather", "avro"), "a data file"),
    **dict.fromkeys(("zip", "jar", "war", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz", "iso", "dmg"),
                    "an archive inside the project, not opened"),
    **dict.fromkeys(("ttf", "otf", "woff", "woff2", "eot"), "a font"),
}
DOCUMENTS = {"pdf", "docx", "pptx", "doc", "ppt", "odt", "odp"}

# --- Kinds -------------------------------------------------------------------------------

DEPENDENCY_NAMES = re.compile(
    r"^(?:requirements[\w.-]*\.txt|package\.json|pyproject\.toml|setup\.(?:py|cfg)|pipfile|environment\.ya?ml|pom\.xml|build\.gradle(?:\.kts)?|"
    r"settings\.gradle(?:\.kts)?|go\.mod|cargo\.toml|composer\.json|gemfile|pubspec\.yaml|podfile|[\w.-]+\.csproj|platformio\.ini)$")
DEPLOYMENT_NAMES = re.compile(
    r"^(?:dockerfile[\w.-]*|(?:docker-)?compose[\w.-]*\.ya?ml|procfile|vercel\.json|netlify\.toml|render\.ya?ml|railway\.(?:json|toml)|"
    r"fly\.toml|app\.ya?ml|cloudbuild\.ya?ml|jenkinsfile|makefile|nginx[\w.-]*\.conf|serverless\.ya?ml|firebase\.json|[\w.-]+\.tf)$")
DEPLOYMENT_FOLDERS = {"k8s", "kubernetes", "helm", "deploy", "deployment", "terraform", "workflows"}
TEST_FOLDERS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "cypress"}
TEST_NAME = re.compile(r"^(?:test_.+|.+_test|.+\.(?:test|spec)|.+tests?)\.\w+$")
AI_FOLDERS = {"ml", "ai", "training", "notebooks", "inference", "machine_learning"}
AI_STEMS = {"train", "training", "predict", "prediction", "inference", "classifier", "model_training", "embeddings"}
SERVER_FOLDERS = {"backend", "server", "api", "routes", "controllers", "services", "middleware", "functions", "lambda"}
SCREEN_FOLDERS = {"frontend", "client", "web", "public", "components", "pages", "views", "templates", "static", "ui", "screens"}
DATABASE_FOLDERS = {"migrations", "migration", "database", "db", "sql", "schema", "prisma"}


def _extension(name: str) -> str:
    return name.rsplit(".", 1)[-1] if "." in name[1:] else ""


def skipped_folder(parts: Sequence[str]) -> int | None:
    """The position of the first folder that is skipped with everything inside. The last part is the file."""
    lower = [part.lower() for part in parts]
    for index, folder in enumerate(lower[:-1]):
        if folder in SKIPPED_FOLDERS and (folder != "env" or lower[index + 1] in _INSIDE_A_VIRTUAL_ENVIRONMENT):
            return index
    return None


def classify(path: str) -> Classification:
    """The same path always gives the same answer."""
    lower = path.lower()
    parts = PurePosixPath(lower).parts or ("",)
    if (position := skipped_folder(parts)) is not None:
        return Classification(Category.OTHER, status=EntryStatus.SKIPPED, reason=SKIPPED_FOLDERS[parts[position]])
    *folders, name = parts
    extension = _extension(name)
    if SECRET_FILES.search(lower):
        return Classification(Category.CONFIGURATION, status=EntryStatus.SKIPPED, reason="may contain secrets, never read")
    if name in GENERATED_NAMES or GENERATED.search(lower):
        return Classification(Category.OTHER, status=EntryStatus.SKIPPED, reason="generated file")
    if COPIED_LIBRARY.search(lower):
        return Classification(Category.OTHER, status=EntryStatus.SKIPPED, reason="copy of a public library")
    if LICENCE.search(lower):
        return Classification(Category.DOCUMENTATION, status=EntryStatus.SKIPPED, reason="licence text")
    category = _category(folders, name, extension)
    if reason := UNREADABLE.get(extension):
        return Classification(category, status=EntryStatus.UNSUPPORTED, reason=reason)
    if extension in DOCUMENTS:
        return Classification(Category.DOCUMENTATION, status=EntryStatus.UNSUPPORTED,
                              reason="a document: upload it directly, only then it is read")
    if extension not in READABLE and not (DEPENDENCY_NAMES.match(name) or DEPLOYMENT_NAMES.match(name) or name.startswith((".env.", "readme"))):
        return Classification(category, status=EntryStatus.UNSUPPORTED, reason="unknown kind of file")
    return Classification(category, LANGUAGES.get(extension, ""))


def _category(folders: list[str], name: str, extension: str) -> Category:
    within, stem = set(folders), name.split(".")[0]
    is_code = extension in LANGUAGES
    if is_code and (within & TEST_FOLDERS or TEST_NAME.match(name)):
        return Category.TESTS
    if DEPLOYMENT_NAMES.match(name) or (within & DEPLOYMENT_FOLDERS and extension in SETTINGS | {"tf", "sh"}):
        return Category.DEPLOYMENT
    if DEPENDENCY_NAMES.match(name):
        return Category.DEPENDENCIES
    if name.startswith("readme") or extension in TEXTS | DOCUMENTS:
        return Category.DOCUMENTATION
    if extension in TABLES or extension in ("xlsx", "xls", "parquet", "db", "sqlite", "sqlite3"):
        return Category.DATA
    if extension in ("sql", "prisma") or (within & DATABASE_FOLDERS and is_code):
        return Category.DATABASE
    if extension == "ipynb" or (extension in ("py", "r") and (within & AI_FOLDERS or stem in AI_STEMS)):
        return Category.AI
    if extension in SETTINGS or name.startswith(".") or ".config." in name:
        return Category.CONFIGURATION
    if extension in SCREEN_LANGUAGES:
        return Category.FRONTEND
    if extension in ("js", "mjs", "cjs", "ts"):
        return Category.FRONTEND if within & SCREEN_FOLDERS and not within & SERVER_FOLDERS else Category.BACKEND
    return Category.BACKEND if is_code else Category.OTHER
