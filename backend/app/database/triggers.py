"""SQLite triggers: the database refuses changes that must never happen.

The PostgreSQL version of these rules is in supabase/migrations/.
"""

from sqlalchemy import Connection


def _refuse(name: str, table: str, operation: str, message: str, when: str = "") -> str:
    condition = f"WHEN {when} " if when else ""
    return (
        f"CREATE TRIGGER {name} BEFORE {operation} ON {table} {condition}"
        f"BEGIN SELECT RAISE(ABORT, '{message}'); END"
    )


# Rows in these tables can be added, but never changed or removed.
APPEND_ONLY_TABLES = (
    "model_rates", "model_studies", "audit_logs", "final_results", "verification_results",
    "criterion_scores", "evidence_references", "manual_review_scores",
)

_statements: list[str] = []
for _table in APPEND_ONLY_TABLES:
    for _operation in ("UPDATE", "DELETE"):
        _statements.append(
            _refuse(f"trg_{_table}_no_{_operation.lower()}", _table, _operation, f"{_table} is append-only")
        )

_statements += [
    _refuse("trg_model_choice", "event_models", "UPDATE", "model choice is locked",
            "EXISTS (SELECT 1 FROM evaluation_jobs j JOIN submissions s ON s.id = j.submission_id "
            "WHERE s.hackathon_id = OLD.hackathon_id)"),
    _refuse("trg_model_choice_delete", "event_models", "DELETE", "model choice cannot be deleted"),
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

# --- Submitted projects, their evidence, jobs and results (see 20261227091000_integrity_rules.sql) ---

STATUS_STEPS = (
    "draft>awaiting_evaluations", "draft>failed", "awaiting_evaluations>draft",
    "awaiting_evaluations>evaluating", "evaluating>awaiting_verification",
    "awaiting_verification>auto_finalized", "awaiting_verification>manual_review_required",
    "failed>manual_review_required", "manual_review_required>manually_finalized",
)
_SUBMITTED_FIELDS = (
    "hackathon_id", "team_id", "project_title", "project_description", "github_url", "demo_url", "additional_info",
    "problem_statement", "proposed_solution", "tech_stack", "submitted_by", "submitted_at",
)
_JOB_INPUT = (
    "submission_id", "attempt_number", "rubric_id", "prompt_version", "input_package_hash", "input_truncated",
    "injection_findings", "redaction_summary", "idempotency_key", "triggered_by",
)
_FILE_FIELDS = (
    "submission_id", "storage_path", "original_filename", "detected_mime_type", "size_bytes", "sha256",
    "extraction_status", "extraction_error", "page_count", "uploaded_by", "malware_scan",
)


def _changed(*columns: str) -> str:
    return "(" + " OR ".join(f"NEW.{column} IS NOT OLD.{column}" for column in columns) + ")"


def _project(table: str, row: str) -> str:
    """The submission that a row of evidence belongs to."""
    if table in ("document_segments", "archive_contents"):
        return f"(SELECT submission_id FROM submission_files WHERE id = {row}.file_id)"
    return f"{row}.submission_id"


def _project_status(table: str, row: str) -> str:
    return f"(SELECT status FROM submissions WHERE id = {_project(table, row)})"


def _removed(row: str) -> str:
    """True for the text of a file that the team removed from its draft."""
    return f"(SELECT NOT is_active FROM submission_files WHERE id = {row}.file_id)"


def _released(table: str, row: str) -> str:
    return (f"(SELECT h.results_released_at IS NOT NULL FROM submissions s JOIN hackathons h ON h.id = s.hackathon_id "
            f"WHERE s.id = {_project(table, row)})")


_EVIDENCE = "the evidence of a submitted project cannot be changed"
_PACKAGE = "an evidence package cannot be changed"
_statements += [
    _refuse("trg_submissions_no_delete", "submissions", "DELETE", "submitted projects cannot be deleted",
            "OLD.status <> 'draft'"),
    _refuse("trg_submissions_steps", "submissions", "UPDATE", "this status step is not allowed",
            "NEW.status <> OLD.status AND (OLD.status || '>' || NEW.status) NOT IN ("
            + ", ".join(f"'{step}'" for step in STATUS_STEPS) + ")"),
    _refuse("trg_submissions_frozen", "submissions", "UPDATE", "submitted projects cannot be changed",
            f"OLD.status <> 'draft' AND {_changed(*_SUBMITTED_FIELDS)}"),
    _refuse("trg_submissions_rubric", "submissions", "UPDATE", "the rubric of an evaluated project cannot be changed",
            "OLD.rubric_id IS NOT NULL AND NEW.rubric_id IS NOT OLD.rubric_id "
            "AND OLD.status NOT IN ('draft', 'awaiting_evaluations')"),
    _refuse("trg_submission_files_insert", "submission_files", "INSERT", _EVIDENCE,
            f"{_project_status('submission_files', 'NEW')} <> 'draft'"),
    _refuse("trg_submission_files_no_delete", "submission_files", "DELETE", _EVIDENCE),
    _refuse("trg_submission_files_frozen", "submission_files", "UPDATE", _EVIDENCE,
            f"{_changed(*_FILE_FIELDS)} "
            f"OR ({_changed('is_active', 'category')} AND {_project_status('submission_files', 'OLD')} <> 'draft') "
            f"OR ({_changed('purged_at')} AND (OLD.purged_at IS NOT NULL "
            f"OR (NEW.is_active AND NOT {_released('submission_files', 'OLD')})))"),
    _refuse("trg_submission_files_no_return", "submission_files", "UPDATE", "a removed file cannot come back",
            "NEW.is_active AND NOT OLD.is_active"),
    _refuse("trg_document_segments_insert", "document_segments", "INSERT", _EVIDENCE,
            f"{_project_status('document_segments', 'NEW')} <> 'draft'"),
    _refuse("trg_document_segments_no_delete", "document_segments", "DELETE", _EVIDENCE),
    _refuse("trg_document_segments_frozen", "document_segments", "UPDATE", _EVIDENCE,
            f"NEW.content <> '' OR {_changed('file_id', 'segment_type', 'segment_number', 'position')} "
            f"OR NOT ({_released('document_segments', 'OLD')} OR {_removed('OLD')})"),
    _refuse("trg_repository_snapshots_insert", "repository_snapshots", "INSERT", _EVIDENCE,
            f"{_project_status('repository_snapshots', 'NEW')} NOT IN ('draft', 'awaiting_evaluations')"),
    _refuse("trg_repository_snapshots_no_update", "repository_snapshots", "UPDATE", _EVIDENCE),
    _refuse("trg_repository_snapshots_delete", "repository_snapshots", "DELETE", _EVIDENCE,
            f"{_project_status('repository_snapshots', 'OLD')} <> 'draft' "
            f"AND NOT {_released('repository_snapshots', 'OLD')}"),
    _refuse("trg_archive_contents_insert", "archive_contents", "INSERT", _EVIDENCE,
            f"{_project_status('archive_contents', 'NEW')} <> 'draft'"),
    _refuse("trg_archive_contents_no_update", "archive_contents", "UPDATE", _EVIDENCE),
    _refuse("trg_archive_contents_delete", "archive_contents", "DELETE", _EVIDENCE,
            f"NOT ({_released('archive_contents', 'OLD')} OR {_removed('OLD')})"),
    # Written together with its job. After that it can only be emptied, once, after the results.
    _refuse("trg_evidence_packages_insert", "evidence_packages", "INSERT", _PACKAGE,
            "NEW.purged_at IS NOT NULL OR NOT EXISTS (SELECT 1 FROM evaluation_jobs j "
            "WHERE j.id = NEW.job_id AND j.submission_id = NEW.submission_id AND j.status = 'queued')"),
    _refuse("trg_evidence_packages_frozen", "evidence_packages", "UPDATE", _PACKAGE,
            f"OLD.purged_at IS NOT NULL OR NEW.purged_at IS NULL OR NEW.markdown <> '' OR NEW.manifest <> '[]' "
            f"OR {_changed('job_id', 'submission_id', 'markdown_sha256', 'summary', 'created_at')} "
            f"OR NOT {_released('evidence_packages', 'OLD')}"),
    _refuse("trg_evidence_packages_no_delete", "evidence_packages", "DELETE", _PACKAGE),
    _refuse("trg_evaluation_jobs_frozen", "evaluation_jobs", "UPDATE", "the input of an evaluation cannot be changed",
            f"OLD.status IN ('completed', 'failed') OR (OLD.status = 'running' AND NEW.status = 'queued') "
            f"OR {_changed(*_JOB_INPUT)}"),
    _refuse("trg_evaluation_jobs_no_delete", "evaluation_jobs", "DELETE", "evaluation jobs cannot be deleted"),
    _refuse("trg_hackathons_released_once", "hackathons", "UPDATE", "released results cannot be taken back",
            f"OLD.results_released_at IS NOT NULL AND ({_changed('results_released_at')} OR NEW.status <> 'completed')"),
    # The same checks as in the model, for databases that were created before version 1.2.
    _refuse("trg_verification_results_limit", "verification_results", "INSERT", "the limit of 5 marks is fixed",
            "CAST(NEW.threshold AS REAL) <> 5"),
    _refuse("trg_final_results_auto", "final_results", "INSERT",
            "an automatic result needs an eligible verification with this score",
            "NEW.source = 'auto' AND NOT EXISTS (SELECT 1 FROM verification_results v "
            "WHERE v.id = NEW.verification_result_id AND v.submission_id = NEW.submission_id "
            "AND v.decision = 'auto_finalize_eligible' AND CAST(NEW.final_score AS REAL) = "
            "(CAST(v.total_a AS REAL) + CAST(v.total_b AS REAL)) / 2)"),
    _refuse("trg_final_results_manual", "final_results", "INSERT",
            "a judge result needs a finalized review with this score",
            "NEW.source = 'manual' AND NOT EXISTS (SELECT 1 FROM manual_reviews r "
            "WHERE r.id = NEW.manual_review_id AND r.submission_id = NEW.submission_id AND r.status = 'finalized' "
            "AND r.reviewer_id = NEW.finalized_by AND r.final_score = NEW.final_score "
            "AND CAST(r.final_score AS REAL) = (SELECT sum(CAST(s.score AS REAL)) FROM manual_review_scores s "
            "WHERE s.manual_review_id = r.id))"),
]


def install(connection: Connection) -> None:
    """Creates the rules. A rule whose text changed in a new version replaces the old one."""
    rows = connection.exec_driver_sql("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")
    present = {row.name: row.sql for row in rows}
    for statement in _statements:
        name = statement.split()[2]
        if present.get(name) != statement:
            connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {name}")
            connection.exec_driver_sql(statement)
