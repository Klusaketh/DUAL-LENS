"""Evaluator B: Anthropic Claude, through the Messages API with structured outputs.

Checked against https://platform.claude.com/docs/en/build-with-claude/structured-outputs
(anthropic SDK 2.x) in December 2026. Two points differ from the first LLD draft:
- `output_config.format` replaces "one forced tool": current Claude models reject forced tools.
- No temperature: the current API version rejects it on every Claude model.
"""

from typing import TYPE_CHECKING, Any

from app.ai.base import BaseEvaluator, ProviderCallError, ProviderReply, status_error
from app.ai.input_package import EvaluationInputPackage
from app.ai.prompts import build_messages
from app.ai.schemas import provider_json_schema
from app.models.enums import AIProvider

if TYPE_CHECKING:
    import anthropic

# The SDK is imported only when a real request is made: mock mode and most tests
# do not need it.


class ClaudeEvaluator(BaseEvaluator):
    provider = AIProvider.ANTHROPIC

    def _make_client(self) -> "anthropic.AsyncAnthropic":
        import anthropic

        # max_retries=0: the base class does the retries, so that they are counted and stored.
        return anthropic.AsyncAnthropic(
            api_key=self.settings.api_key, timeout=self.settings.timeout_seconds, max_retries=0
        )

    def _build_request(self, package: EvaluationInputPackage) -> dict[str, Any]:
        system_message, user_message = build_messages(package)
        return {
            "model": self.settings.model_id,
            "system": system_message,
            "messages": [{"role": "user", "content": user_message}],
            "max_tokens": self.settings.max_output_tokens,
            "output_config": {"format": {"type": "json_schema", "schema": provider_json_schema()}},
        }

    async def _call_provider(self, package: EvaluationInputPackage) -> ProviderReply:
        import anthropic

        try:
            async with self._make_client() as client:
                response = await client.messages.create(**self._build_request(package))
        except anthropic.APITimeoutError as error:
            raise ProviderCallError(
                "PROVIDER_TIMEOUT", "The provider did not answer in time.", retryable=True
            ) from error
        except anthropic.APIStatusError as error:
            raise status_error(error.status_code, error.response.headers) from error
        except anthropic.APIConnectionError as error:
            raise ProviderCallError(
                "PROVIDER_ERROR", "Could not connect to the provider.", retryable=True
            ) from error

        raw_response = response.model_dump(mode="json")
        if response.stop_reason == "refusal":
            # No automatic fallback model: the stored model ID must be the one that scored.
            raise ProviderCallError(
                "PROVIDER_REFUSED", "The model refused to evaluate this submission.", raw_response=raw_response
            )
        if response.stop_reason != "end_turn":
            raise ProviderCallError(
                "OUTPUT_INCOMPLETE", "The model's answer was cut off.", raw_response=raw_response
            )
        return ProviderReply(
            output_text="".join(block.text for block in response.content if block.type == "text"),
            raw_response=raw_response,
            model_id=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
