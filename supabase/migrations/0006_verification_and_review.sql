-- Dual Lens migration 0006: verification results, human reviews and final results.
-- Human decisions never overwrite AI results, and a final result is never changed.

-- The decision of the deterministic verification engine.
CREATE TABLE verification_results (
    id                     uuid                  NOT NULL DEFAULT gen_random_uuid(),
    job_id                 uuid                  NOT NULL,
    submission_id          uuid                  NOT NULL,
    evaluation_a_id        uuid,
    evaluation_b_id        uuid,
    total_a                numeric(6, 2),
    total_b                numeric(6, 2),
    difference             numeric(6, 2),
    threshold              numeric(6, 2)         NOT NULL,
    decision               verification_decision NOT NULL,
    reasons                jsonb                 NOT NULL,
    criterion_differences  jsonb                 NOT NULL,
    engine_version         varchar(20)           NOT NULL,
    created_at             timestamptz           NOT NULL DEFAULT now(),
    CONSTRAINT pk_verification_results PRIMARY KEY (id),
    CONSTRAINT uq_verification_results_job_id UNIQUE (job_id),
    -- The database itself refuses an impossible "eligible" row. Inclusive: difference <= threshold.
    CONSTRAINT ck_verification_results_eligible_is_possible CHECK (
        decision <> 'auto_finalize_eligible'
        OR (total_a IS NOT NULL AND total_b IS NOT NULL AND difference IS NOT NULL
            AND difference <= threshold)
    ),
    CONSTRAINT fk_verification_results_job_id FOREIGN KEY (job_id) REFERENCES evaluation_jobs (id),
    CONSTRAINT fk_verification_results_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id),
    CONSTRAINT fk_verification_results_evaluation_a_id FOREIGN KEY (evaluation_a_id) REFERENCES evaluations (id),
    CONSTRAINT fk_verification_results_evaluation_b_id FOREIGN KEY (evaluation_b_id) REFERENCES evaluations (id)
);
CREATE INDEX ix_verification_results_submission_id ON verification_results (submission_id);

CREATE TABLE manual_reviews (
    id                      uuid          NOT NULL DEFAULT gen_random_uuid(),
    submission_id           uuid          NOT NULL,
    -- NULL when the organizer sent a submission without usable text to a human (OD-12).
    verification_result_id  uuid,
    status                  review_status NOT NULL DEFAULT 'pending',
    reviewer_id             uuid,
    final_score             numeric(7, 3),
    justification           text,
    idempotency_key         varchar(100),
    finalized_at            timestamptz,
    created_at              timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_manual_reviews PRIMARY KEY (id),
    CONSTRAINT uq_manual_reviews_verification_result_id UNIQUE (verification_result_id),
    CONSTRAINT uq_manual_reviews_idempotency_key UNIQUE (idempotency_key),
    -- A finalized review always has a reviewer, a score and a real justification.
    CONSTRAINT ck_manual_reviews_finalized_is_complete CHECK (
        status <> 'finalized'
        OR (reviewer_id IS NOT NULL AND final_score IS NOT NULL AND finalized_at IS NOT NULL
            AND justification IS NOT NULL AND length(trim(justification)) >= 30)
    ),
    CONSTRAINT fk_manual_reviews_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id),
    CONSTRAINT fk_manual_reviews_verification_result_id
        FOREIGN KEY (verification_result_id) REFERENCES verification_results (id),
    CONSTRAINT fk_manual_reviews_reviewer_id FOREIGN KEY (reviewer_id) REFERENCES users (id)
);
-- At most one open review per submission.
CREATE UNIQUE INDEX uq_manual_reviews_one_pending ON manual_reviews (submission_id)
    WHERE status = 'pending';

CREATE TABLE manual_review_scores (
    id                uuid          NOT NULL DEFAULT gen_random_uuid(),
    manual_review_id  uuid          NOT NULL,
    criterion_id      uuid          NOT NULL,
    score             numeric(6, 2) NOT NULL,
    created_at        timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_manual_review_scores PRIMARY KEY (id),
    CONSTRAINT uq_manual_review_scores_manual_review_id_criterion_id UNIQUE (manual_review_id, criterion_id),
    CONSTRAINT ck_manual_review_scores_score_not_negative CHECK (score >= 0),
    CONSTRAINT fk_manual_review_scores_manual_review_id
        FOREIGN KEY (manual_review_id) REFERENCES manual_reviews (id),
    CONSTRAINT fk_manual_review_scores_criterion_id FOREIGN KEY (criterion_id) REFERENCES rubric_criteria (id)
);

-- Exactly one per submission, and never changed (OD-24).
CREATE TABLE final_results (
    id                      uuid          NOT NULL DEFAULT gen_random_uuid(),
    submission_id           uuid          NOT NULL,
    source                  final_source  NOT NULL,
    final_score             numeric(7, 3) NOT NULL,
    aggregation_method      varchar(50)   NOT NULL,
    verification_result_id  uuid,
    manual_review_id        uuid,
    finalized_by            uuid,         -- NULL for automatic results (actor "system" in the audit log)
    finalized_at            timestamptz   NOT NULL,
    created_at              timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_final_results PRIMARY KEY (id),
    CONSTRAINT uq_final_results_submission_id UNIQUE (submission_id),
    CONSTRAINT ck_final_results_score_0_to_100 CHECK (final_score >= 0 AND final_score <= 100),
    CONSTRAINT ck_final_results_source_matches_links CHECK (
        (source = 'manual' AND manual_review_id IS NOT NULL)
        OR (source = 'auto' AND manual_review_id IS NULL AND verification_result_id IS NOT NULL)
    ),
    CONSTRAINT fk_final_results_submission_id FOREIGN KEY (submission_id) REFERENCES submissions (id),
    CONSTRAINT fk_final_results_verification_result_id
        FOREIGN KEY (verification_result_id) REFERENCES verification_results (id),
    CONSTRAINT fk_final_results_manual_review_id FOREIGN KEY (manual_review_id) REFERENCES manual_reviews (id),
    CONSTRAINT fk_final_results_finalized_by FOREIGN KEY (finalized_by) REFERENCES users (id)
);


-- Append-only tables: rows can be added, never changed or removed.
CREATE TRIGGER trg_verification_results_no_update BEFORE UPDATE ON verification_results
    FOR EACH ROW EXECUTE FUNCTION refuse_change('verification_results is append-only');
CREATE TRIGGER trg_verification_results_no_delete BEFORE DELETE ON verification_results
    FOR EACH ROW EXECUTE FUNCTION refuse_change('verification_results is append-only');
CREATE TRIGGER trg_verification_results_no_truncate BEFORE TRUNCATE ON verification_results
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('verification_results is append-only');

CREATE TRIGGER trg_manual_review_scores_no_update BEFORE UPDATE ON manual_review_scores
    FOR EACH ROW EXECUTE FUNCTION refuse_change('manual_review_scores is append-only');
CREATE TRIGGER trg_manual_review_scores_no_delete BEFORE DELETE ON manual_review_scores
    FOR EACH ROW EXECUTE FUNCTION refuse_change('manual_review_scores is append-only');
CREATE TRIGGER trg_manual_review_scores_no_truncate BEFORE TRUNCATE ON manual_review_scores
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('manual_review_scores is append-only');

CREATE TRIGGER trg_final_results_no_update BEFORE UPDATE ON final_results
    FOR EACH ROW EXECUTE FUNCTION refuse_change('final_results is append-only');
CREATE TRIGGER trg_final_results_no_delete BEFORE DELETE ON final_results
    FOR EACH ROW EXECUTE FUNCTION refuse_change('final_results is append-only');
CREATE TRIGGER trg_final_results_no_truncate BEFORE TRUNCATE ON final_results
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('final_results is append-only');

-- A review can be changed while pending; a finalized review never again.
CREATE TRIGGER trg_manual_reviews_frozen BEFORE UPDATE ON manual_reviews
    FOR EACH ROW
    WHEN (OLD.status = 'finalized')
    EXECUTE FUNCTION refuse_change('finalized reviews cannot be changed');
CREATE TRIGGER trg_manual_reviews_no_delete BEFORE DELETE ON manual_reviews
    FOR EACH ROW EXECUTE FUNCTION refuse_change('reviews cannot be deleted');
CREATE TRIGGER trg_manual_reviews_no_truncate BEFORE TRUNCATE ON manual_reviews
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('reviews cannot be deleted');


-- A human score can never be above the criterion's maximum.
CREATE FUNCTION check_manual_review_score_max() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF NEW.score > (SELECT max_score FROM rubric_criteria WHERE id = NEW.criterion_id) THEN
        RAISE EXCEPTION 'score is above the maximum' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_manual_review_scores_max BEFORE INSERT ON manual_review_scores
    FOR EACH ROW EXECUTE FUNCTION check_manual_review_score_max();
