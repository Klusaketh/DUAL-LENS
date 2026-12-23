-- Dual Lens migration 0003: rubrics, criteria and the rules that keep an
-- approved rubric unchanged.

CREATE TABLE rubrics (
    id               uuid          NOT NULL DEFAULT gen_random_uuid(),
    hackathon_id     uuid          NOT NULL,
    version          integer       NOT NULL,
    title            varchar(200)  NOT NULL,
    total_max_score  numeric(6, 2) NOT NULL,
    status           rubric_status NOT NULL DEFAULT 'draft',
    content_hash     varchar(64),
    approved_by      uuid,
    approved_at      timestamptz,
    created_at       timestamptz   NOT NULL DEFAULT now(),
    updated_at       timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_rubrics PRIMARY KEY (id),
    CONSTRAINT uq_rubrics_hackathon_id_version UNIQUE (hackathon_id, version),
    CONSTRAINT ck_rubrics_version_positive CHECK (version >= 1),
    CONSTRAINT ck_rubrics_total_is_100 CHECK (total_max_score = 100),
    CONSTRAINT ck_rubrics_approval_complete CHECK (
        status <> 'approved'
        OR (approved_by IS NOT NULL AND approved_at IS NOT NULL AND content_hash IS NOT NULL)
    ),
    CONSTRAINT fk_rubrics_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id),
    CONSTRAINT fk_rubrics_approved_by FOREIGN KEY (approved_by) REFERENCES users (id)
);

CREATE TABLE rubric_criteria (
    id                   uuid          NOT NULL DEFAULT gen_random_uuid(),
    rubric_id            uuid          NOT NULL,
    criterion_key        varchar(50)   NOT NULL,
    name                 varchar(120)  NOT NULL,
    description          text          NOT NULL,
    max_score            numeric(6, 2) NOT NULL,
    evaluation_guidance  text          NOT NULL,
    scoring_bands        jsonb,
    display_order        integer       NOT NULL,
    created_at           timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_rubric_criteria PRIMARY KEY (id),
    CONSTRAINT uq_rubric_criteria_rubric_id_criterion_key UNIQUE (rubric_id, criterion_key),
    CONSTRAINT ck_rubric_criteria_max_score_positive CHECK (max_score > 0),
    -- Maximum marks come in steps of 0.5.
    CONSTRAINT ck_rubric_criteria_max_score_half_steps CHECK (max_score * 2 = trunc(max_score * 2)),
    CONSTRAINT fk_rubric_criteria_rubric_id FOREIGN KEY (rubric_id) REFERENCES rubrics (id) ON DELETE CASCADE
);

-- Hackathons and rubrics point at each other, so this foreign key comes last.
ALTER TABLE hackathons
    ADD CONSTRAINT fk_hackathons_active_rubric_id FOREIGN KEY (active_rubric_id) REFERENCES rubrics (id);


CREATE TRIGGER trg_rubrics_updated_at BEFORE UPDATE ON rubrics
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- An approved rubric may only move to "archived", with identical content.
-- A draft can be changed freely.
CREATE TRIGGER trg_rubrics_immutable BEFORE UPDATE ON rubrics
    FOR EACH ROW
    WHEN (OLD.status <> 'draft' AND NOT (
        OLD.status = 'approved' AND NEW.status = 'archived'
        AND NEW.title = OLD.title
        AND NEW.version = OLD.version
        AND NEW.hackathon_id = OLD.hackathon_id
        AND NEW.total_max_score = OLD.total_max_score
        AND NEW.content_hash IS NOT DISTINCT FROM OLD.content_hash
        AND NEW.approved_by IS NOT DISTINCT FROM OLD.approved_by
        AND NEW.approved_at IS NOT DISTINCT FROM OLD.approved_at
    ))
    EXECUTE FUNCTION refuse_change('approved rubrics are immutable');

CREATE TRIGGER trg_rubrics_no_delete BEFORE DELETE ON rubrics
    FOR EACH ROW
    WHEN (OLD.status <> 'draft')
    EXECUTE FUNCTION refuse_change('approved rubrics are immutable');


-- The maximum marks of the criteria must add up to the rubric total when it is
-- approved. The backend checks this too; the database repeats the check.
CREATE FUNCTION check_rubric_total_on_approval() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF (SELECT coalesce(sum(max_score), 0) FROM rubric_criteria WHERE rubric_id = NEW.id)
            <> NEW.total_max_score THEN
        RAISE EXCEPTION 'criteria do not add up to the rubric total' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_rubrics_total_on_approval BEFORE UPDATE ON rubrics
    FOR EACH ROW
    WHEN (OLD.status = 'draft' AND NEW.status = 'approved')
    EXECUTE FUNCTION check_rubric_total_on_approval();


-- Criteria of a rubric that is no longer a draft cannot be added, changed or removed.
-- When the parent row is gone (a draft rubric being deleted), the change is allowed.
CREATE FUNCTION refuse_criteria_change_after_approval() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    -- An UPDATE is checked against both the old and the new rubric.
    IF EXISTS (
        SELECT 1 FROM rubrics
        WHERE status <> 'draft'
          AND id IN (
              CASE WHEN TG_OP <> 'INSERT' THEN OLD.rubric_id END,
              CASE WHEN TG_OP <> 'DELETE' THEN NEW.rubric_id END
          )
    ) THEN
        RAISE EXCEPTION 'approved rubrics are immutable' USING ERRCODE = 'restrict_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_rubric_criteria_immutable BEFORE INSERT OR UPDATE OR DELETE ON rubric_criteria
    FOR EACH ROW EXECUTE FUNCTION refuse_criteria_change_after_approval();
