"""Deterministic evidence selection shared by both providers."""
import re
from collections import Counter
from dataclasses import replace
from math import log

from app.ai.input_package import SourceSegment


def words(text: str) -> Counter[str]:
    return Counter(re.findall(r"\w{3,}", text.casefold()))


def select_chunks(
    segments: list[SourceSegment], queries: list[str], limit: int, overhead: int = 0
) -> tuple[list[SourceSegment], bool]:
    """The parts that fit best to the queries, in their original order. `overhead`: characters around each part."""
    if sum(len(s.text) + overhead for s in segments) <= limit:
        return segments, False
    if limit <= overhead:
        return [], True
    size = min(1600, max(1, limit // max(1, len(queries))))
    chunks = [replace(s, text=s.text[i:i+size]) for s in segments for i in range(0, len(s.text), size)]
    counts = [words(c.text) for c in chunks]
    frequency = Counter(term for row in counts for term in row)
    average = max(1, sum(row.total() for row in counts) / len(counts))
    norms = [1.2 * (0.25 + 0.75 * row.total() / average) for row in counts]
    rankings = []
    for query in queries or [""]:
        terms = words(query)
        weights = {term: log((len(chunks) + 1) / (frequency[term] + 0.5)) for term in terms}
        scores = [sum(weights[t] * n * 2.2 / (n + norm) for t, n in row.items() if t in terms)
                  for row, norm in zip(counts, norms)]
        rankings.append(iter(sorted(range(len(chunks)), key=scores.__getitem__, reverse=True)))
    chosen = {}
    while limit > overhead and len(chosen) < len(chunks):
        for ranking in rankings:
            index = next((i for i in ranking if i not in chosen), None)
            if index is None or limit <= overhead:
                break
            chunk = chunks[index]
            chosen[index] = replace(chunk, text=chunk.text[:limit - overhead])
            limit -= len(chosen[index].text) + overhead
    return [chosen[i] for i in sorted(chosen)], True
