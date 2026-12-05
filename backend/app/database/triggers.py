"""SQLite triggers: the database refuses changes that must never happen.

The PostgreSQL version of these rules belongs in supabase/migrations/.
"""

from sqlalchemy import DDL, event

from app.database.base import Base


def _refuse(name: str, table: str, operation: str, message: str, when: str = "") -> str:
    condition = f"WHEN {when} " if when else ""
    return (
        f"CREATE TRIGGER IF NOT EXISTS {name} BEFORE {operation} ON {table} {condition}"
        f"BEGIN SELECT RAISE(ABORT, '{message}'); END"
    )


# Rows in these tables can be added, but never changed or removed.
APPEND_ONLY_TABLES = (
    "audit_logs", "final_results", "verification_results",
    "criterion_scores", "evidence_references", "manual_review_scores",
)

_statements: list[str] = []
for _table in APPEND_ONLY_TABLES:
    for _operation in ("UPDATE", "DELETE"):
        _statements.append(
            _refuse(f"trg_{_table}_no_{_operation.lower()}", _table, _operation, f"{_table} is append-only")
        )

_statements += [
    # AI results: frozen as soon as the evaluation has finished.
    _refuse("trg_evaluations_frozen", "evaluations", "UPDATE", "finished evaluations cannot be changed",
            "OLD.status IN ('valid', 'validation_failed', 'failed')"),
    _refuse("trg_evaluations_no_delete", "evaluations", "DELETE", "evaluations cannot be deleted"),
    _refuse("trg_manual_reviews_frozen", "manual_reviews", "UPDATE", "finalized reviews cannot be changed",
            "OLD.status = 'finalized'"),
    _refuse("trg_manual_reviews_no_delete", "manual_reviews", "DELETE", "reviews cannot be deleted"),
    # Approved rubrics: only approved -> archived is allowed, with identical content.
    _refuse("trg_rubrics_immutable", "rubrics", "UPDATE", "approved rubrics are immutable",
            "OLD.status <> 'draft' AND NOT (OLD.status = 'approved' AND NEW.status = 'archived' "
            "AND NEW.title = OLD.title AND NEW.version = OLD.version "
            "AND NEW.hackathon_id = OLD.hackathon_id AND NEW.total_max_score = OLD.total_max_score "
            "AND NEW.content_hash = OLD.content_hash AND NEW.approved_by = OLD.approved_by "
            "AND NEW.approved_at = OLD.approved_at)"),
    _refuse("trg_rubrics_no_delete", "rubrics", "DELETE", "approved rubrics are immutable",
            "OLD.status <> 'draft'"),
]
for _operation, _row in (("INSERT", "NEW"), ("UPDATE", "OLD"), ("DELETE", "OLD")):
    _statements.append(
        _refuse(f"trg_rubric_criteria_no_{_operation.lower()}", "rubric_criteria", _operation,
                "approved rubrics are immutable",
                f"(SELECT status FROM rubrics WHERE id = {_row}.rubric_id) <> 'draft'")
    )
_statements += [
    _refuse("trg_team_members_hackathon", "team_members", "INSERT", "hackathon does not match the team",
            "(SELECT hackathon_id FROM teams WHERE id = NEW.team_id) <> NEW.hackathon_id"),
    _refuse("trg_manual_review_scores_max", "manual_review_scores", "INSERT", "score is above the maximum",
            "CAST(NEW.score AS REAL) > "
            "(SELECT CAST(max_score AS REAL) FROM rubric_criteria WHERE id = NEW.criterion_id)"),
]

for _statement in _statements:
    event.listen(
        Base.metadata, "after_create",
        DDL(_statement.replace("%", "%%")).execute_if(dialect="sqlite"),
    )
