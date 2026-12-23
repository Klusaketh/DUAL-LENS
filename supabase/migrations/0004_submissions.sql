-- Dual Lens migration 0004: submissions, uploaded files and the text extracted from them.

CREATE TABLE submissions (
    id                   uuid              NOT NULL DEFAULT gen_random_uuid(),
    hackathon_id         uuid              NOT NULL,
    team_id              uuid              NOT NULL,
    rubric_id            uuid,
    project_title        varchar(200)      NOT NULL,
    project_description  text              NOT NULL,
    github_url           varchar(500),
    demo_url             varchar(500),
    additional_info      text,
    -- Changed only through backend/app/services/state_machine.py.
    status               submission_status NOT NULL DEFAULT 'draft',
    submitted_by         uuid,
    submitted_at         timestamptz,
    created_at           timestamptz       NOT NULL DEFAULT now(),
    updated_at           timestamptz       NOT NULL DEFAULT now(),
    CONSTRAINT pk_submissions PRIMARY KEY (id),
    CONSTRAINT uq_submissions_hackathon_id_team_id UNIQUE (hackathon_id, team_id),
    CONSTRAINT ck_submissions_github_https CHECK (github_url IS NULL OR github_url LIKE 'https://%'),
    CONSTRAINT ck_submissions_demo_https CHECK (demo_url IS NULL OR demo_url LIKE 'https://%'),
    CONSTRAINT fk_submissions_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id),
    CONSTRAINT fk_submissions_team_id FOREIGN KEY (team_id) REFERENCES teams (id),
    CONSTRAINT fk_submissions_rubric_id FOREIGN KEY (rubric_id) REFERENCES rubrics (id),
    CONSTRAINT fk_submissions_submitted_by FOREIGN KEY (submitted_by) REFERENCES users (id)
);
CREATE INDEX ix_submissions_hackathon_status ON submissions (hackathon_id, status);

CREATE TRIGGER trg_submissions_updated_at BEFORE UPDATE ON submissions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE submission_files (
    id                  uuid              NOT NULL DEFAULT gen_random_uuid(),
    submission_id       uuid              NOT NULL,
    storage_path        varchar(300)      NOT NULL,
    original_filename   varchar(200)      NOT NULL,
    detected_mime_type  varchar(120)      NOT NULL,
    size_bytes          integer           NOT NULL,
    sha256              varchar(64)       NOT NULL,
    extraction_status   extraction_status NOT NULL DEFAULT 'pending',
    extraction_error    text,
    page_count          integer,
    uploaded_by         uuid              NOT NULL,
    is_active           boolean           NOT NULL DEFAULT true,
    created_at          timestamptz       NOT NULL DEFAULT now(),
    CONSTRAINT pk_submission_files PRIMARY KEY (id),
    CONSTRAINT uq_submission_files_storage_path UNIQUE (storage_path),
    CONSTRAINT ck_submission_files_max_15_mb CHECK (size_bytes <= 15728640),
    CONSTRAINT ck_submission_files_sha256_length CHECK (length(sha256) = 64),
    CONSTRAINT fk_submission_files_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id),
    CONSTRAINT fk_submission_files_uploaded_by FOREIGN KEY (uploaded_by) REFERENCES users (id)
);
CREATE INDEX ix_submission_files_submission_id ON submission_files (submission_id);

-- One page, slide, paragraph block or speaker-notes block of an uploaded file.
CREATE TABLE document_segments (
    id              uuid        NOT NULL DEFAULT gen_random_uuid(),
    file_id         uuid        NOT NULL,
    segment_type    varchar(10) NOT NULL,
    segment_number  integer     NOT NULL,
    position        integer     NOT NULL,  -- reading order inside the file
    content         text        NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_document_segments PRIMARY KEY (id),
    CONSTRAINT uq_document_segments_file_id_segment_type_segment_number
        UNIQUE (file_id, segment_type, segment_number),
    CONSTRAINT ck_document_segments_segment_type CHECK (segment_type IN ('page', 'slide', 'paragraph', 'notes')),
    CONSTRAINT ck_document_segments_segment_number_positive CHECK (segment_number >= 1),
    CONSTRAINT fk_document_segments_file_id FOREIGN KEY (file_id) REFERENCES submission_files (id)
);
CREATE INDEX ix_document_segments_file_id ON document_segments (file_id);
