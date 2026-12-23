"""Deterministic evidence selection shared by both providers."""
import re
from collections import Counter
from dataclasses import replace
from math import log
from typing import Callable

from app.ai.input_package import SourceSegment
from app.models import Submission
from app.models.workspace import StudentProfile
from sqlalchemy.orm import object_session


def mask_for(submission: Submission) -> Callable[[str], str]:
    db = object_session(submission)
    replacements = {submission.team.name.casefold(): "[TEAM]"}
    for index, member in enumerate(submission.team.members, 1):
        profile = db.get(StudentProfile, member.user_id) if db else None
        names = [member.user.email, member.user.full_name]
        if profile:
            names.append(profile.roll_number)
            replacements[profile.institution.casefold()] = "[INSTITUTION]"
        for name in names:
            replacements[name.casefold()] = f"[MEMBER_{index}]"
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(replacements, key=len, reverse=True))) +
                         r")(?!\w)", re.I)
    return lambda value: pattern.sub(lambda m: replacements.get(m[0].casefold(), "[PRIVATE]"), value)


def words(text: str) -> Counter[str]:
    return Counter(re.findall(r"\w{3,}", text.casefold()))


def select_chunks(segments: list[SourceSegment], queries: list[str], limit: int) -> tuple[list[SourceSegment], bool]:
    if sum(len(s.text) for s in segments) <= limit:
        return segments, False
    if limit <= 0:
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
    while limit and len(chosen) < len(chunks):
        for ranking in rankings:
            index = next((i for i in ranking if i not in chosen), None)
            if index is None or not limit:
                break
            chunk = chunks[index]
            chosen[index] = replace(chunk, text=chunk.text[:limit])
            limit -= len(chosen[index].text)
    return [chosen[i] for i in sorted(chosen)], True
