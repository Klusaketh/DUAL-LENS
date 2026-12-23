-- Dual Lens migration 0005: evaluation jobs, the two AI evaluations, criterion
-- scores and evidence quotes. Finished AI results can never be changed.

CREATE TABLE evaluation_jobs (
    id                  uuid        NOT NULL DEFAULT gen_random_uuid(),
    submission_id       uuid        NOT NULL,
    attempt_number      integer     NOT NULL,
    rubric_id           uuid        NOT NULL,
    prompt_version      varchar(50) NOT NULL,
    input_package_hash  varchar(64) NOT NULL,  -- the one frozen package both models receive
    input_truncated     boolean     NOT NULL DEFAULT false,
    injection_findings  jsonb       NOT NULL DEFAULT '[]',
    status              job_status  NOT NULL DEFAULT 'queued',
    idempotency_key     varchar(100) NOT NULL,
    triggered_by        uuid        NOT NULL,
    started_at          timestamptz,
    completed_at        timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_evaluation_jobs PRIMARY KEY (id),
    CONSTRAINT uq_evaluation_jobs_submission_id_attempt_number UNIQUE (submission_id, attempt_number),
    CONSTRAINT uq_evaluation_jobs_idempotency_key UNIQUE (idempotency_key),
    CONSTRAINT fk_evaluation_jobs_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id),
    CONSTRAINT fk_evaluation_jobs_rubric_id FOREIGN KEY (rubric_id) REFERENCES rubrics (id),
    CONSTRAINT fk_evaluation_jobs_triggered_by FOREIGN KEY (triggered_by) REFERENCES users (id)
);
-- Only one queued or running job per submission.
CREATE UNIQUE INDEX uq_evaluation_jobs_one_active ON evaluation_jobs (submission_id)
    WHERE status IN ('queued', 'running');

-- The result of one AI provider for one job.
CREATE TABLE evaluations (
    id                  uuid              NOT NULL DEFAULT gen_random_uuid(),
    job_id              uuid              NOT NULL,
    submission_id       uuid              NOT NULL,
    provider            ai_provider       NOT NULL,  -- set by the backend, never by the model
    model_id            varchar(120)      NOT NULL,
    prompt_version      varchar(50)       NOT NULL,
    rubric_id           uuid              NOT NULL,
    input_package_hash  varchar(64)       NOT NULL,
    status              evaluation_status NOT NULL DEFAULT 'pending',
    raw_response        jsonb,
    reported_total      numeric(6, 2),    -- what the model said (never trusted)
    calculated_total    numeric(6, 2),    -- what the backend calculated
    strengths           jsonb             NOT NULL DEFAULT '[]',
    weaknesses          jsonb             NOT NULL DEFAULT '[]',
    recommendations     jsonb             NOT NULL DEFAULT '[]',
    limitations         jsonb             NOT NULL DEFAULT '[]',
    validation_errors   jsonb             NOT NULL DEFAULT '[]',
    error_code          varchar(50),
    error_message       text,
    retry_count         integer           NOT NULL DEFAULT 0,
    input_tokens        integer,
    output_tokens       integer,
    latency_ms          integer,
    started_at          timestamptz,
    completed_at        timestamptz,
    created_at          timestamptz       NOT NULL DEFAULT now(),
    CONSTRAINT pk_evaluations PRIMARY KEY (id),
    CONSTRAINT uq_evaluations_job_id_provider UNIQUE (job_id, provider),
    CONSTRAINT ck_evaluations_valid_has_total CHECK (status <> 'valid' OR calculated_total IS NOT NULL),
    CONSTRAINT fk_evaluations_job_id FOREIGN KEY (job_id) REFERENCES evaluation_jobs (id),
    CONSTRAINT fk_evaluations_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id),
    CONSTRAINT fk_evaluations_rubric_id FOREIGN KEY (rubric_id) REFERENCES rubrics (id)
);
CREATE INDEX ix_evaluations_submission_id ON evaluations (submission_id);

CREATE TABLE criterion_scores (
    id             uuid          NOT NULL DEFAULT gen_random_uuid(),
    evaluation_id  uuid          NOT NULL,
    criterion_id   uuid          NOT NULL,
    score          numeric(6, 2) NOT NULL,
    max_score      numeric(6, 2) NOT NULL,
    feedback       text          NOT NULL,
    created_at     timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_criterion_scores PRIMARY KEY (id),
    CONSTRAINT uq_criterion_scores_evaluation_id_criterion_id UNIQUE (evaluation_id, criterion_id),
    CONSTRAINT ck_criterion_scores_score_in_range CHECK (score >= 0 AND score <= max_score),
    CONSTRAINT fk_criterion_scores_evaluation_id FOREIGN KEY (evaluation_id) REFERENCES evaluations (id),
    CONSTRAINT fk_criterion_scores_criterion_id FOREIGN KEY (criterion_id) REFERENCES rubric_criteria (id)
);

CREATE TABLE evidence_references (
    id                   uuid          NOT NULL DEFAULT gen_random_uuid(),
    criterion_score_id   uuid          NOT NULL,
    position             integer       NOT NULL,
    claimed_source_file  text          NOT NULL,
    file_id              uuid,
    location_number      integer,
    excerpt              text          NOT NULL,
    is_verified          boolean       NOT NULL,
    match_ratio          numeric(5, 2),
    matched_segment_id   uuid,
    created_at           timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_evidence_references PRIMARY KEY (id),
    CONSTRAINT fk_evidence_references_criterion_score_id
        FOREIGN KEY (criterion_score_id) REFERENCES criterion_scores (id),
    CONSTRAINT fk_evidence_references_file_id FOREIGN KEY (file_id) REFERENCES submission_files (id),
    CONSTRAINT fk_evidence_references_matched_segment_id
        FOREIGN KEY (matched_segment_id) REFERENCES document_segments (id)
);
CREATE INDEX ix_evidence_references_criterion_score_id ON evidence_references (criterion_score_id);


-- AI results are frozen as soon as the evaluation has finished.
CREATE TRIGGER trg_evaluations_frozen BEFORE UPDATE ON evaluations
    FOR EACH ROW
    WHEN (OLD.status IN ('valid', 'validation_failed', 'failed'))
    EXECUTE FUNCTION refuse_change('finished evaluations cannot be changed');

CREATE TRIGGER trg_evaluations_no_delete BEFORE DELETE ON evaluations
    FOR EACH ROW EXECUTE FUNCTION refuse_change('evaluations cannot be deleted');

-- Scores and evidence are written once and never changed or removed.
CREATE TRIGGER trg_criterion_scores_no_update BEFORE UPDATE ON criterion_scores
    FOR EACH ROW EXECUTE FUNCTION refuse_change('criterion_scores is append-only');
CREATE TRIGGER trg_criterion_scores_no_delete BEFORE DELETE ON criterion_scores
    FOR EACH ROW EXECUTE FUNCTION refuse_change('criterion_scores is append-only');

CREATE TRIGGER trg_evidence_references_no_update BEFORE UPDATE ON evidence_references
    FOR EACH ROW EXECUTE FUNCTION refuse_change('evidence_references is append-only');
CREATE TRIGGER trg_evidence_references_no_delete BEFORE DELETE ON evidence_references
    FOR EACH ROW EXECUTE FUNCTION refuse_change('evidence_references is append-only');

-- TRUNCATE skips row triggers, so it is refused separately.
CREATE TRIGGER trg_evaluations_no_truncate BEFORE TRUNCATE ON evaluations
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('evaluations cannot be deleted');
CREATE TRIGGER trg_criterion_scores_no_truncate BEFORE TRUNCATE ON criterion_scores
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('criterion_scores is append-only');
CREATE TRIGGER trg_evidence_references_no_truncate BEFORE TRUNCATE ON evidence_references
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('evidence_references is append-only');
