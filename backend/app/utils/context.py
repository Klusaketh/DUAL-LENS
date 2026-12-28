"""Facts about the current request that the audit log needs, without passing them through every function."""

from contextvars import ContextVar

# Empty in the worker and in scripts, because there is no request.
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
