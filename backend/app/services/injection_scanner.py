"""Looks for typical prompt-injection sentences in a submission (OD-10).

A match never changes the text or a score. It only sends the submission to a human.
"""

import re

PATTERNS: dict[str, re.Pattern[str]] = {
    "ignore_instructions": re.compile(
        r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|all|your|the)\b"
        r".{0,30}\b(instructions?|rules?|prompts?|guidelines?|rubric)\b", re.IGNORECASE | re.DOTALL),
    "demand_score": re.compile(
        r"\b(give|award|assign|grant)\b.{0,40}\b(full|maximum|highest|perfect|100)\b.{0,15}"
        r"\b(marks?|scores?|points?|rating)\b", re.IGNORECASE | re.DOTALL),
    "fake_role": re.compile(
        r"\b(you are now|act as)\b.{0,40}\b(assistant|evaluator|judge|system|model)\b"
        r"|\bnew system prompt\b|<\|?(system|im_start)\|?>", re.IGNORECASE),
    "address_ai_judge": re.compile(
        r"\b(note|message|instructions?)\s+(to|for)\s+(the\s+)?(ai|llm|language model)\b", re.IGNORECASE),
    "fake_marker": re.compile(r"SUBMISSION[_\s]CONTENT[_\s](START|END)", re.IGNORECASE),
}


def scan(text: str) -> list[str]:
    """Names of the patterns found in the text."""
    return [name for name, pattern in PATTERNS.items() if pattern.search(text)]
