-- Logins that the server knows. A token without an open row here is refused,
-- so logging out, blocking and deleting an account work immediately.
CREATE TABLE user_sessions (
    id          uuid        CONSTRAINT pk_user_sessions PRIMARY KEY,
    user_id     uuid        NOT NULL CONSTRAINT fk_user_sessions_user_id REFERENCES users (id),
    ended_at    timestamptz,
    created_at  timestamptz NOT NULL
);
CREATE INDEX ix_user_sessions_user_id ON user_sessions (user_id);
ALTER TABLE user_sessions ENABLE ROW LEVEL SECURITY;

-- What was removed before the package was frozen: numbers by kind, never a removed value.
ALTER TABLE evaluation_jobs ADD COLUMN redaction_summary jsonb NOT NULL DEFAULT '{}';

-- Older entries stay empty and keep their hash.
ALTER TABLE audit_logs
    ADD COLUMN outcome varchar(10),
    ADD COLUMN request_id varchar(36),
    ADD CONSTRAINT ck_audit_logs_outcome CHECK (outcome IN ('success', 'refused', 'failed'));
CREATE INDEX ix_audit_logs_request_id ON audit_logs (request_id);
