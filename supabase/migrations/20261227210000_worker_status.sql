-- The last sign of life of the evaluation worker, so that a worker that stopped or hangs is noticed.
-- One row, overwritten again and again. It holds no decision, so it is not part of the audit log.
CREATE TABLE worker_status (
    name          varchar(40) NOT NULL,
    started_at    timestamptz NOT NULL,
    last_seen_at  timestamptz NOT NULL,
    busy_since    timestamptz,
    stopped_at    timestamptz,
    jobs_finished integer     NOT NULL DEFAULT 0,
    CONSTRAINT pk_worker_status PRIMARY KEY (name)
);
ALTER TABLE worker_status ENABLE ROW LEVEL SECURITY;

GRANT SELECT ON worker_status TO dual_lens_app, dual_lens_worker;
GRANT INSERT ON worker_status TO dual_lens_worker;
GRANT UPDATE (started_at, last_seen_at, busy_since, stopped_at, jobs_finished) ON worker_status TO dual_lens_worker;
CREATE POLICY dual_lens_app_access ON worker_status TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY dual_lens_worker_access ON worker_status TO dual_lens_worker USING (true) WITH CHECK (true);
