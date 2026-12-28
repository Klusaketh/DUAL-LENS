"""Source code as a list of tokens: without comments, imports, spaces and line breaks.

Two comparisons find two kinds of copies:
- "same code": names stay. Numbers and texts in quotes are replaced by one sign each.
- "same structure": all names are replaced too, so renaming the variables does not help. It needs a longer run, and it
  ignores very simple code (lists of data, rows of HTML), because that looks the same in every project.

The numbers were chosen by comparing unrelated open source packages, see docs/PLAGIARISM_DETECTION.md.
Nothing is parsed as a program or executed.
"""

import re
from bisect import bisect_right
from dataclasses import dataclass

from app.similarity.fingerprints import NOT_USED, run_hashes, winnow

SAME_CODE = (20, 16)  # length of a run, window: 35 equal tokens in a row are always found
SAME_STRUCTURE = (40, 20)  # 59 equal tokens in a row
MIN_DIFFERENT_TOKENS = 10  # in one run of the second comparison

# No repetition can step back, and an unfinished comment or text ends with the file. So no file makes this slow.
_TOKEN = re.compile(
    r"(?P<comment>//[^\n]*+|/\*(?:[\s\S]*?\*/|[\s\S]*+)|<!--(?:[\s\S]*?-->|[\s\S]*+))"
    r"|(?P<hash>(?<![\w'\"&])#[^\n]*+)"
    r"|(?P<text>\"\"\"(?:[\s\S]*?\"\"\"|[\s\S]*+)|'''(?:[\s\S]*?'''|[\s\S]*+)"
    r"|\"(?:\\.|[^\"\\\n])*+\"?|'(?:\\.|[^'\\\n])*+'?|`(?:\\[\s\S]|[^`\\])*+`?)"
    r"|(?P<number>\b\d[\w.]*+)|(?P<name>[A-Za-z_$][\w$]*+)|(?P<sign>[^\s\w])")
_IMPORT = re.compile(
    r"^[ \t]*+(?:import|from|using|use|package|#include|export \* from|(?:const|let|var) [\w{}, ]{1,200} = require)\b[^\n]*+", re.MULTILINE)
_WITHOUT_IMPORTS = {"sql", "html", "htm", "css", "scss"}
_HASH_COMMENTS = {"py", "rb", "sh", "r", "ipynb"}
_KEYWORDS = frozenset(
    "if else elif for while do return def class function const let var new try catch except finally raise throw with as async "
    "await switch case break continue in of is not and or null none nil true false static public private protected void int "
    "float double string bool boolean char long extends implements interface enum struct lambda yield this self super "
    "print foreach match when fn func let mut impl trait".split())
_SQL = frozenset(
    "select insert update delete create alter drop table view index from where join left right inner outer on group order by "
    "having into values set primary foreign key references not null unique default and or as in is like between limit".split())
_NUMBER, _TEXT, _NAME = "0", '"', "a"  # these signs stand for all numbers, all texts in quotes and all names


@dataclass(frozen=True)
class Tokens:
    """`starts`: where each token begins in the text of the file."""

    names: list[str]
    structure: list[str]
    starts: list[int]


def read_tokens(path: str, text: str) -> Tokens:
    extension = path.lower().rsplit(".", 1)[-1]
    keywords = _SQL if extension == "sql" else _KEYWORDS
    names, structure, starts = [], [], []
    if extension not in _WITHOUT_IMPORTS:
        text = _IMPORT.sub(lambda match: " " * len(match[0]), text)  # the positions stay the same
    for match in _TOKEN.finditer(text):
        kind, token = match.lastgroup, match[0]
        if kind == "comment" or (kind == "hash" and extension in _HASH_COMMENTS):
            continue
        if kind == "hash":  # a colour in CSS, a private field in JavaScript, "#define" in C
            token = "#"
        elif kind == "number":
            token = _NUMBER
        elif kind == "text":
            token = _TEXT
        elif kind == "name":
            token = token.lower()
        names.append(token)
        structure.append(_NAME if kind == "name" and token not in keywords else token)
        starts.append(match.start())
    return Tokens(names, structure, starts)


def same_code(names: list[str]) -> list[tuple[int, int]]:
    size, window = SAME_CODE
    return winnow(run_hashes(names, size), window)


def same_structure(structure: list[str]) -> list[tuple[int, int]]:
    size, window = SAME_STRUCTURE
    hashes = run_hashes(structure, size)
    counts: dict[str, int] = {}
    for index, token in enumerate(structure):  # how many different tokens the run has that ends here
        counts[token] = counts.get(token, 0) + 1
        if index >= size:
            old = structure[index - size]
            counts[old] -= 1
            if not counts[old]:
                del counts[old]
        if index >= size - 1 and len(counts) < MIN_DIFFERENT_TOKENS:
            hashes[index - size + 1] = NOT_USED
    return winnow(hashes, window)


def line_of(line_starts: list[int], position: int) -> int:
    return bisect_right(line_starts, position)


def line_starts(text: str) -> list[int]:
    return [0, *(match.end() for match in re.finditer("\n", text))]
