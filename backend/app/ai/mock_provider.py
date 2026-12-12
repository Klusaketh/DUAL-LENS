"""Scripted answers for AI_MODE=mock: no keys, no network, no cost.

Only the network call is replaced. A scripted answer is plain JSON text, exactly like a
real one, and goes through the same retries, validation and verification.

A script belongs to a project title. Projects without a script get a default answer with
scores calculated from the title, so the same project always gets the same scores.
"""

import asyncio
import hashlib
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.ai.base import ProviderCallError, ProviderReply
from app.ai.input_package import CriterionSpec, EvaluationInputPackage, SourceSegment
from app.ai.mock_scripts import DEMO_SCRIPTS, MockScript
from app.models.enums import AIProvider

MIN_EXCERPT, MAX_EXCERPT = 20, 300


# project title -> one script per provider
_scripts: dict[str, dict[AIProvider, MockScript]] = dict(DEMO_SCRIPTS)


def register_scripts(
    project_title: str, script_a: MockScript, script_b: MockScript, script_c: MockScript | None = None
) -> None:
    """Used by the automated tests."""
    scripts = {AIProvider.OPENAI: script_a, AIProvider.ANTHROPIC: script_b}
    if script_c is not None:
        scripts[AIProvider.ADVISORY] = script_c
    _scripts[project_title] = scripts


async def mock_reply(
    provider: AIProvider, package: EvaluationInputPackage, attempt: int, delay_seconds: float
) -> ProviderReply:
    await asyncio.sleep(delay_seconds)
    script = _scripts.get(package.project_title, {}).get(provider, MockScript())
    if script.failure == "timeout":
        raise ProviderCallError("PROVIDER_TIMEOUT", "Simulated timeout (mock mode).", retryable=True)
    if script.failure == "rate_limit_once" and attempt == 0:
        raise ProviderCallError("PROVIDER_RATE_LIMIT", "Simulated rate limit (mock mode).", retryable=True)

    if script.failure == "not_json":
        output_text = "I think this project deserves 90 points."
    else:
        output_text = json.dumps(_build_output(provider, package, script), ensure_ascii=False)
    raw_response = {"mock": True, "provider_slot": provider.value, "output_text": output_text}
    return ProviderReply(output_text=output_text, raw_response=raw_response)


def _build_output(provider: AIProvider, package: EvaluationInputPackage, script: MockScript) -> dict[str, Any]:
    criteria = []
    for position, criterion in enumerate(package.criteria):
        score = Decimal(script.scores.get(criterion.criterion_key) or _default_score(provider, package, position))
        evidence = _quote(criterion, package.segments, position)
        criteria.append({
            "criterion_id": criterion.criterion_key,
            "score": float(score),  # models write plain JSON numbers
            "maximum_score": float(criterion.max_score),
            "evidence": [evidence] if evidence else [],
            "feedback": f"[Mock output] Scripted score of {score} out of {criterion.max_score:f} "
                        f"for {criterion.name}. No AI model read this submission.",
        })

    if script.failure == "missing_criterion":
        criteria.pop()
    if script.failure == "fake_evidence" and criteria[0]["evidence"]:
        criteria[0]["evidence"][0]["excerpt"] = (
            "Independent laboratory tests with 12,000 users confirmed a 99.7 percent success rate."
        )
    return {
        "rubric_version": package.rubric_version,
        "criteria": criteria,
        "total_score": sum(item["score"] for item in criteria),
        "strengths": ["[Mock output] The document states the problem and the solution clearly."],
        "weaknesses": ["[Mock output] Test results are described only briefly."],
        "recommendations": ["[Mock output] Add measured results and a short user study."],
        "limitations": ["[Mock output] Scripted answer for the demo, not a real AI evaluation."],
    }


def _default_score(provider: AIProvider, package: EvaluationInputPackage, position: int) -> Decimal:
    """Between 70% and 90% of the maximum. B gives half a mark more on the first two criteria."""
    maximum = package.criteria[position].max_score
    digest = hashlib.sha256(f"{package.project_title}|{position}".encode()).digest()
    share = Decimal(70 + digest[0] % 21) / 100
    score = (maximum * share * 2).quantize(Decimal(1), rounding=ROUND_HALF_UP) / 2
    if provider == AIProvider.ANTHROPIC and position < 2:
        score += Decimal("0.5")
    return min(score, maximum)


def _quote(
    criterion: CriterionSpec, segments: tuple[SourceSegment, ...], position: int
) -> dict[str, Any] | None:
    """Copy a real sentence, if possible from a segment that mentions the criterion."""
    candidates = [(segment, text) for segment in segments for text in _sentences(segment.text)]
    if not candidates:
        return None
    name = criterion.name.casefold()
    related = [item for item in candidates if name in item[0].text.casefold()]
    segment, text = (related or candidates)[0 if related else position % len(candidates)]
    return {"source_file": segment.file_name, "location": segment.number, "excerpt": text}


def _sentences(text: str) -> list[str]:
    one_line = text.replace("\n", " ")  # PDF text has a line break at the end of every printed line
    parts = (part.strip() for part in re.split(r"(?<=[.!?])\s+", one_line))
    return [part[:MAX_EXCERPT].strip() for part in parts if len(part) >= MIN_EXCERPT]
