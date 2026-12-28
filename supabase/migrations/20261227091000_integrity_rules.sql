-- Rules that hold even when the program has an error or somebody works directly in the database.
-- backend/app/database/triggers.py has the same rules for SQLite.

-- 1. The limit of 5 marks is an approved rule. NOT VALID: checked for every new row,
--    older rows stay as they are.
ALTER TABLE verification_results
    ADD CONSTRAINT ck_verification_results_limit_is_fixed CHECK (threshold = 5) NOT VALID,
    ADD CONSTRAINT ck_verification_results_difference_is_exact CHECK (
        difference IS NULL OR (total_a IS NOT NULL AND total_b IS NOT NULL AND difference = abs(total_a - total_b))
    ) NOT VALID;


-- 2. A final result must match the decision it comes from.
CREATE FUNCTION check_final_result() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF NEW.source = 'auto' AND NOT EXISTS (
        SELECT 1 FROM verification_results v
        WHERE v.id = NEW.verification_result_id
          AND v.submission_id = NEW.submission_id
          AND v.decision = 'auto_finalize_eligible'
          AND NEW.final_score = (v.total_a + v.total_b) / 2
    ) THEN
        RAISE EXCEPTION 'an automatic result needs an eligible verification with this score' USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.source = 'manual' AND NOT EXISTS (
        SELECT 1 FROM manual_reviews r
        WHERE r.id = NEW.manual_review_id
          AND r.submission_id = NEW.submission_id
          AND r.status = 'finalized'
          AND r.reviewer_id = NEW.finalized_by
          AND r.final_score = NEW.final_score
          AND r.final_score = (SELECT sum(s.score) FROM manual_review_scores s WHERE s.manual_review_id = r.id)
    ) THEN
        RAISE EXCEPTION 'a judge result needs a finalized review with this score' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_final_results_match BEFORE INSERT ON final_results
    FOR EACH ROW EXECUTE FUNCTION check_final_result();


-- 3. A submitted project cannot change, and its status only moves along the allowed steps
--    (backend/app/services/state_machine.py).
CREATE FUNCTION protect_submission() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'draft' THEN
            RAISE EXCEPTION 'submitted projects cannot be deleted' USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF NEW.status <> OLD.status AND (OLD.status::text || '>' || NEW.status::text) NOT IN (
        'draft>awaiting_evaluations', 'draft>failed', 'awaiting_evaluations>draft',
        'awaiting_evaluations>evaluating', 'evaluating>awaiting_verification',
        'awaiting_verification>auto_finalized', 'awaiting_verification>manual_review_required',
        'failed>manual_review_required', 'manual_review_required>manually_finalized'
    ) THEN
        RAISE EXCEPTION 'this status step is not allowed' USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.status <> 'draft' AND (
        NEW.hackathon_id, NEW.team_id, NEW.project_title, NEW.project_description, NEW.github_url, NEW.demo_url,
        NEW.additional_info, NEW.problem_statement, NEW.proposed_solution, NEW.tech_stack, NEW.submitted_by, NEW.submitted_at
    ) IS DISTINCT FROM (
        OLD.hackathon_id, OLD.team_id, OLD.project_title, OLD.project_description, OLD.github_url, OLD.demo_url,
        OLD.additional_info, OLD.problem_statement, OLD.proposed_solution, OLD.tech_stack, OLD.submitted_by, OLD.submitted_at
    ) THEN
        RAISE EXCEPTION 'submitted projects cannot be changed' USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.rubric_id IS NOT NULL AND NEW.rubric_id IS DISTINCT FROM OLD.rubric_id
            AND OLD.status NOT IN ('draft', 'awaiting_evaluations') THEN
        RAISE EXCEPTION 'the rubric of an evaluated project cannot be changed' USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_submissions_protected BEFORE UPDATE OR DELETE ON submissions
    FOR EACH ROW EXECUTE FUNCTION protect_submission();


-- 4. The evidence of a submitted project cannot change. After the results are released, the
--    retention job may delete documents: it empties the text, and the rows stay for the quotes.
CREATE FUNCTION protect_evidence() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    project uuid;
    project_status submission_status;
    released boolean;
BEGIN
    IF TG_TABLE_NAME = 'document_segments' THEN
        SELECT f.submission_id INTO project FROM submission_files f
        WHERE f.id = CASE WHEN TG_OP = 'DELETE' THEN OLD.file_id ELSE NEW.file_id END;
    ELSE
        project := CASE WHEN TG_OP = 'DELETE' THEN OLD.submission_id ELSE NEW.submission_id END;
    END IF;
    SELECT s.status, h.results_released_at IS NOT NULL INTO project_status, released
    FROM submissions s JOIN hackathons h ON h.id = s.hackathon_id WHERE s.id = project;

    IF TG_OP = 'INSERT' THEN
        IF project_status = 'draft' OR (TG_TABLE_NAME = 'repository_snapshots' AND project_status = 'awaiting_evaluations') THEN
            RETURN NEW;
        END IF;
    ELSIF TG_OP = 'DELETE' THEN
        IF TG_TABLE_NAME = 'repository_snapshots' AND (project_status = 'draft' OR released) THEN
            RETURN OLD;
        END IF;
    ELSIF TG_TABLE_NAME = 'document_segments' THEN
        IF released AND NEW.content = '' AND to_jsonb(NEW) - 'content' = to_jsonb(OLD) - 'content' THEN
            RETURN NEW;
        END IF;
    ELSIF TG_TABLE_NAME = 'submission_files' THEN
        IF (project_status = 'draft'
                AND to_jsonb(NEW) - 'is_active' - 'category' = to_jsonb(OLD) - 'is_active' - 'category')
            OR (released AND OLD.purged_at IS NULL
                AND to_jsonb(NEW) - 'purged_at' = to_jsonb(OLD) - 'purged_at') THEN
            RETURN NEW;
        END IF;
    END IF;
    RAISE EXCEPTION 'the evidence of a submitted project cannot be changed' USING ERRCODE = 'restrict_violation';
END;
$$;
CREATE TRIGGER trg_submission_files_protected BEFORE INSERT OR UPDATE OR DELETE ON submission_files
    FOR EACH ROW EXECUTE FUNCTION protect_evidence();
CREATE TRIGGER trg_document_segments_protected BEFORE INSERT OR UPDATE OR DELETE ON document_segments
    FOR EACH ROW EXECUTE FUNCTION protect_evidence();
CREATE TRIGGER trg_repository_snapshots_protected BEFORE INSERT OR UPDATE OR DELETE ON repository_snapshots
    FOR EACH ROW EXECUTE FUNCTION protect_evidence();


-- 5. What an evaluation job was started with never changes, and a finished job stays finished.
CREATE TRIGGER trg_evaluation_jobs_frozen BEFORE UPDATE ON evaluation_jobs
    FOR EACH ROW
    WHEN (
        OLD.status IN ('completed', 'failed')
        OR (OLD.status = 'running' AND NEW.status = 'queued')
        OR (NEW.id, NEW.submission_id, NEW.attempt_number, NEW.rubric_id, NEW.prompt_version, NEW.input_package_hash,
            NEW.input_truncated, NEW.injection_findings, NEW.redaction_summary, NEW.idempotency_key, NEW.triggered_by)
           IS DISTINCT FROM
           (OLD.id, OLD.submission_id, OLD.attempt_number, OLD.rubric_id, OLD.prompt_version, OLD.input_package_hash,
            OLD.input_truncated, OLD.injection_findings, OLD.redaction_summary, OLD.idempotency_key, OLD.triggered_by)
    )
    EXECUTE FUNCTION refuse_change('the input of an evaluation cannot be changed');
CREATE TRIGGER trg_evaluation_jobs_no_delete BEFORE DELETE ON evaluation_jobs
    FOR EACH ROW EXECUTE FUNCTION refuse_change('evaluation jobs cannot be deleted');


-- 6. Results are released once and stay released.
CREATE TRIGGER trg_hackathons_released_once BEFORE UPDATE ON hackathons
    FOR EACH ROW
    WHEN (OLD.results_released_at IS NOT NULL AND (
        NEW.results_released_at IS DISTINCT FROM OLD.results_released_at OR NEW.status <> 'completed'))
    EXECUTE FUNCTION refuse_change('released results cannot be taken back');


-- TRUNCATE skips row triggers, so it is refused separately.
CREATE TRIGGER trg_submissions_no_truncate BEFORE TRUNCATE ON submissions
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('submitted projects cannot be deleted');
CREATE TRIGGER trg_submission_files_no_truncate BEFORE TRUNCATE ON submission_files
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('the evidence of a submitted project cannot be changed');
CREATE TRIGGER trg_document_segments_no_truncate BEFORE TRUNCATE ON document_segments
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('the evidence of a submitted project cannot be changed');
CREATE TRIGGER trg_evaluation_jobs_no_truncate BEFORE TRUNCATE ON evaluation_jobs
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('evaluation jobs cannot be deleted');

REVOKE ALL ON FUNCTION check_final_result() FROM PUBLIC;
REVOKE ALL ON FUNCTION protect_submission() FROM PUBLIC;
REVOKE ALL ON FUNCTION protect_evidence() FROM PUBLIC;
