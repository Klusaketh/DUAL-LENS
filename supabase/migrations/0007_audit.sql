-- Dual Lens migration 0007: the audit log.
--
-- Append-only. Each row stores the hash of the row before it; the backend
-- calculates the hash (backend/app/services/audit_service.py) and takes an
-- advisory lock so two requests never get the same sequence number.

CREATE TABLE audit_logs (
    id            uuid        NOT NULL DEFAULT gen_random_uuid(),
    sequence_no   bigint      NOT NULL,
    actor_id      uuid,                  -- NULL for system actions
    actor_type    varchar(10) NOT NULL,
    action        varchar(60) NOT NULL,
    entity_type   varchar(40) NOT NULL,
    entity_id     uuid        NOT NULL,
    hackathon_id  uuid,
    details       jsonb       NOT NULL DEFAULT '{}',  -- never keys, tokens or full documents
    prev_hash     varchar(64),
    record_hash   varchar(64) NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_audit_logs PRIMARY KEY (id),
    CONSTRAINT uq_audit_logs_sequence_no UNIQUE (sequence_no),
    CONSTRAINT ck_audit_logs_actor_type CHECK (actor_type IN ('user', 'system')),
    CONSTRAINT fk_audit_logs_actor_id FOREIGN KEY (actor_id) REFERENCES users (id),
    CONSTRAINT fk_audit_logs_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id)
);
CREATE INDEX ix_audit_logs_entity ON audit_logs (entity_type, entity_id);
CREATE INDEX ix_audit_logs_hackathon_created ON audit_logs (hackathon_id, created_at);

CREATE TRIGGER trg_audit_logs_no_update BEFORE UPDATE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION refuse_change('audit_logs is append-only');
CREATE TRIGGER trg_audit_logs_no_delete BEFORE DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION refuse_change('audit_logs is append-only');
CREATE TRIGGER trg_audit_logs_no_truncate BEFORE TRUNCATE ON audit_logs
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change('audit_logs is append-only');
