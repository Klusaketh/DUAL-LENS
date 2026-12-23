"""Exact numbers in the database, the final score policy and the submission state machine."""

import itertools
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.ai.mock_provider import register_scripts
from app.ai.mock_scripts import MockScript, scores
from app.database.session import read_session, write_session
from app.database.types import ExactDecimal
from app.models import FinalResult, Submission
from app.models.enums import SubmissionStatus
from app.schemas.common import display_score
from app.services.scoring_engine import auto_final_score, manual_final_score
from app.services.state_machine import ALLOWED_TRANSITIONS, transition
from app.utils.errors import InvalidStateError
from tests.helpers import World


def test_final_score_is_the_exact_mean() -> None:
    assert auto_final_score(Decimal("82"), Decimal("85")) == Decimal("83.5")
    assert auto_final_score(Decimal("80"), Decimal("85")) == Decimal("82.5")
    assert auto_final_score(Decimal("82.5"), Decimal("85")) == Decimal("83.75")


def test_human_score_is_the_sum_of_the_criteria() -> None:
    assert manual_final_score([Decimal("17"), Decimal("20.5"), Decimal("0")]) == Decimal("37.5")


def test_display_is_rounded_half_up_only_for_people() -> None:
    assert display_score(Decimal("83.875")) == "83.88"
    assert display_score(Decimal("83.500")) == "83.50"


def test_database_refuses_floats_and_never_rounds_silently() -> None:
    column = ExactDecimal(7, 3)
    dialect = type("Dialect", (), {"name": "sqlite"})
    assert column.process_bind_param(Decimal("83.875"), dialect) == "83.875"
    with pytest.raises(TypeError):
        column.process_bind_param(83.875, dialect)
    with pytest.raises(ValueError):
        column.process_bind_param(Decimal("83.8755"), dialect)


def test_mean_with_three_digits_is_stored_exactly(world: World) -> None:
    """A = 82.5 and B = 85: the mean 83.75 must come back from the database unchanged."""
    register_scripts(
        "Exact mean",
        MockScript(scores("17", "20", "17", "12.5", "8", "8")),
        MockScript(scores("17", "21", "17.5", "13", "8", "8.5")),
    )
    world.evaluated("Exact mean")
    with read_session() as db:
        assert db.query(FinalResult).one().final_score == Decimal("83.75")
        if db.get_bind().dialect.name == "postgresql":
            stored = db.execute(text("SELECT final_score::text, pg_typeof(final_score)::text FROM final_results"))
            assert tuple(stored.one()) == ("83.750", "numeric")  # exact NUMERIC, not a float
        else:
            stored = db.execute(text("SELECT final_score, typeof(final_score) FROM final_results")).one()
            assert tuple(stored) == ("83.750", "text")  # not a binary float


def _new_submission(world: World) -> str:
    return world.draft(world.open_hackathon(), "State test")


@pytest.mark.parametrize(
    ("start", "end"),
    [pair for pair in itertools.product(SubmissionStatus, repeat=2) if pair not in ALLOWED_TRANSITIONS],
    ids=lambda status: status.value,
)
def test_transitions_outside_the_diagram_are_refused(start: SubmissionStatus, end: SubmissionStatus) -> None:
    with write_session() as db, pytest.raises(InvalidStateError):
        transition(db, Submission(), start, end)


def test_final_states_cannot_be_left() -> None:
    final = {SubmissionStatus.AUTO_FINALIZED, SubmissionStatus.MANUALLY_FINALIZED}
    assert not [pair for pair in ALLOWED_TRANSITIONS if pair[0] in final]


def test_compare_and_set_refuses_a_stale_status(world: World) -> None:
    _new_submission(world)
    with write_session() as db:
        submission = db.query(Submission).one()
        with pytest.raises(InvalidStateError) as error:
            transition(db, submission, SubmissionStatus.AWAITING_EVALUATIONS, SubmissionStatus.EVALUATING)
    assert error.value.details == {"current_status": "draft", "expected_status": "awaiting_evaluations"}
