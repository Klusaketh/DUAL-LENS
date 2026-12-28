"""Offline fixture for an independent third opinion. No live provider has been selected."""
from decimal import Decimal

from app.ai.input_package import EvaluationInputPackage
from app.ai.mock_provider import _quote
from app.ai.schemas import CriterionResult, ModelEvaluationOutput


def scripted_opinion(package: EvaluationInputPackage) -> str:
    """The only input is the same frozen package received by the two official evaluators."""
    rows = []
    for index, item in enumerate(package.criteria):
        quote = _quote(item, package.segments, index)
        score = (item.max_score * Decimal("1.5")).to_integral_value() / 2 if quote else Decimal(0)
        rows.append(CriterionResult(
            criterion_id=item.criterion_key, score=score, maximum_score=item.max_score,
            feedback="Scripted third opinion.", evidence=[quote] if quote else [],
        ))
    return ModelEvaluationOutput(
        rubric_version=package.rubric_version, criteria=rows,
        total_score=sum((r.score for r in rows), Decimal(0)), strengths=[], weaknesses=[],
        recommendations=[], limitations=["Demo fixture only."],
    ).model_dump_json()
