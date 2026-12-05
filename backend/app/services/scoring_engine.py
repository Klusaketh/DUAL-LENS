"""Final score policy. Exact decimals, never rounded (OD-05, OD-25)."""

from collections.abc import Iterable
from decimal import Decimal

AUTO_METHOD = "mean_of_two_v1"
MANUAL_METHOD = "human_review"


def auto_final_score(total_a: Decimal, total_b: Decimal) -> Decimal:
    """Mean of both totals, e.g. (82 + 85) / 2 = 83.5"""
    return (total_a + total_b) / Decimal(2)


def manual_final_score(criterion_scores: Iterable[Decimal]) -> Decimal:
    """Sum of the human's criterion scores."""
    return sum(criterion_scores, Decimal(0))
