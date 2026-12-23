-- Dual Lens migration 0008: Row Level Security.
--
-- The FastAPI backend is the only way in. It connects as the owner of these
-- tables, which bypasses RLS, and checks every permission in code
-- (docs/LLD.md section 12).
--
-- RLS is a second safety layer in case anything ever queries the database with
-- a Supabase user token (the "anon" and "authenticated" roles of Supabase's
-- REST API). In slice 2.1 there are NO policies, so those roles can read and
-- change nothing. The read policies of docs/DATABASE_DESIGN.md section 7 need
-- users.id to match auth.uid(); they come with Supabase Auth in slice 2.2.
--
-- Every new table in a later migration must also enable RLS. The test
-- tests/test_postgres_schema.py fails when a table in "public" has RLS off.

DO $$
DECLARE
    table_name text;
BEGIN
    FOR table_name IN
        SELECT tablename FROM pg_tables WHERE schemaname = 'public'
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', table_name);
    END LOOP;
END;
$$;

-- On Supabase the API roles get privileges on new tables automatically.
-- Take them away again: without a policy RLS already hides every row, and
-- without privileges these roles cannot even try. The roles do not exist on a
-- plain PostgreSQL installation, so each is revoked only when it exists.
DO $$
DECLARE
    api_role text;
BEGIN
    FOREACH api_role IN ARRAY ARRAY['anon', 'authenticated']
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = api_role) THEN
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', api_role);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', api_role);
            EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I', api_role);
        END IF;
    END LOOP;
END;
$$;

-- Functions are executable by everyone by default; ours are trigger functions only.
REVOKE ALL ON FUNCTION refuse_change() FROM PUBLIC;
REVOKE ALL ON FUNCTION set_updated_at() FROM PUBLIC;
REVOKE ALL ON FUNCTION check_team_member_hackathon() FROM PUBLIC;
REVOKE ALL ON FUNCTION check_rubric_total_on_approval() FROM PUBLIC;
REVOKE ALL ON FUNCTION refuse_criteria_change_after_approval() FROM PUBLIC;
REVOKE ALL ON FUNCTION check_manual_review_score_max() FROM PUBLIC;
