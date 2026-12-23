CREATE TABLE certificates (
    id uuid CONSTRAINT pk_certificates PRIMARY KEY,
    submission_id uuid NOT NULL CONSTRAINT fk_certificates_submission_id REFERENCES submissions(id),
    user_id uuid NOT NULL CONSTRAINT fk_certificates_user_id REFERENCES users(id),
    recipient varchar(120) NOT NULL,
    event varchar(200) NOT NULL,
    organization varchar(120),
    created_at timestamptz NOT NULL,
    CONSTRAINT uq_certificates_submission_id_user_id UNIQUE (submission_id, user_id)
);
ALTER TABLE certificates ENABLE ROW LEVEL SECURITY;
