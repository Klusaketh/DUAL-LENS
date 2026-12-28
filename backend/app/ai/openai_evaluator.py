"""Evaluator A: OpenAI, through the Responses API with Structured Outputs.

Checked against https://developers.openai.com/api/docs/guides/structured-outputs
(openai SDK 3.x) in December 2026.
"""

from typing import TYPE_CHECKING, Any

from app.ai.base import BaseEvaluator, ProviderCallError, ProviderReply, status_error
from app.ai.input_package import EvaluationInputPackage
from app.ai.prompts import build_messages
from app.ai.schemas import provider_json_schema
from app.models.enums import AIProvider

if TYPE_CHECKING:
    import openai

# The SDK is imported only when a real request is made: mock mode and most tests
# do not need it.


class OpenAIEvaluator(BaseEvaluator):
    provider = AIProvider.OPENAI

    def _make_client(self) -> "openai.AsyncOpenAI":
        import openai

        # max_retries=0: the base class does the retries, so that they are counted and stored.
        return openai.AsyncOpenAI(
            api_key=self.settings.api_key, timeout=self.settings.timeout_seconds, max_retries=0
        )

    def _build_request(self, package: EvaluationInputPackage) -> dict[str, Any]:
        system_message, user_message = build_messages(package)
        request: dict[str, Any] = {
            "model": self.settings.model_id,
            "instructions": system_message,
            "input": user_message,
            "max_output_tokens": self.settings.max_output_tokens,
            "store": False,  # do not keep student documents at the provider for later retrieval
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "submission_evaluation",
                    "schema": provider_json_schema(),
                    "strict": True,
                }
            },
        }
        if self.settings.temperature is not None:  # many current models reject this parameter
            request["temperature"] = self.settings.temperature
        return request

    async def _call_provider(self, package: EvaluationInputPackage) -> ProviderReply:
        import openai

        try:
            async with self._make_client() as client:
                response = await client.responses.create(**self._build_request(package))
        except openai.APITimeoutError as error:
            raise ProviderCallError(
                "PROVIDER_TIMEOUT", "The provider did not answer in time.", retryable=True
            ) from error
        except openai.APIStatusError as error:
            raise status_error(error.status_code, error.response.headers) from error
        except openai.APIConnectionError as error:
            raise ProviderCallError(
                "PROVIDER_ERROR", "Could not connect to the provider.", retryable=True
            ) from error

        raw_response = response.model_dump(mode="json")
        raw_response.pop("instructions", None)  # OpenAI repeats our system prompt: do not store or show it
        if any(
            part.type == "refusal"
            for item in response.output if item.type == "message"
            for part in item.content
        ):
            raise ProviderCallError(
                "PROVIDER_REFUSED", "The model refused to evaluate this submission.", raw_response=raw_response
            )
        if response.status != "completed":
            raise ProviderCallError(
                "OUTPUT_INCOMPLETE", "The model's answer was cut off.", raw_response=raw_response
            )
        return ProviderReply(
            output_text=response.output_text,
            raw_response=raw_response,
            model_id=response.model,
            input_tokens=response.usage.input_tokens if response.usage else None,
            output_tokens=response.usage.output_tokens if response.usage else None,
        )
