CREATE TABLE repository_snapshots (
    submission_id uuid CONSTRAINT pk_repository_snapshots PRIMARY KEY
      CONSTRAINT fk_repository_snapshots_submission_id REFERENCES submissions(id),
    revision varchar(40),
    sources jsonb NOT NULL,
    demo_reachable boolean,
    created_at timestamptz NOT NULL
);
ALTER TABLE repository_snapshots ENABLE ROW LEVEL SECURITY;
