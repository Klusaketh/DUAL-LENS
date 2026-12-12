"""Creates the evaluators from the settings."""

import logging

from app.ai.advisory_evaluator import AdvisoryEvaluator, is_third_company
from app.ai.base import BaseEvaluator, EvaluatorSettings
from app.ai.claude_evaluator import ClaudeEvaluator
from app.ai.openai_evaluator import OpenAIEvaluator
from app.config import Settings

logger = logging.getLogger(__name__)


def _common(settings: Settings) -> dict:
    mock = settings.ai_mode == "mock"
    return {
        "timeout_seconds": settings.ai_timeout_seconds,
        "max_retries": settings.ai_max_retries,
        "retry_base_seconds": settings.ai_retry_base_seconds,
        "max_output_tokens": settings.ai_max_output_tokens,
        "mock": mock,
        "mock_delay_seconds": settings.mock_delay_seconds,
    }


def build_evaluators(settings: Settings) -> tuple[BaseEvaluator, BaseEvaluator]:
    """(Evaluator A, Evaluator B). Two separate objects that share nothing."""
    mock = settings.ai_mode == "mock"
    common = _common(settings)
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


def build_advisory_evaluator(settings: Settings) -> BaseEvaluator | None:
    """Evaluator C, or None when it is switched off or not configured (OD-34)."""
    if not settings.advisory_is_configured:
        return None
    mock = settings.ai_mode == "mock"
    if not mock and not is_third_company(settings.advisory_base_url):
        logger.warning("Evaluator C is not used: its endpoint must be https and belong to a third company.")
        return None
    return AdvisoryEvaluator(
        EvaluatorSettings(
            model_id="mock-advisory" if mock else settings.advisory_model_id,
            api_key=settings.advisory_api_key.get_secret_value(),
            **_common(settings),
        ),
        base_url=settings.advisory_base_url,
    )
