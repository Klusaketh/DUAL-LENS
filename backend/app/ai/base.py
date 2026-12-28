"""What both provider adapters have in common: one call with retries, always a ProviderResult.

Files in app/ai/ only talk to providers. They never import verification or scoring code.
"""

import asyncio
import logging
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from app.ai.input_package import EvaluationInputPackage
from app.models.enums import AIProvider

logger = logging.getLogger(__name__)

MAX_RETRY_WAIT_SECONDS = 30.0


@dataclass
class ProviderReply:
    """One successful answer of a provider."""

    output_text: str  # the JSON text written by the model, not validated yet
    raw_response: dict[str, Any]
    model_id: str | None = None  # the model that the provider names in its answer
    input_tokens: int | None = None
    output_tokens: int | None = None


class ProviderCallError(Exception):
    """One failed call. `retryable` is True only for temporary problems."""

    def __init__(
        self, code: str, message: str, *, retryable: bool = False,
        retry_after: float | None = None, raw_response: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.retry_after = retry_after
        self.raw_response = raw_response


@dataclass
class ProviderResult:
    """Final outcome of one evaluator for one package."""

    provider: AIProvider  # set by the adapter class, never by the model
    model_id: str
    ok: bool
    output_text: str | None
    raw_response: dict[str, Any] | None
    error_code: str | None
    error_message: str | None
    retry_count: int
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    answered_by: str | None = None  # the model that the provider names. None in mock mode


@dataclass(frozen=True)
class EvaluatorSettings:
    model_id: str
    api_key: str = ""
    timeout_seconds: float = 180
    max_retries: int = 2
    retry_base_seconds: float = 2
    max_output_tokens: int = 16000
    temperature: float | None = None
    mock: bool = False
    mock_delay_seconds: float = 0


class BaseEvaluator(ABC):
    provider: ClassVar[AIProvider]

    def __init__(self, settings: EvaluatorSettings):
        self.settings = settings

    @abstractmethod
    async def _call_provider(self, package: EvaluationInputPackage) -> ProviderReply:
        """Send one real request. Raises ProviderCallError when it fails."""

    async def _call_mock(self, package: EvaluationInputPackage, attempt: int) -> ProviderReply:
        from app.ai.mock_provider import mock_reply

        return await mock_reply(self.provider, package, attempt, self.settings.mock_delay_seconds)

    async def evaluate(self, package: EvaluationInputPackage) -> ProviderResult:
        """Never raises. Only temporary errors are retried, never an invalid answer (OD-11)."""
        started = time.perf_counter()
        attempt = 0
        while True:
            try:
                call = self._call_mock(package, attempt) if self.settings.mock else self._call_provider(package)
                reply = await asyncio.wait_for(call, timeout=self.settings.timeout_seconds)
                if not reply.output_text.strip():
                    raise ProviderCallError(
                        "EMPTY_RESPONSE", "The model returned no text.", raw_response=reply.raw_response
                    )
                return self._result(started, attempt, reply=reply)
            except TimeoutError:
                error = ProviderCallError("PROVIDER_TIMEOUT", "The provider did not answer in time.", retryable=True)
            except ProviderCallError as provider_error:
                error = provider_error
            except Exception:
                logger.exception("Unexpected error in the %s adapter", self.provider)
                error = ProviderCallError("PROVIDER_ERROR", "Unexpected error while calling the provider.")

            logger.warning("%s call failed (attempt %s): %s", self.provider, attempt + 1, error.code)
            if not error.retryable or attempt >= self.settings.max_retries:
                return self._result(started, attempt, error=error)
            await asyncio.sleep(self._wait_seconds(attempt, error.retry_after))
            attempt += 1

    def _wait_seconds(self, attempt: int, retry_after: float | None) -> float:
        """2 s, then 4 s, plus a little randomness. The provider's Retry-After wins if longer."""
        base = self.settings.retry_base_seconds
        wait = base * 2**attempt + random.uniform(0, base / 4)
        return min(max(wait, retry_after or 0), MAX_RETRY_WAIT_SECONDS)

    def _result(
        self, started: float, retry_count: int,
        reply: ProviderReply | None = None, error: ProviderCallError | None = None,
    ) -> ProviderResult:
        return ProviderResult(
            provider=self.provider,
            model_id=self.settings.model_id,
            ok=reply is not None,
            output_text=reply.output_text if reply else None,
            raw_response=reply.raw_response if reply else (error.raw_response if error else None),
            error_code=error.code if error else None,
            error_message=error.message if error else None,
            retry_count=retry_count,
            input_tokens=reply.input_tokens if reply else None,
            output_tokens=reply.output_tokens if reply else None,
            latency_ms=int((time.perf_counter() - started) * 1000),
            answered_by=reply.model_id if reply else None,
        )


def read_retry_after(headers: Any) -> float | None:
    """The Retry-After header in seconds, if the provider sent a number."""
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


def status_error(status_code: int, headers: Any) -> ProviderCallError:
    """Translate an HTTP error. The provider's own text is not stored: it may contain part of a key."""
    if status_code == 429:
        return ProviderCallError(
            "PROVIDER_RATE_LIMIT", "The provider's rate limit was reached (HTTP 429).",
            retryable=True, retry_after=read_retry_after(headers),
        )
    return ProviderCallError(
        "PROVIDER_ERROR", f"The provider returned an error (HTTP {status_code}).",
        retryable=status_code >= 500, retry_after=read_retry_after(headers),
    )
