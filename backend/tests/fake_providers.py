"""A fake OpenAI and Anthropic server inside the test process.

The real SDKs and adapters run; only the network is replaced. So these tests prove that our
requests are accepted by the installed SDK versions, without keys and without cost.
"""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from app.ai.claude_evaluator import ClaudeEvaluator
from app.ai.openai_evaluator import OpenAIEvaluator
from app.ai.prompts import SYSTEM_PROMPT

Reply = Callable[[], httpx2.Response]


def openai_reply(text: str, **changes: Any) -> httpx2.Response:
    content = {"type": "output_text", "text": text, "annotations": []}
    body = {
        "id": "resp_test", "object": "response", "created_at": 0, "model": "test-openai-model",
        "status": "completed", "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
        "instructions": SYSTEM_PROMPT,  # the real API repeats them in every answer
        "output": [
            {"type": "message", "id": "msg_test", "role": "assistant", "status": "completed", "content": [content]}
        ],
        "usage": {
            "input_tokens": 1200, "output_tokens": 340, "total_tokens": 1540,
            "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0},
        },
        **changes,
    }
    return httpx2.Response(200, json=body)


def openai_refusal() -> httpx2.Response:
    content = {"type": "refusal", "refusal": "I cannot help with this."}
    message = {"type": "message", "id": "m", "role": "assistant", "status": "completed", "content": [content]}
    return openai_reply("", output=[message])


def claude_reply(text: str, stop_reason: str = "end_turn", model: str = "test-claude-model") -> httpx2.Response:
    body = {
        "id": "msg_test", "type": "message", "role": "assistant", "model": model,
        "content": [{"type": "text", "text": text}], "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1300, "output_tokens": 360},
    }
    return httpx2.Response(200, json=body)


def http_error(status: int, headers: dict[str, str] | None = None) -> httpx2.Response:
    return httpx2.Response(status, headers=headers, json={"error": {"type": "x", "message": "key test-secret"}})


class FakeServer:
    """Answers the calls in order (the last answer is repeated) and records every request."""

    def __init__(self) -> None:
        self.answers: list[Any] = []
        self.requests: list[httpx2.Request] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        answer = self.answers[min(len(self.requests), len(self.answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    @property
    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(request.content) for request in self.requests]

    def client(self) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(transport=httpx2.MockTransport(self.handle))


def install(monkeypatch: pytest.MonkeyPatch) -> tuple[FakeServer, FakeServer]:
    """Connect both adapters to fake servers. Returns (OpenAI server, Anthropic server)."""
    import anthropic
    import openai

    server_a, server_b = FakeServer(), FakeServer()
    monkeypatch.setattr(
        OpenAIEvaluator, "_make_client",
        lambda self: openai.AsyncOpenAI(
            api_key=self.settings.api_key, max_retries=0, http_client=server_a.client()
        ),
    )
    monkeypatch.setattr(
        ClaudeEvaluator, "_make_client",
        lambda self: anthropic.AsyncAnthropic(
            api_key=self.settings.api_key, max_retries=0, http_client=server_b.client()
        ),
    )
    return server_a, server_b
