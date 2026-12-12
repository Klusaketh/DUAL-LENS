"""Evaluator C: an advisory third opinion from a third company (OD-34).

It is called only after the verification engine has already sent a submission to a human.
It gets the same frozen package as A and B, never their results. Its answer is shown to the
judge as a third opinion. It never finalizes and never changes the stored decision.

Many providers offer an OpenAI-compatible Chat Completions endpoint (for example Google
Gemini, Mistral or DeepSeek), so one adapter with a configurable base URL is enough.
The team chooses the company; it must not be OpenAI or Anthropic.
"""

from typing import Any
from urllib.parse import urlparse

import openai

from app.ai.base import BaseEvaluator, EvaluatorSettings, ProviderCallError, ProviderReply, status_error
from app.ai.input_package import EvaluationInputPackage
from app.ai.prompts import build_messages
from app.ai.schemas import provider_json_schema
from app.models.enums import AIProvider

# Evaluators A and B. A third opinion from one of them would not be independent.
EXCLUDED_HOSTS = ("openai.com", "anthropic.com")


def is_third_company(base_url: str) -> bool:
    host = (urlparse(base_url).hostname or "").lower()
    return base_url.startswith("https://") and bool(host) and not any(
        host == excluded or host.endswith(f".{excluded}") for excluded in EXCLUDED_HOSTS
    )


class AdvisoryEvaluator(BaseEvaluator):
    provider = AIProvider.ADVISORY

    def __init__(self, settings: EvaluatorSettings, base_url: str = ""):
        super().__init__(settings)
        self.base_url = base_url

    def _make_client(self) -> openai.AsyncOpenAI:
        return openai.AsyncOpenAI(
            api_key=self.settings.api_key, base_url=self.base_url,
            timeout=self.settings.timeout_seconds, max_retries=0,
        )

    def _build_request(self, package: EvaluationInputPackage) -> dict[str, Any]:
        system_message, user_message = build_messages(package)
        return {
            "model": self.settings.model_id,
            "messages": [
                {"role": "system", "content": system_message},
                {"role": "user", "content": user_message},
            ],
            "max_tokens": self.settings.max_output_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "submission_evaluation", "schema": provider_json_schema(), "strict": True},
            },
        }

    async def _call_provider(self, package: EvaluationInputPackage) -> ProviderReply:
        try:
            async with self._make_client() as client:
                response = await client.chat.completions.create(**self._build_request(package))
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
        choice = response.choices[0] if response.choices else None
        if choice is None or choice.message.refusal:
            raise ProviderCallError(
                "PROVIDER_REFUSED", "The model refused to evaluate this submission.", raw_response=raw_response
            )
        if choice.finish_reason != "stop":
            raise ProviderCallError(
                "OUTPUT_INCOMPLETE", "The model's answer was cut off.", raw_response=raw_response
            )
        return ProviderReply(
            output_text=choice.message.content or "",
            raw_response=raw_response,
            input_tokens=response.usage.prompt_tokens if response.usage else None,
            output_tokens=response.usage.completion_tokens if response.usage else None,
        )
