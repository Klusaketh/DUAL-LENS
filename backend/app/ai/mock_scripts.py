"""Scripted results for the six demo submissions (AI_MODE=mock only)."""

from dataclasses import dataclass, field

from app.models.enums import AIProvider

CRITERIA = (
    "innovation", "technical_implementation", "problem_relevance", "usability", "presentation", "impact",
)


@dataclass(frozen=True)
class MockScript:
    """What one mocked evaluator should do for one project."""

    scores: dict[str, str] = field(default_factory=dict)  # criterion_key -> score
    failure: str | None = None  # timeout, rate_limit_once, missing_criterion, fake_evidence, not_json


def scores(*values: str) -> dict[str, str]:
    return dict(zip(CRITERIA, values, strict=True))


def pair(
    script_a: MockScript, script_b: MockScript, script_c: MockScript | None = None
) -> dict[AIProvider, MockScript]:
    scripts = {AIProvider.OPENAI: script_a, AIProvider.ANTHROPIC: script_b}
    if script_c is not None:  # Evaluator C answers only after a submission went to a human
        scripts[AIProvider.ADVISORY] = script_c
    return scripts


DEMO_SCRIPTS: dict[str, dict[AIProvider, MockScript]] = {
    # A = 82, B = 85, difference 3: finalized automatically with 83.5
    "Smart Campus Energy Monitor": pair(
        MockScript(scores("16.5", "20", "17", "12.5", "8", "8")),
        MockScript(scores("17", "21", "17.5", "13", "8", "8.5")),
    ),
    # A = 80, B = 85, difference exactly 5 (allowed): finalized automatically with 82.5
    "Rural Telehealth Connect": pair(
        MockScript(scores("16", "20", "16", "12", "8", "8")),
        MockScript(scores("17", "21.5", "17", "13", "8", "8.5")),
    ),
    # A = 78, B = 85, difference 7: manual review (technical implementation is flagged).
    # Advisory C = 81.5: a third opinion for the judge, it changes nothing.
    "Crop Disease Scanner": pair(
        MockScript(scores("16", "15", "18", "13", "8", "8")),
        MockScript(scores("17", "22.5", "17.5", "12", "8", "8")),
        MockScript(scores("16.5", "19", "17.5", "12.5", "8", "8")),
    ),
    # A = 90, B = 90, difference 0: finalized automatically with 90
    "Accessible Exam Reader": pair(
        MockScript(scores("18", "23", "18", "13.5", "9", "8.5")),
        MockScript(scores("18.5", "22", "18.5", "13.5", "8.5", "9")),
    ),
    # A = 84, B never answers (three timeouts): manual review
    "Flood Alert Mesh Network": pair(
        MockScript(scores("17", "21", "17", "12.5", "8", "8.5")),
        MockScript(failure="timeout"),
    ),
    # A quotes a sentence that is not in the documents, B = 79: manual review
    "Campus Lost and Found AI": pair(
        MockScript(scores("16", "20.5", "16.5", "12", "8", "8"), failure="fake_evidence"),
        MockScript(scores("15", "20", "16.5", "12", "7.5", "8")),
    ),
}
