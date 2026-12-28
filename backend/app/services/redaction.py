"""Removes secrets and identities from what a team wrote.

Every reader outside the team gets text only through this file: both evaluators, the judges,
the audit log, the server log and error messages. The original upload is never changed.

Two groups of rules:
- Secrets: private keys, API keys, passwords and login tokens. They are never needed to judge a project.
- Identities (blind evaluation, OD-30): names, e-mail addresses, phone numbers, IDs, team and institution.

No rule set finds everything. docs/SECURITY_SUMMARY.md lists what is not covered.
"""

import logging
import re
from collections import Counter
from collections.abc import Callable, Iterable
from math import log2
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.orm import object_session

from app.models import Submission
from app.models.workspace import StudentProfile

logger = logging.getLogger(__name__)

# It is part of the frozen package, so a change of the rules gives another package hash.
REDACTION_VERSION = "r1"
PRIVATE_KEY, API_KEY, PASSWORD, TOKEN = "private_key", "api_key", "password", "login_token"
SECRET_KINDS = (PRIVATE_KEY, API_KEY, PASSWORD, TOKEN)
# Stands between two parts of one file. A secret can start on one page and end on the next.
# Python counts this character as white space, so the rules can look across it.
PART_BREAK = "\x1e"
NOT_SHOWN = "[TEXT_NOT_SHOWN]"  # for judges, when a text cannot be cleaned
MIN_NAME_PART = 4  # shorter name parts ("Sai", "Raj") would hit too many normal words
MIN_ID_LENGTH = 6  # the user part of an e-mail address, often a roll number


class RedactionError(Exception):
    """The text could not be cleaned. Nothing may be sent, and a judge takes over."""


def placeholder(kind: str) -> str:
    return f"[{kind.upper()}_REMOVED]"


_REMOVED = re.compile(r"\[[A-Z_]+_REMOVED\]")

# --- Secrets with a known format -----------------------------------------------------------
# Every repetition has a limit or cannot step back, so no text can make a rule slow.

_KEY_NAME = r"(?:[A-Z0-9]{1,12} ){0,3}PRIVATE KEY(?: BLOCK)?"
_FORMATS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # With its end line, or cut off: then the lines that look like key text.
    (PRIVATE_KEY, re.compile(
        rf"[-\u2013\u2014]{{0,5}}BEGIN {_KEY_NAME}[-\u2013\u2014]{{0,5}}"
        rf"(?:(?:(?!BEGIN {_KEY_NAME})[\s\S]){{0,20000}}?END {_KEY_NAME}[-\u2013\u2014]{{0,5}}"
        r"|(?:(?:\s|\\n)*+[A-Za-z0-9+/=]{16,}+)*+)")),
    (API_KEY, re.compile(
        r"(?<![A-Za-z0-9])(?:"
        r"sk-[A-Za-z0-9_-]{16,}+(?:\n(?=[A-Za-z0-9_-]{0,200}\d)[A-Za-z0-9_-]{16,}+)*+"  # wrapped by a PDF line
        r"|gh[pousr]_[A-Za-z0-9]{20,}+|github_pat_[A-Za-z0-9_]{20,}+|glpat-[A-Za-z0-9_-]{16,}+"
        r"|A(?:KIA|SIA|GPA|IDA|ROA|NPA)[A-Z0-9]{16}(?![A-Za-z0-9])"
        r"|AIza[A-Za-z0-9_-]{30,}+|GOCSPX-[A-Za-z0-9_-]{16,}+|ya29\.[A-Za-z0-9_-]{20,}+"
        r"|xox[abeoprs]-[A-Za-z0-9-]{10,}+|xapp-[A-Za-z0-9-]{10,}+"
        r"|[rsp]k_(?:live|test)_[A-Za-z0-9]{10,}+|whsec_[A-Za-z0-9]{16,}+|rzp_(?:live|test)_[A-Za-z0-9]{10,}+"
        r"|SG\.[A-Za-z0-9_-]{16,}+\.[A-Za-z0-9_-]{16,}+|SK[0-9a-f]{32}|key-[0-9a-f]{32}"
        r"|sb_(?:secret|publishable)_[A-Za-z0-9_-]{10,}+|sbp_[0-9a-f]{40}"
        r"|hf_[A-Za-z0-9]{20,}+|gsk_[A-Za-z0-9]{20,}+|npm_[A-Za-z0-9]{30,}+|pypi-[A-Za-z0-9_-]{30,}+"
        r"|do[oprt]_v1_[0-9a-f]{40,}+|\d{8,10}:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])"
        r")")),
    (API_KEY, re.compile(
        r"https://(?:hooks\.slack\.com/services|(?:www\.)?discord(?:app)?\.com/api/webhooks)/[A-Za-z0-9/_-]{10,300}")),
    (API_KEY, re.compile(r"(?<=AccountKey=)[A-Za-z0-9+/=]{30,}+")),
    (TOKEN, re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}+\.[A-Za-z0-9_-]{8,}+(?:\.[A-Za-z0-9_-]{8,}+)?")),
    (TOKEN, re.compile(r"(?i)(?<=\bbearer )(?!\[)(?=[A-Za-z0-9._~+/=-]{0,300}\d)[A-Za-z0-9._~+/=-]{16,}+")),
    (PASSWORD, re.compile(r"(?i)(?<=\bbasic )(?=[A-Za-z0-9+/]{0,300}[A-Z0-9])[A-Za-z0-9+/]{12,}+={0,2}(?![A-Za-z0-9])")),
    # The password inside an address such as postgresql://user:password@host
    (PASSWORD, re.compile(
        r"(?<=://)(?P<user>[^\s:/@\"'<>]{0,200}):(?!\[[A-Z_]{1,40}_REMOVED\]@)(?P<value>[^\s\"'<>]{1,300})@")),
)

# --- Secrets with a name: PASSWORD=..., "apiKey": "...", the password is ... ------------------

_ENV_LINE = re.compile(r"(?m)^(?P<head>[ \t]{0,40}(?:export |set |ENV )?(?P<name>[A-Z][A-Z0-9_]{2,60})=)(?P<value>[^\n\x1e]{1,1000})")
_NAMED = re.compile(
    r"(?<![A-Za-z0-9_.])(?P<head>(?P<name>[A-Za-z][A-Za-z0-9_.-]{1,60})(?:[\"'`]?\]?)"
    r"(?P<sep>\s{0,5}(?:=>|:=|==?|:)\s{0,5}| (?:is|was) ))"
    r"(?P<value>\"[^\"\n]{1,500}\"|'[^'\n]{1,500}'|`[^`\n]{1,500}`|[^\s\"'`]{1,500})")
_TAGGED = re.compile(r"(?P<head><(?P<name>[A-Za-z][A-Za-z0-9_.-]{1,60})>\s{0,5})(?P<value>[^<\s]{1,500})(?=\s{0,5}</)")

# "Login / Password: admin / admin123"
_PAIR = re.compile(
    r"(?i)(?P<head>\b(?:user(?:name)?|login|e-?mail|id)\s{0,3}/\s{0,3}(?:password|pass|pwd)\s{0,3}[:=]\s{0,3}[^\s/]{1,100}\s{0,3}/\s{0,3})"
    r"(?P<value>[^\s/]{3,100})")

_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
_SECRET_WORDS = {"password", "passwd", "passcode", "passphrase", "pwd", "pass", "secret", "token", "apikey",
                 "credential", "credentials", "pin", "otp"}
_KEY_BEFORE = {"api", "secret", "access", "private", "service", "master", "encryption", "signing", "auth", "role",
               "admin", "license", "account", "storage", "subscription", "webhook", "client", "server", "app"}
_HARMLESS_KEY = {"primary", "foreign", "public", "publishable", "sort", "partition", "cache", "dict", "group"}
# What may follow the secret word and still be the secret itself: DB_PASSWORD_PROD, password_hash, token2
_SUFFIXES = {"hash", "hashed", "prod", "production", "dev", "development", "test", "staging", "live", "local",
             "value", "string", "text", "plain", "raw", "base"}
_NOT_A_SECRET = re.compile(
    r"(?i)(?:\W*|(?:your|my|the|some|enter|new|old|user|strong|current|confirm|invalid|wrong|hashed|encrypted)?[-_ ]?"
    r"(?:api|secret|access|private|client|db|database|auth|bearer|jwt)?[-_ ]?(?:password|passwd|pwd|secret|token|keys?|apikey|pin|otp)"
    r"(?:[-_ ]?(?:here|goes here|value|string|hash|field|input))?"
    r"|x{3,}|\.{2,}|<[^>]*>?|\$.*|\{.*|%.*|\[.*|change[-_ ]?(?:me|this|it).*|replace[-_ ]?(?:me|this|with).*|insert[-_ ].*"
    r"|example.*|sample.*|dummy.*|placeholder.*|redacted.*|removed.*|hidden|masked|empty|todo|tbd|n/?a"
    r"|none|null|nil|undefined|true|false|yes|no|not|on|off|required|optional|missing|incorrect|valid|unique|self|this"
    r"|str(?:ing)?|text|varchar.*|char.*|bytes|int(?:eger)?|number|bool(?:ean)?|any|object|uuid|date|email|username"
    r"|secretstr|optional\[.*|function|const|let|var|return|await|async|new|import|from|class|def"
    r"|sha-?\d+\w*|md5\w*|argon2?\w*|bcrypt\w*|scrypt\w*|pbkdf2\w*|hmac\w*|aes-?\d*\w*|rsa-?\d*\w*|base64\w*|utf-?8|oauth2?\w*|jwt\w*|bearer|basic)"
    r"[.,;:)!?]*")


def _names_a_secret(name: str) -> bool | None:
    """True: the name says that the value is secret. None: only when the value looks random. False: harmless."""
    words = [word.lower() for word in _WORD.findall(name)]
    while len(words) > 1 and (words[-1] in _SUFFIXES or words[-1].isdigit()):
        words.pop()
    if not words:
        return False
    last, before = words[-1], words[-2] if len(words) > 1 else ""
    if last in _SECRET_WORDS or (last == "key" and before in _KEY_BEFORE):
        return True
    if last in ("key", "auth", "dsn", "sid") and before not in _HARMLESS_KEY:
        return None
    return False


def _looks_random(value: str) -> bool:
    if len(value) < 16 or not re.fullmatch(r"[A-Za-z0-9+/_=.~-]+", value):
        return False
    if not (re.search(r"\d", value) and re.search(r"[A-Za-z]", value)):
        return False
    counts = Counter(value)
    return -sum(n / len(value) * log2(n / len(value)) for n in counts.values()) >= 3.2


def _is_secret_value(name: str, value: str, quoted: bool, separator: str, ends_line: bool) -> bool:
    if _REMOVED.search(value) or _NOT_A_SECRET.fullmatch(value) or len(value) < 3:
        return False
    meaning = _names_a_secret(name)
    if meaning is None:
        return _looks_random(value)
    if not meaning:
        return False
    if name.lower() == "pass" and not re.search(r"[A-Za-z]", value):
        return False  # a result: "pass: 95%"
    if quoted:
        return not re.search(r"\s", value)  # with spaces it is a sentence for the user, such as "Enter your password"
    if re.search(r"[(){}\[\]<>|]", value) or re.fullmatch(r"[A-Za-z_]\w*(?:\??\.[A-Za-z_]\w*)+[;,]?", value):
        return False  # program code: a call, an index, user.password
    has_mark = bool(re.search(r"[\d!@#$%^&*+=?~]", value))
    if not has_mark and re.fullmatch(r"[A-Za-z_]+", value) and _names_a_secret(value):
        return False  # a variable such as session_token
    if separator.strip() in ("is", "was"):
        return len(value) >= 6 and has_mark and bool(re.search(r"[A-Za-z]", value))
    if name.isupper() or separator == "=":
        return has_mark or name.isupper() or len(value) >= 8
    if separator.strip() == ":" and not has_mark:
        return ends_line  # "Password: admin", but not "Password: must have 8 characters"
    return has_mark


def _line_breaks(removed: str) -> str:
    """Keeps the number of lines and parts, so that line numbers in evidence stay correct."""
    return "".join(character for character in removed if character in ("\n", PART_BREAK))


class _Counting:
    """Runs the secret rules and counts what they remove."""

    def __init__(self, counts: Counter[str]):
        self.counts = counts

    def _format(self, kind: str) -> Callable[[re.Match[str]], str]:
        def replace(match: re.Match[str]) -> str:
            self.counts[kind] += 1
            if "user" in match.re.groupindex:
                return f"{match['user']}:{placeholder(kind)}@"
            return placeholder(kind) + _line_breaks(match[0])
        return replace

    def _named(self, match: re.Match[str]) -> str | None:
        """The text without the secret, or None when the value is harmless."""
        value = match["value"]
        quoted = value[0] in "\"'`" and value[-1] == value[0] and len(value) > 1
        tail = "" if quoted else value[len(value.rstrip(",;)}]")):]
        inner = value[1:-1] if quoted else value[: len(value) - len(tail)]
        separator = match["sep"] if "sep" in match.re.groupindex else "="
        rest = match.string[match.end():match.end() + 1]
        if not inner or not _is_secret_value(match["name"], inner, quoted, separator, rest in ("", "\n", "\r", PART_BREAK) or bool(tail)):
            return None
        kind = PASSWORD if re.search(r"(?i)pass|pwd|pin|otp|cred", match["name"]) else API_KEY
        self.counts[kind] += 1
        mark = value[0] if quoted else ""
        return f"{match['head']}{mark}{placeholder(kind)}{mark}{tail}"

    def _env(self, match: re.Match[str]) -> str:
        """The whole rest of the line, because such a value can contain spaces."""
        value = match["value"].strip()
        inner = value[1:-1] if len(value) > 1 and value[0] in "\"'" and value[-1] == value[0] else value
        meaning = _names_a_secret(match["name"])
        if _REMOVED.search(inner) or _NOT_A_SECRET.fullmatch(inner) or len(inner) < 3:
            return match[0]
        if meaning is False or (meaning is None and not _looks_random(inner)) or re.search(r"\w\(", inner):
            return match[0]
        kind = PASSWORD if re.search(r"PASS|PWD|PIN|OTP|CRED", match["name"]) else API_KEY
        self.counts[kind] += 1
        return match["head"] + placeholder(kind)

    def _pair(self, match: re.Match[str]) -> str:
        if _REMOVED.search(match["value"]):
            return match[0]
        self.counts[PASSWORD] += 1
        return match["head"] + placeholder(PASSWORD)

    def _all_named(self, pattern: re.Pattern[str], text: str) -> str:
        """After a harmless name the search goes on inside its value: url = "...?password=..."."""
        parts, position = [], 0
        while match := pattern.search(text, position):
            replaced = self._named(match)
            end = match.end("head") if replaced is None else match.end()
            parts.append(text[position:match.start()] + (text[match.start():end] if replaced is None else replaced))
            position = end
        return "".join(parts) + text[position:]

    def clean(self, text: str) -> str:
        for kind, pattern in _FORMATS:
            text = pattern.sub(self._format(kind), text)
        text = _ENV_LINE.sub(self._env, text)
        text = _PAIR.sub(self._pair, text)
        text = self._all_named(_TAGGED, text)
        return self._all_named(_NAMED, text)


def remove_secrets(text: str, counts: Counter[str] | None = None) -> str:
    return _Counting(Counter() if counts is None else counts).clean(text)


def clean_together(parts: Iterable[str], clean: Callable[[str], str] = remove_secrets) -> list[str]:
    """Clean the pages or paragraphs of one file together, so that a secret across two of them is found."""
    parts = [part.replace(PART_BREAK, " ") for part in parts]
    if not parts:
        return []
    cleaned = clean(PART_BREAK.join(parts)).split(PART_BREAK)
    if len(cleaned) != len(parts):
        raise RedactionError("The parts of the file no longer fit together.")
    return cleaned


def clean_json(value: Any, name: str = "") -> Any:
    """Clean every text inside a JSON value. A text under a name such as "password" is removed completely."""
    if isinstance(value, str):
        return placeholder(PASSWORD) if value and _names_a_secret(name) else remove_secrets(value)
    if isinstance(value, dict):
        return {key: clean_json(item, str(key)) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [clean_json(item, name) for item in value]
    return value


def has_known_secret(text: str) -> bool:
    """The last check before a package is frozen. It uses only the exact formats, so it gives no false alarm."""
    return any(pattern.search(text) for _, pattern in _FORMATS)


# --- Identities ----------------------------------------------------------------------------

_EMAIL = re.compile(
    r"(?<![\w.+-])(?!git@)[A-Za-z0-9][\w.+-]{0,63}@(?:[A-Za-z0-9-]{1,63}\.){1,4}"
    r"(?:com|org|net|edu|gov|info|in|io|ai|co|ac|app|dev|me|uk|us|eu|de|fr|tech|online|site|xyz|example|test|invalid)(?![\w-])", re.I)
_PHONE = re.compile(
    r"(?<![\w.+/-])(?:(?:\+91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}|\+\d{1,3}[ -]?(?:\(\d{1,4}\)[ -]?)?\d{2,5}(?:[ -]?\d{2,5}){1,3})(?![\w/-]|\.\d)")
# These words are also names of test accounts, and normal words in every project.
_COMMON_WORDS = {"test", "student", "team", "user", "admin", "demo", "member", "leader", "project", "judge"}


def _words_pattern(term: str) -> str:
    # Any white space between the words: a PDF can break a name at the end of a line.
    return r"\s+".join(re.escape(word) for word in term.split())


def _identity_terms(submission: Submission) -> tuple[dict[str, str], dict[str, str]]:
    """(terms in any case, name parts exactly as written) with their replacement."""
    db = object_session(submission)
    any_case, exact = {submission.team.name: "[TEAM]"}, {}
    for index, member in enumerate(submission.team.members, 1):
        tag = f"[MEMBER_{index}]"
        profile = db.get(StudentProfile, member.user_id) if db else None
        if profile:
            any_case.setdefault(profile.roll_number, tag)
            any_case.setdefault(profile.institution, "[INSTITUTION]")
        user_part = member.user.email.split("@", 1)[0]
        any_case.setdefault(member.user.email, tag)
        any_case.setdefault(member.user.full_name, tag)
        if len(user_part) >= MIN_ID_LENGTH and any(character.isdigit() for character in user_part):
            any_case.setdefault(user_part, tag)
        for part in member.user.full_name.split():
            if len(part) >= MIN_NAME_PART and part.lower() not in _COMMON_WORDS:
                for form in (part.capitalize(), part.upper()):
                    exact.setdefault(form, tag)
    account = urlsplit(submission.github_url or "").path.strip("/").split("/")[0]
    if len(account) >= MIN_NAME_PART:
        any_case.setdefault(account, "[TEAM_ACCOUNT]")
    return any_case, exact


def _rule(terms: dict[str, str], flags: int) -> tuple[re.Pattern[str], dict[str, str]] | None:
    known = {" ".join(term.split()): tag for term, tag in terms.items() if term.strip()}
    if not known:
        return None
    longest_first = sorted(known, key=len, reverse=True)
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(map(_words_pattern, longest_first)) + r")(?!\w)", flags)
    return pattern, {term.casefold(): tag for term, tag in known.items()}


_KIND_OF_TAG = {"[TEAM]": "team", "[INSTITUTION]": "institution", "[TEAM_ACCOUNT]": "account"}


class Redactor:
    """The rules for one submission. `counts` grows with every text."""

    def __init__(self, submission: Submission | None = None):
        self.counts: Counter[str] = Counter()
        any_case, exact = _identity_terms(submission) if submission is not None else ({}, {})
        self._rules = [rule for rule in (_rule(any_case, re.I), _rule(exact, 0)) if rule]

    def _identities(self, text: str) -> str:
        for pattern, tags in self._rules:
            def replace(match: re.Match[str], tags: dict[str, str] = tags) -> str:
                tag = tags.get(" ".join(match[0].split()).casefold(), "[PRIVATE]")
                self.counts[_KIND_OF_TAG.get(tag, "name")] += 1
                return tag + _line_breaks(match[0])
            text = pattern.sub(replace, text)
        for kind, pattern in (("email", _EMAIL), ("phone", _PHONE)):
            text, count = pattern.subn(f"[{kind.upper()}]", text)
            self.counts[kind] += count
        return text

    def apply(self, text: str) -> str:
        """Clean one text. Any error means: do not use the text at all."""
        try:
            return self._identities(remove_secrets(text, self.counts))
        except Exception as error:
            # The cause can contain the text, so it is neither chained nor logged.
            logger.error("Redaction failed: %s", type(error).__name__)
            raise RedactionError("The text could not be cleaned.") from None

    def apply_parts(self, parts: Iterable[str]) -> list[str]:
        return clean_together(parts, self.apply)

    def for_judges(self, parts: Iterable[str]) -> list[str]:
        """The same rules for a page that a judge reads. A text that cannot be cleaned is replaced as a
        whole: the judge must be able to open the project exactly when no evaluator could."""
        parts = list(parts)
        try:
            cleaned = self.apply_parts(parts)
        except RedactionError:
            return [NOT_SHOWN] * len(parts)
        return [NOT_SHOWN if has_known_secret(text) else text for text in cleaned]

    def for_judge(self, text: str) -> str:
        return self.for_judges([text])[0]

    def summary(self) -> dict[str, Any]:
        """Only numbers: never a removed value."""
        return {
            "version": REDACTION_VERSION,
            "secrets": {kind: self.counts[kind] for kind in SECRET_KINDS if self.counts[kind]},
            "identities": {kind: count for kind, count in sorted(self.counts.items()) if kind not in SECRET_KINDS and count},
        }


def redactor_for(submission: Submission) -> Redactor:
    return Redactor(submission)
