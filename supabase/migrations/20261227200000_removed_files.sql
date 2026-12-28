-- A file that the team removes from its draft is really deleted: the stored document and its text.
-- The row stays, because the history of the team and the audit log point to it.
-- Until now this was allowed only after the results were released, and a removed file could come back.
-- backend/app/database/triggers.py has the same rules for SQLite.
CREATE OR REPLACE FUNCTION protect_evidence() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    project uuid;
    project_status submission_status;
    released boolean;
    removed boolean := false;
BEGIN
    IF TG_TABLE_NAME = 'document_segments' THEN
        SELECT f.submission_id, NOT f.is_active INTO project, removed FROM submission_files f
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
        IF (released OR removed) AND NEW.content = '' AND to_jsonb(NEW) - 'content' = to_jsonb(OLD) - 'content' THEN
            RETURN NEW;
        END IF;
    ELSIF TG_TABLE_NAME = 'submission_files' THEN
        IF NEW.is_active AND NOT OLD.is_active THEN
            RAISE EXCEPTION 'a removed file cannot come back' USING ERRCODE = 'restrict_violation';
        END IF;
        IF (project_status = 'draft'
                AND to_jsonb(NEW) - 'is_active' - 'category' = to_jsonb(OLD) - 'is_active' - 'category')
            OR ((released OR NOT NEW.is_active) AND OLD.purged_at IS NULL
                AND to_jsonb(NEW) - 'purged_at' = to_jsonb(OLD) - 'purged_at') THEN
            RETURN NEW;
        END IF;
    END IF;
    RAISE EXCEPTION 'the evidence of a submitted project cannot be changed' USING ERRCODE = 'restrict_violation';
END;
$$;
REVOKE ALL ON FUNCTION protect_evidence() FROM PUBLIC;
