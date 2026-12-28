"""Small in-memory rate limiter (one backend process only)."""

import threading
import time
from collections import deque

from app.utils.errors import RateLimitedError

MAX_KEYS = 10_000  # so that many different addresses cannot fill the memory


class RateLimiter:
    def __init__(self, max_calls: int, per_seconds: float):
        self.max_calls = max_calls
        self.per_seconds = per_seconds
        self._calls: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Refuses the call when the limit is reached. Only the first refusal of a series carries a
        reason, so the audit log gets one entry for it and not thousands."""
        now = time.monotonic()
        with self._lock:
            if len(self._calls) >= MAX_KEYS:
                self._forget_old(now)
            calls = self._calls.setdefault(key, deque())
            while calls and now - calls[0] > self.per_seconds:
                calls.popleft()
            if len(calls) < self.max_calls:
                calls.append(now)
                return
            first = len(calls) == self.max_calls
            if first:
                calls.append(now)
        raise RateLimitedError(
            "Too many requests. Please wait a minute and try again.", reason="limit" if first else None
        )

    def _forget_old(self, now: float) -> None:
        for key in [key for key, calls in self._calls.items() if not calls or now - calls[-1] > self.per_seconds]:
            del self._calls[key]

    def reset(self) -> None:
        with self._lock:
            self._calls.clear()


# Everybody on a campus can share one address, so only requests without a login are limited by address.
login_limiter = RateLimiter(max_calls=10, per_seconds=60)  # for each account
address_limiter = RateLimiter(max_calls=30, per_seconds=60)  # logins from one computer, whatever the account
token_limiter = RateLimiter(max_calls=300, per_seconds=60)  # questions to the hosted login service from one address
public_limiter = RateLimiter(max_calls=120, per_seconds=60)  # certificate checks from one address
request_limiter = RateLimiter(max_calls=300, per_seconds=60)  # everything one person does
evaluation_limiter = RateLimiter(max_calls=60, per_seconds=60)
export_limiter = RateLimiter(max_calls=60, per_seconds=60)  # downloads and exports of one person
upload_limiter = RateLimiter(max_calls=40, per_seconds=3600)  # a project has at most 5 documents
capture_limiter = RateLimiter(max_calls=120, per_seconds=3600)  # reading linked repositories
comparison_limiter = RateLimiter(max_calls=30, per_seconds=60)  # similarity checks, they need the processor
member_limiter = RateLimiter(max_calls=20, per_seconds=3600)  # adding team members by e-mail address
invite_limiter = RateLimiter(max_calls=60, per_seconds=3600)  # judge invitations of one organizer
refusal_limiter = RateLimiter(max_calls=20, per_seconds=60)  # audit entries about refused access

ALL_LIMITERS = tuple(limiter for limiter in globals().values() if isinstance(limiter, RateLimiter))
