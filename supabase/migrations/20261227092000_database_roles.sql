-- Three separate roles instead of one owner for everything:
--
--   owner              runs these migrations, from the computer of the person who deploys
--   dual_lens_app      the API: no change of the schema, no deletion of results, no AI results
--   dual_lens_worker   the evaluation worker: AI results and automatic decisions only
--
-- Both new roles cannot log in yet. "python -m app.database.roles" gives them a password.
-- A new table in a later migration needs its own GRANT and POLICY for these roles. The test
-- tests/test_database_roles.py fails when they are missing.

-- 1. The public API of Supabase gets nothing, today and for every later table.
--    The roles do not exist on a plain PostgreSQL installation.
DO $$
DECLARE
    api_role text;
BEGIN
    FOREACH api_role IN ARRAY ARRAY['anon', 'authenticated', 'service_role']
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = api_role) THEN
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', api_role);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', api_role);
            EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I', api_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM %I', api_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM %I', api_role);
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM %I', api_role);
        END IF;
    END LOOP;
END;
$$;

-- 2. The two roles. They belong to the server, so another database may already have created them.
DO $$
DECLARE
    new_role text;
BEGIN
    FOREACH new_role IN ARRAY ARRAY['dual_lens_app', 'dual_lens_worker']
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = new_role) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN', new_role);
        END IF;
    END LOOP;
END;
$$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO dual_lens_app, dual_lens_worker;

-- 3. The API. UPDATE is given column by column. There is no right on prototype_credentials,
--    the table of the demo login.
GRANT SELECT ON schema_migrations, users, student_profiles, organizer_requests, workspaces, workspace_events,
    workspace_invitations, hackathons, hackathon_evaluators, teams, team_members, rubrics, rubric_criteria,
    submissions, submission_files, document_segments, repository_snapshots, submission_consents, appeals,
    certificates, evaluation_jobs, evaluations, criterion_scores, evidence_references, verification_results,
    manual_reviews, manual_review_scores, final_results, audit_logs, user_sessions TO dual_lens_app;
GRANT INSERT ON users, student_profiles, organizer_requests, workspaces, workspace_events, workspace_invitations,
    hackathons, hackathon_evaluators, teams, team_members, rubrics, rubric_criteria, submissions, submission_files,
    document_segments, repository_snapshots, submission_consents, appeals, certificates, evaluation_jobs,
    manual_reviews, manual_review_scores, final_results, audit_logs, user_sessions TO dual_lens_app;
GRANT DELETE ON student_profiles, organizer_requests, workspace_invitations, team_members, rubric_criteria,
    repository_snapshots, certificates TO dual_lens_app;
GRANT UPDATE (email, full_name, role, is_active, updated_at) ON users TO dual_lens_app;
GRANT UPDATE (organization) ON organizer_requests TO dual_lens_app;  -- needed to lock a row
GRANT UPDATE (email, accepted_by) ON workspace_invitations TO dual_lens_app;
GRANT UPDATE (title, description, problem_statement, submission_deadline, registration_deadline, status,
    active_rubric_id, results_released_at, updated_at) ON hackathons TO dual_lens_app;
GRANT UPDATE (title, total_max_score, status, content_hash, approved_by, approved_at, updated_at) ON rubrics TO dual_lens_app;
GRANT UPDATE (project_title, project_description, github_url, demo_url, additional_info, problem_statement,
    proposed_solution, tech_stack, rubric_id, status, submitted_by, submitted_at, updated_at) ON submissions TO dual_lens_app;
GRANT UPDATE (is_active, category, purged_at) ON submission_files TO dual_lens_app;
GRANT UPDATE (content) ON document_segments TO dual_lens_app;
GRANT UPDATE (response) ON appeals TO dual_lens_app;
GRANT UPDATE (status, reviewer_id, final_score, justification, idempotency_key, finalized_at) ON manual_reviews TO dual_lens_app;
GRANT UPDATE (ended_at) ON user_sessions TO dual_lens_app;

-- 4. The worker reads what it needs for one evaluation and writes only evaluation results.
GRANT SELECT ON schema_migrations, users, student_profiles, hackathons, teams, team_members, rubrics, rubric_criteria,
    submissions, submission_files, document_segments, repository_snapshots, evaluation_jobs, evaluations,
    criterion_scores, evidence_references, verification_results, manual_reviews, final_results, audit_logs TO dual_lens_worker;
GRANT INSERT ON evaluations, criterion_scores, evidence_references, verification_results, manual_reviews,
    final_results, audit_logs TO dual_lens_worker;
GRANT UPDATE (status, updated_at) ON submissions TO dual_lens_worker;
GRANT UPDATE (status, started_at, completed_at) ON evaluation_jobs TO dual_lens_worker;
GRANT UPDATE (status, raw_response, reported_total, calculated_total, strengths, weaknesses, recommendations,
    limitations, validation_errors, error_code, error_message, retry_count, input_tokens, output_tokens, latency_ms,
    started_at, completed_at) ON evaluations TO dual_lens_worker;

-- 5. Row Level Security stays on for every table. The policies open the rows for these two roles
--    only; the rights above still decide what they may do with a row.
DO $$
DECLARE
    item record;
BEGIN
    FOR item IN
        SELECT c.relname AS table_name, r.rolname AS role_name
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'public'
        CROSS JOIN pg_roles r
        WHERE c.relkind = 'r' AND r.rolname IN ('dual_lens_app', 'dual_lens_worker')
          AND has_any_column_privilege(r.oid, c.oid, 'SELECT')
    LOOP
        EXECUTE format('CREATE POLICY %I ON %I TO %I USING (true) WITH CHECK (true)',
                       item.role_name || '_access', item.table_name, item.role_name);
    END LOOP;
END;
$$;

-- Restrictive policies are an additional condition. Each program can write only its own kind of decision,
-- so the web server cannot invent an automatic result, and the worker cannot write in the name of a judge.
CREATE POLICY app_only_judge_results ON final_results AS RESTRICTIVE FOR INSERT TO dual_lens_app
    WITH CHECK (source = 'manual' OR pg_has_role(current_user, 'dual_lens_worker', 'MEMBER'));
CREATE POLICY worker_only_automatic_results ON final_results AS RESTRICTIVE FOR INSERT TO dual_lens_worker
    WITH CHECK (source = 'auto' OR pg_has_role(current_user, 'dual_lens_app', 'MEMBER'));
CREATE POLICY app_only_new_jobs ON evaluation_jobs AS RESTRICTIVE FOR INSERT TO dual_lens_app
    WITH CHECK (status = 'queued');
CREATE POLICY app_only_reviews_without_evaluation ON manual_reviews AS RESTRICTIVE FOR INSERT TO dual_lens_app
    WITH CHECK ((status = 'pending' AND verification_result_id IS NULL) OR pg_has_role(current_user, 'dual_lens_worker', 'MEMBER'));
CREATE POLICY app_no_evaluation_status ON submissions AS RESTRICTIVE FOR UPDATE TO dual_lens_app
    USING (true)
    WITH CHECK (status NOT IN ('evaluating', 'awaiting_verification', 'auto_finalized')
                OR pg_has_role(current_user, 'dual_lens_worker', 'MEMBER'));
