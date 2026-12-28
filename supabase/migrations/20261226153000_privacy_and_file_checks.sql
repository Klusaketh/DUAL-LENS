-- Who agreed to the privacy notice when a project was handed in.
CREATE TABLE submission_consents (
    id uuid CONSTRAINT pk_submission_consents PRIMARY KEY,
    submission_id uuid NOT NULL CONSTRAINT fk_submission_consents_submission_id REFERENCES submissions(id),
    user_id uuid NOT NULL CONSTRAINT fk_submission_consents_user_id REFERENCES users(id),
    notice_version varchar(20) NOT NULL,
    created_at timestamptz NOT NULL
);
CREATE INDEX ix_submission_consents_submission_id ON submission_consents (submission_id);
ALTER TABLE submission_consents ENABLE ROW LEVEL SECURITY;

-- Result of the virus check, and the time when the retention job deleted the document.
ALTER TABLE submission_files ADD COLUMN malware_scan varchar(10) NOT NULL DEFAULT 'skipped';
ALTER TABLE submission_files ADD CONSTRAINT ck_submission_files_malware_scan
    CHECK (malware_scan IN ('skipped', 'clean'));
ALTER TABLE submission_files ADD COLUMN purged_at timestamptz;
