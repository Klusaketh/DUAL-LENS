"""Small in-memory rate limiter (one backend process only)."""

import threading
import time
from collections import defaultdict, deque

from app.utils.errors import RateLimitedError


class RateLimiter:
    def __init__(self, max_calls: int, per_seconds: float):
        self.max_calls = max_calls
        self.per_seconds = per_seconds
        self._calls: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            calls = self._calls[key]
            while calls and now - calls[0] > self.per_seconds:
                calls.popleft()
            if len(calls) >= self.max_calls:
                raise RateLimitedError("Too many requests. Please wait a minute and try again.")
            calls.append(now)

    def reset(self) -> None:
        with self._lock:
            self._calls.clear()


login_limiter = RateLimiter(max_calls=10, per_seconds=60)
evaluation_limiter = RateLimiter(max_calls=60, per_seconds=60)
