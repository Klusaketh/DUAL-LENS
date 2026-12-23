CREATE TABLE appeals (
    submission_id uuid CONSTRAINT pk_appeals PRIMARY KEY
        CONSTRAINT fk_appeals_submission_id REFERENCES submissions(id),
    reason text NOT NULL,
    response text,
    created_at timestamptz NOT NULL
);
ALTER TABLE appeals ENABLE ROW LEVEL SECURITY;
