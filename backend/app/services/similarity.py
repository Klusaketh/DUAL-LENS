"""Bounded, advisory comparison within one event. Never used by scoring."""
import hashlib
import re
from collections import Counter
from itertools import combinations
from math import log, sqrt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Hackathon, Submission
from app.models.enums import SubmissionStatus
from app.models.submission import RepositorySnapshot
from app.utils.errors import InvalidStateError


def fingerprints(files: dict[str, str]) -> set[bytes]:
    found = set()
    for path, text in files.items():
        if path.endswith(("package-lock.json", ".min.js", "vite.config.ts", "next.config.ts")):
            continue
        tokens = re.findall(r"\w+|[^\s\w]", text[:16000])
        for i in range(0, len(tokens)-15, 4):
            window = " ".join(tokens[i:i+16]).encode()
            found.add(hashlib.sha256(window).digest()[:16])
    return found


def compare_event(db: Session, event: Hackathon) -> list[dict]:
    subs = list(db.scalars(select(Submission).where(
        Submission.hackathon_id == event.id, Submission.status != SubmissionStatus.DRAFT
    ).order_by(Submission.id).limit(201)))
    if len(subs) > 200:
        raise InvalidStateError("Comparison is limited to events with up to 200 submitted projects.")
    counts, signatures = [], []
    for sub in subs:
        text = " ".join([sub.project_description, sub.proposed_solution or ""] +
                        [s.content for f in sub.active_files for s in f.segments])[:50000]
        counts.append(Counter(re.findall(r"\w{3,}", text.casefold())))
        snapshot = db.get(RepositorySnapshot, sub.id)
        signatures.append(fingerprints(snapshot.sources) if snapshot else set())
    frequency = Counter(term for row in counts for term in row)
    vectors = []
    for row in counts:
        vector = {t: n*(1+log((1+len(subs))/(1+frequency[t]))) for t,n in row.items()}
        length = sqrt(sum(n*n for n in vector.values())) or 1
        vectors.append({t: n/length for t,n in vector.items()})
    results = []
    for i,j in combinations(range(len(subs)), 2):
        similarity = sum(n*vectors[j].get(t,0) for t,n in vectors[i].items())
        a,b = signatures[i], signatures[j]
        code = len(a & b)/len(a | b) if a and b else None
        results.append({"left": subs[i].project_title, "right": subs[j].project_title,
                        "text": round(100*similarity,1), "code": round(100*code,1) if code is not None else None})
    return sorted(results, key=lambda r: max(r["text"], r["code"] or 0), reverse=True)[:10]
