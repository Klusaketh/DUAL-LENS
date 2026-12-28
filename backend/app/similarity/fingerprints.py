"""Finds equal runs of tokens in two texts. A token is a word of a document or a sign of source code.

Every run of `size` tokens gets a number (a rolling hash, so it is fast). Winnowing keeps the smallest number of every
`window` neighbours. So two texts that share a run of size + window - 1 tokens always share a number, although only a
small part of all numbers is stored. The method: Schleimer, Wilkerson and Aiken, "Winnowing", 2003.
"""

import zlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

PRIME = (1 << 61) - 1
BASE = 1_000_003
NOT_USED = PRIME  # larger than every hash, so winnowing never prefers it
MAX_PLACES = 5  # of one number in the second text


def run_hashes(tokens: Sequence[str], size: int) -> list[int]:
    """One number for every run of `size` tokens. The same tokens always give the same number."""
    codes = [zlib.crc32(token.encode()) + 1 for token in tokens]
    leaving = pow(BASE, size - 1, PRIME)
    value, hashes = 0, []
    for index, code in enumerate(codes):
        if index >= size:
            value = (value - codes[index - size] * leaving) % PRIME
        value = (value * BASE + code) % PRIME
        if index >= size - 1:
            hashes.append(value)
    return hashes


def winnow(hashes: Sequence[int], window: int) -> list[tuple[int, int]]:
    """(position, number) of the chosen numbers, in order."""
    chosen: list[tuple[int, int]] = []
    smallest = -1
    for index, value in enumerate(hashes):
        if smallest <= index - window:  # the old one has left the window
            start = max(0, index - window + 1)
            smallest = min(range(start, index + 1), key=lambda i: (hashes[i], -i))
        elif value <= hashes[smallest]:
            smallest = index
        if index >= min(window, len(hashes)) - 1 and hashes[smallest] != NOT_USED and (not chosen or chosen[-1][0] != smallest):
            chosen.append((smallest, hashes[smallest]))
    return chosen


@dataclass(frozen=True)
class Run:
    first: int  # where the run starts in the first text
    second: int
    length: int


def equal_runs(
    first: Sequence[str], second: Sequence[str], starts: Iterable[tuple[int, int]], places: dict[int, list[int]], size: int
) -> list[Run]:
    """The longest equal runs. `starts`: (position, number) in the first text. `places`: number -> positions in the second."""
    runs: list[Run] = []
    covered = 0  # everything before this position of the first text already belongs to a run
    for position, number in sorted(starts):
        if position + size <= covered:
            continue
        best: Run | None = None
        for other in places.get(number, ()):
            begin, begin_other = position, other
            while begin > covered and begin_other > 0 and first[begin - 1] == second[begin_other - 1]:
                begin, begin_other = begin - 1, begin_other - 1
            end, end_other = position, other
            while end < len(first) and end_other < len(second) and first[end] == second[end_other]:
                end, end_other = end + 1, end_other + 1
            if end - begin >= size and (best is None or end - begin > best.length):
                best = Run(begin, begin_other, end - begin)
        if best:
            runs.append(best)
            covered = best.first + best.length
    return runs


def places_of(numbers: Iterable[tuple[int, int]]) -> dict[int, list[int]]:
    places: dict[int, list[int]] = {}
    for position, number in numbers:
        found = places.setdefault(number, [])
        if len(found) < MAX_PLACES:
            found.append(position)
    return places
