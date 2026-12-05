"""Creates the two evaluators from the settings."""

from app.ai.base import BaseEvaluator, EvaluatorSettings
from app.ai.claude_evaluator import ClaudeEvaluator
from app.ai.openai_evaluator import OpenAIEvaluator
from app.config import Settings


def build_evaluators(settings: Settings) -> tuple[BaseEvaluator, BaseEvaluator]:
    """(Evaluator A, Evaluator B). Two separate objects that share nothing."""
    mock = settings.ai_mode == "mock"
    common = {
        "timeout_seconds": settings.ai_timeout_seconds,
        "max_retries": settings.ai_max_retries,
        "retry_base_seconds": settings.ai_retry_base_seconds,
        "max_output_tokens": settings.ai_max_output_tokens,
        "mock": mock,
        "mock_delay_seconds": settings.mock_delay_seconds,
    }
    evaluator_a = OpenAIEvaluator(EvaluatorSettings(
        model_id="mock-openai" if mock else settings.openai_model_id,
        api_key=settings.openai_api_key.get_secret_value(),
        temperature=settings.openai_temperature,
        **common,
    ))
    evaluator_b = ClaudeEvaluator(EvaluatorSettings(
        model_id="mock-claude" if mock else settings.anthropic_model_id,
        api_key=settings.anthropic_api_key.get_secret_value(),
        **common,
    ))
    return evaluator_a, evaluator_b
