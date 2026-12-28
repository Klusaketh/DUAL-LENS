"""Writes submission.md: one structured text with all evidence, the same for both evaluators.

Everything that a team wrote stands inside fenced blocks that are longer than any fence in the text itself. So a team
cannot add an own heading, for example a false "Excluded Files Summary". Headings and notes outside the blocks are ours.
"""

import re
from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

from app.ai.input_package import SourceSegment
from app.ai.prompts import escape_markers
from app.pipeline import facts
from app.pipeline.classify import Category
from app.pipeline.collect import UPLOAD, SourceFile

SECTION_OF = {
    Category.BACKEND: "Backend Implementation", Category.FRONTEND: "Frontend Implementation",
    Category.DATABASE: "Database Implementation", Category.AI: "AI and ML Components",
    Category.CONFIGURATION: "Configuration Summary", Category.DEPENDENCIES: "Dependencies",
    Category.DOCUMENTATION: "Documentation", Category.PRESENTATION: "Presentation Content",
    Category.TESTS: "Testing Evidence", Category.DEPLOYMENT: "Deployment Information",
    Category.DATA: "Supporting Evidence", Category.OTHER: "Supporting Evidence",
}
SECTIONS = (
    "Submission Overview", "Anonymous Submission ID", "Problem Statement", "Proposed Solution", "Technology Stack",
    "Project Architecture", "Project Directory Structure", "Application Entry Points", "Backend Implementation",
    "Frontend Implementation", "Database Implementation", "API Definitions", "AI and ML Components", "Configuration Summary",
    "Dependencies", "Documentation", "Presentation Content", "Testing Evidence", "Deployment Information", "Supporting Evidence",
    "Missing Evidence", "Processing Limitations", "Excluded Files Summary",
)
NOTHING = "Nothing was found."
# The evaluators must be able to tell what a team says from what our program saw. Nothing here was ever executed.
CLAIM = "Written by the team in the form. This is a claim, nobody has checked it:"
DOCUMENTS = "Text of the team in its documents. These are claims, nobody has checked them:"
FILES = "Content of the files. The files exist, but nothing was executed:"
TEST_FILES = "Content of the test files. They were not run, so nobody knows whether they pass:"
SAID_BEFORE = {Category.DOCUMENTATION: DOCUMENTS, Category.PRESENTATION: DOCUMENTS, Category.TESTS: TEST_FILES}
MAX_EXCLUDED_LINES = 60


def fenced(text: str) -> str:
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{escape_markers(text)}\n{fence}"


def label(segment: SourceSegment) -> str:
    """An evaluator must name exactly this file and number when it quotes the block."""
    return f"[file: {escape_markers(segment.file_name)} | {segment.segment_type} {segment.number}]"


def _bullets(lines: Iterable[str]) -> str:
    return "\n".join(f"- {line}" for line in lines)


@dataclass(frozen=True)
class ProjectText:
    """What the team wrote into the form, already cleaned."""

    title: str = ""
    description: str = ""
    problem: str = ""
    solution: str = ""
    technology: str = ""


@dataclass
class Document:
    """The parts of submission.md. `limitations` are sentences by our program."""

    anonymous_id: str
    project: ProjectText
    files: list[SourceFile]
    limitations: list[str] = field(default_factory=list)

    def render(self, chosen: Collection[SourceSegment]) -> str:
        bodies: dict[str, list[str]] = {section: [] for section in SECTIONS}
        used = {segment.file_name for segment in chosen}
        left_out = [(file, "left out because of the size limit" if file.segments else file.reason or file.status.value.lower())
                    for file in self.files if not (file.segments and file.name in used)]
        self._add_form(bodies)
        self._add_facts(bodies)
        category = {file.name: file.category for file in self.files if file.segments}
        introduced: set[str] = set()
        for segment in chosen:
            section = SECTION_OF[category[segment.file_name]]
            if section not in introduced:
                bodies[section].append(SAID_BEFORE.get(category[segment.file_name], FILES))
                introduced.add(section)
            bodies[section].append(f"{label(segment)}\n{fenced(segment.text)}")
        bodies["Missing Evidence"] = _missing([section for section in SECTIONS[:-3] if not bodies[section]], left_out)
        bodies["Processing Limitations"] = [_bullets(self.limitations) or "None."]
        bodies["Excluded Files Summary"] = _excluded(left_out)
        return "\n\n".join(part for section in SECTIONS for part in (f"# {section}", *(bodies[section] or [NOTHING]))) + "\n"

    def _add_form(self, bodies: dict[str, list[str]]) -> None:
        total, read = sum(file.files for file in self.files), sum(bool(file.segments) for file in self.files)
        bodies["Submission Overview"] = [
            CLAIM, fenced(f"Title: {self.project.title}\n\n{self.project.description}".strip()),
            f"Files handed in or linked: {total:,}. Read: {read:,}."]
        bodies["Anonymous Submission ID"] = [self.anonymous_id]
        for section, text in (("Problem Statement", self.project.problem), ("Proposed Solution", self.project.solution),
                              ("Technology Stack", self.project.technology)):
            if text:
                bodies[section] += [CLAIM, fenced(text)]

    def _add_facts(self, bodies: dict[str, list[str]]) -> None:
        def add(section: str, sentence: str, lines: Iterable[str]) -> None:
            if text := "\n".join(lines):
                bodies[section] += [sentence, fenced(text)]

        sources = [file for file in self.files if file.origin != UPLOAD]
        parts = Counter(file.category for file in sources if file.files == 1 and file.language)
        libraries = sorted({(library, file.name) for file in sources for library in facts.ai_libraries(file.text)})
        add("Technology Stack", "Languages of the source files:", (f"{name}: {facts.counted(count, 'file')}" for name, count in facts.languages(sources)))
        add("Technology Stack", "Packages named in the dependency files:", [", ".join(facts.packages(sources))])
        add("Project Architecture", "Parts recognized from folders and file types:",
            (f"{SECTION_OF[category].removesuffix(' Implementation')}: {facts.counted(count, 'file')}" for category, count in sorted(parts.items())))
        add("Project Directory Structure", "Remarks in brackets are ours:", facts.folder_tree(self.files))
        add("Application Entry Points", "Found by name or by a typical first line:", facts.entry_points(sources))
        add("API Definitions", "Found in the source code:", facts.routes(sources))
        add("AI and ML Components", "Libraries that the source code uses:",
            (f"{library} ({name})" for library, name in libraries[:facts.MAX_LINES]))


def _missing(empty: list[str], left_out: list[tuple[SourceFile, str]]) -> list[str]:
    """A file that exists, but whose text is not here, is not missing in the project. So it is named here."""
    if not empty:
        return ["Every section has content."]
    hidden = Counter(SECTION_OF[file.category] for file, _ in left_out if file.files == 1)
    lines = (f"{section}: {facts.counted(hidden[section], 'file')} without its text here (see the last section)" if hidden[section]
             else f"{section}: nothing was recognized" for section in empty)
    return ["These sections are empty. The project can still contain something that our program did not recognize:", _bullets(lines)]


def _excluded(left_out: list[tuple[SourceFile, str]]) -> list[str]:
    if not left_out:
        return ["No file was excluded."]
    reasons: Counter[str] = Counter()
    for file, reason in left_out:
        reasons[reason] += file.files
    names = [f"{file.path}: {reason}" for file, reason in left_out]
    if len(names) > MAX_EXCLUDED_LINES:
        names[MAX_EXCLUDED_LINES:] = [f"... and {len(names) - MAX_EXCLUDED_LINES} more lines"]
    by_reason = sorted(reasons.items(), key=lambda item: (-item[1], item[0]))
    return ["Number of files by reason:", _bullets(f"{reason}: {count:,}" for reason, count in by_reason), fenced("\n".join(names))]
