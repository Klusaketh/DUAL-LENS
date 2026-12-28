-- Version 2.0, phase 5:
--   evidence_packages    the text that both evaluators received (submission.md) and the list of all files
--   archive_contents     the text of the files in an uploaded project archive (ZIP uploads are switched off)
--   starter_projects     code that the organizer gave to all teams, not counted by the similarity check
--   similarity_reviews   what a person noted about a pair of similar projects
-- backend/app/database/triggers.py has the same rules for SQLite.

ALTER TABLE repository_snapshots ADD COLUMN listing jsonb NOT NULL DEFAULT '[]';

CREATE TABLE archive_contents (
    file_id    uuid        NOT NULL,
    sources    jsonb       NOT NULL,
    listing    jsonb       NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_archive_contents PRIMARY KEY (file_id),
    CONSTRAINT fk_archive_contents_file_id FOREIGN KEY (file_id) REFERENCES submission_files (id)
);

CREATE TABLE evidence_packages (
    job_id          uuid        NOT NULL,
    submission_id   uuid        NOT NULL,
    markdown        text        NOT NULL,
    markdown_sha256 varchar(64) NOT NULL,
    manifest        jsonb       NOT NULL,
    summary         jsonb       NOT NULL,
    purged_at       timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_evidence_packages PRIMARY KEY (job_id),
    CONSTRAINT fk_evidence_packages_job_id FOREIGN KEY (job_id) REFERENCES evaluation_jobs (id),
    CONSTRAINT fk_evidence_packages_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id)
);
CREATE INDEX ix_evidence_packages_submission_id ON evidence_packages (submission_id);

CREATE TABLE starter_projects (
    hackathon_id uuid         NOT NULL,
    url          varchar(500) NOT NULL,
    revision     varchar(40)  NOT NULL,
    sources      jsonb        NOT NULL,
    listing      jsonb        NOT NULL,
    added_by     uuid         NOT NULL,
    created_at   timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT pk_starter_projects PRIMARY KEY (hackathon_id),
    CONSTRAINT fk_starter_projects_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id),
    CONSTRAINT fk_starter_projects_added_by FOREIGN KEY (added_by) REFERENCES users (id)
);

CREATE TABLE similarity_reviews (
    first_id     uuid        NOT NULL,
    second_id    uuid        NOT NULL,
    hackathon_id uuid        NOT NULL,
    status       varchar(12) NOT NULL,
    note         text        NOT NULL,
    reviewed_by  uuid        NOT NULL,
    reviewed_at  timestamptz NOT NULL,
    CONSTRAINT pk_similarity_reviews PRIMARY KEY (first_id, second_id),
    CONSTRAINT ck_similarity_reviews_ordered CHECK (first_id < second_id),
    CONSTRAINT ck_similarity_reviews_status CHECK (status IN ('open', 'no_concern', 'follow_up')),
    CONSTRAINT fk_similarity_reviews_first_id FOREIGN KEY (first_id) REFERENCES submissions (id),
    CONSTRAINT fk_similarity_reviews_second_id FOREIGN KEY (second_id) REFERENCES submissions (id),
    CONSTRAINT fk_similarity_reviews_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id),
    CONSTRAINT fk_similarity_reviews_reviewed_by FOREIGN KEY (reviewed_by) REFERENCES users (id)
);
CREATE INDEX ix_similarity_reviews_hackathon_id ON similarity_reviews (hackathon_id);


-- 1. The content of an archive has the same protection as the text of a document.
CREATE FUNCTION protect_archive_content() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    project_status submission_status;
    released boolean;
    active boolean;
BEGIN
    SELECT s.status, h.results_released_at IS NOT NULL, f.is_active INTO project_status, released, active
    FROM submission_files f JOIN submissions s ON s.id = f.submission_id JOIN hackathons h ON h.id = s.hackathon_id
    WHERE f.id = CASE WHEN TG_OP = 'DELETE' THEN OLD.file_id ELSE NEW.file_id END;
    IF TG_OP = 'INSERT' AND project_status = 'draft' THEN
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' AND (released OR NOT active) THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'the evidence of a submitted project cannot be changed' USING ERRCODE = 'restrict_violation';
END;
$$;
CREATE TRIGGER trg_archive_contents_protected BEFORE INSERT OR UPDATE OR DELETE ON archive_contents
    FOR EACH ROW EXECUTE FUNCTION protect_archive_content();
CREATE TRIGGER trg_archive_contents_no_truncate BEFORE TRUNCATE ON archive_contents
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('the evidence of a submitted project cannot be changed');


-- 2. An evidence package is written together with its job. After that it can only be emptied, once, after the results.
CREATE FUNCTION protect_evidence_package() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.purged_at IS NULL AND EXISTS (
            SELECT 1 FROM evaluation_jobs j
            WHERE j.id = NEW.job_id AND j.submission_id = NEW.submission_id AND j.status = 'queued'
        ) THEN
            RETURN NEW;
        END IF;
    ELSIF TG_OP = 'UPDATE' THEN
        IF OLD.purged_at IS NULL AND NEW.purged_at IS NOT NULL AND NEW.markdown = '' AND NEW.manifest = '[]'::jsonb
            AND to_jsonb(NEW) - 'markdown' - 'manifest' - 'purged_at' = to_jsonb(OLD) - 'markdown' - 'manifest' - 'purged_at'
            AND EXISTS (
                SELECT 1 FROM submissions s JOIN hackathons h ON h.id = s.hackathon_id
                WHERE s.id = OLD.submission_id AND h.results_released_at IS NOT NULL
            )
        THEN
            RETURN NEW;
        END IF;
    END IF;
    RAISE EXCEPTION 'an evidence package cannot be changed' USING ERRCODE = 'restrict_violation';
END;
$$;
CREATE TRIGGER trg_evidence_packages_protected BEFORE INSERT OR UPDATE OR DELETE ON evidence_packages
    FOR EACH ROW EXECUTE FUNCTION protect_evidence_package();
CREATE TRIGGER trg_evidence_packages_no_truncate BEFORE TRUNCATE ON evidence_packages
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('an evidence package cannot be changed');

REVOKE ALL ON FUNCTION protect_archive_content() FROM PUBLIC;
REVOKE ALL ON FUNCTION protect_evidence_package() FROM PUBLIC;


-- 3. Rights. The worker reads the evidence and never the similarity check.
ALTER TABLE archive_contents ENABLE ROW LEVEL SECURITY;
ALTER TABLE evidence_packages ENABLE ROW LEVEL SECURITY;
ALTER TABLE starter_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE similarity_reviews ENABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, DELETE ON archive_contents, starter_projects, similarity_reviews TO dual_lens_app;
GRANT SELECT, INSERT ON evidence_packages TO dual_lens_app;
GRANT UPDATE (markdown, manifest, purged_at) ON evidence_packages TO dual_lens_app;
GRANT UPDATE (status, note, reviewed_by, reviewed_at) ON similarity_reviews TO dual_lens_app;
GRANT SELECT ON archive_contents, evidence_packages TO dual_lens_worker;

CREATE POLICY dual_lens_app_access ON archive_contents TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY dual_lens_app_access ON evidence_packages TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY dual_lens_app_access ON starter_projects TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY dual_lens_app_access ON similarity_reviews TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY dual_lens_worker_access ON archive_contents TO dual_lens_worker USING (true) WITH CHECK (true);
CREATE POLICY dual_lens_worker_access ON evidence_packages TO dual_lens_worker USING (true) WITH CHECK (true);
