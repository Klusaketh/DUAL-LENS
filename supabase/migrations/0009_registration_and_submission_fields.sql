-- Dual Lens migration 0009 (Phase 2, slices 2.3 and 2.5).
--
-- 2.3: a registration deadline. Teams are formed until then; submissions are
--      possible until the submission deadline. Empty means "same as the
--      submission deadline", so existing hackathons keep working.
-- 2.5: three more fields on a submission, and a category for each file.

ALTER TABLE hackathons
    ADD COLUMN registration_deadline timestamptz,
    ADD CONSTRAINT ck_hackathons_registration_before_submission
        CHECK (registration_deadline IS NULL OR registration_deadline <= submission_deadline);

ALTER TABLE submissions
    ADD COLUMN problem_statement text,
    ADD COLUMN proposed_solution text,
    ADD COLUMN tech_stack varchar(500);

ALTER TABLE submission_files
    ADD COLUMN category varchar(20) NOT NULL DEFAULT 'supporting',
    ADD CONSTRAINT ck_submission_files_category
        CHECK (category IN ('presentation', 'documentation', 'supporting'));
