"""Blind evaluation (OD-30): known names are replaced before any text goes to an AI model.

Only names we know can be replaced: team members' full names and name parts, their e-mail
addresses and the user part of those addresses (often a roll number), the team name and the
institution names the organizer listed for the hackathon. Other names written in the
documents stay. The evidence check runs against the redacted text, so quotes still match.
"""

import re
from dataclasses import dataclass

from app.models import Submission

MIN_NAME_PART = 4  # shorter parts ("Raj", "Li", initials) would hit too many normal words
MIN_ID_LENGTH = 6  # e-mail user parts with digits, such as "2300031522"


@dataclass(frozen=True)
class Redactor:
    """Ordered (pattern, placeholder) pairs. Longer terms come first."""

    rules: tuple[tuple[re.Pattern[str], str], ...]

    def apply(self, text: str) -> str:
        for pattern, placeholder in self.rules:
            text = pattern.sub(placeholder, text)
        return text


def _pattern(term: str, ignore_case: bool) -> re.Pattern[str]:
    # \b does not work next to "@" or ".", so look at the neighbouring characters instead.
    # Any whitespace between words, because PDF text breaks lines in the middle of names.
    words = r"\s+".join(re.escape(word) for word in term.split())
    return re.compile(rf"(?<![\w@.]){words}(?![\w@])", re.IGNORECASE if ignore_case else 0)


def build_terms(
    team_name: str, members: list[tuple[str, str]], institutions: list[str]
) -> list[tuple[str, str, bool]]:
    """(term, placeholder, ignore case) for one team. members: (full name, e-mail).

    Single name parts must match exactly as written in the profile ("Kiran", not "kiran"),
    because a part such as "Grace" or "Student" is often also a normal word.
    """
    terms: list[tuple[str, str, bool]] = []
    for number, (full_name, email) in enumerate(members, start=1):
        tag = f"MEMBER_{number}"
        terms.append((email, f"[{tag}_EMAIL]", True))
        user_part = email.split("@", 1)[0]
        if len(user_part) >= MIN_ID_LENGTH and any(character.isdigit() for character in user_part):
            terms.append((user_part, f"[{tag}_ID]", True))
        terms.append((full_name, f"[{tag}]", True))
        terms += [(part, f"[{tag}]", False) for part in full_name.split() if len(part) >= MIN_NAME_PART]
    terms.append((team_name, "[TEAM]", True))
    terms += [(name, "[INSTITUTION]", True) for name in institutions]
    unique: dict[str, tuple[str, str, bool]] = {}
    for term, placeholder, ignore_case in terms:
        term = term.strip()
        if term and term.casefold() not in unique:  # the first owner of a term keeps it
            unique[term.casefold()] = (term, placeholder, ignore_case)
    return sorted(unique.values(), key=lambda item: len(item[0]), reverse=True)


def redactor_for(submission: Submission) -> Redactor:
    members = [(member.user.full_name, member.user.email) for member in submission.team.members]
    terms = build_terms(submission.team.name, members, list(submission.hackathon.blind_terms or []))
    return Redactor(tuple((_pattern(term, ignore_case), placeholder) for term, placeholder, ignore_case in terms))
