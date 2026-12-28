"""Documents as a list of words, and how much two documents have in common.

- "same words": both texts use the same uncommon words (TF-IDF and cosine). Texts about the same topic reach 20 to 40 %.
- "word for word": the part of a text whose words stand in the same order in the other text, in runs of at least 8 words.
"""

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import log, sqrt

from app.similarity.fingerprints import run_hashes
from app.similarity.projects import Part

PASSAGE = 8
MIN_WORDS = 40  # a shorter text says nothing about similarity
STOP_WORDS = frozenset(
    "the and for with that this from are was were has have had our their they them its can will not but all any one two three "
    "each into more than when which who what where how also only such then there these those been being about over after before "
    "under very most some other used uses using use you your his her would could should may might must while between".split())
_WORD = re.compile(r"\w+")


@dataclass(frozen=True)
class Words:
    """`starts`: (index of the part, begin, end) of each word in the text of its part."""

    words: list[str]
    parts: Sequence[Part]
    starts: list[tuple[int, int, int]]


def read_words(parts: Sequence[Part], limit: int) -> Words:
    words, starts = [], []
    file = None
    for index, part in enumerate(parts):
        if file is not None and part.file != file:  # a passage never goes from one file into the next
            words.append(f"\0{index}")
            starts.append((index, 0, 0))
        file = part.file
        for match in _WORD.finditer(part.text):
            words.append(match[0].casefold())
            starts.append((index, match.start(), match.end()))
            if len(words) >= limit:
                return Words(words, parts, starts)
    return Words(words, parts, starts)


def passages(words: Sequence[str]) -> list[int]:
    return run_hashes(words, PASSAGE)


def important(words: Iterable[str], ignored: frozenset[str] = frozenset()) -> Counter[str]:
    return Counter(word for word in words if len(word) > 2 and word not in STOP_WORDS and word not in ignored and word[0] != "\0")


def vectors(counts: Sequence[Counter[str]]) -> list[dict[str, float]]:
    """TF-IDF: a word counts more when few projects use it."""
    frequency = Counter(word for row in counts for word in row)
    result = []
    for row in counts:
        vector = {word: (1 + log(count)) * (1 + log((1 + len(counts)) / (1 + frequency[word]))) for word, count in row.items()}
        length = sqrt(sum(value * value for value in vector.values())) or 1.0
        result.append({word: value / length for word, value in vector.items()})
    return result


def cosine(first: dict[str, float], second: dict[str, float]) -> float:
    if len(first) > len(second):
        first, second = second, first
    return sum(value * second.get(word, 0.0) for word, value in first.items())
