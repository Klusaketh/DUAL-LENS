-- Dual Lens migration 0001: enum types and shared trigger functions.
--
-- The enum values match backend/app/models/enums.py exactly.
-- gen_random_uuid() is built into PostgreSQL 13 and later, so no extension is needed.

CREATE TYPE user_role AS ENUM ('student', 'organizer', 'evaluator', 'admin');
CREATE TYPE hackathon_status AS ENUM ('draft', 'open', 'closed', 'evaluating', 'completed');
CREATE TYPE rubric_status AS ENUM ('draft', 'approved', 'archived');
CREATE TYPE submission_status AS ENUM (
    'draft', 'awaiting_evaluations', 'evaluating', 'awaiting_verification',
    'auto_finalized', 'manual_review_required', 'manually_finalized', 'failed'
);
CREATE TYPE extraction_status AS ENUM ('pending', 'extracted', 'empty', 'needs_ocr', 'failed', 'unsupported');
CREATE TYPE job_status AS ENUM ('queued', 'running', 'completed', 'failed');
CREATE TYPE evaluation_status AS ENUM ('pending', 'running', 'valid', 'validation_failed', 'failed');
CREATE TYPE ai_provider AS ENUM ('openai', 'anthropic');
CREATE TYPE verification_decision AS ENUM ('auto_finalize_eligible', 'manual_review_required');
CREATE TYPE review_status AS ENUM ('pending', 'finalized');
CREATE TYPE final_source AS ENUM ('auto', 'manual');


-- Refuse the change with the message given as the trigger's first argument.
-- The error code is in the "integrity constraint" class, so the backend answers
-- 409 just like for a unique or check constraint.
CREATE FUNCTION refuse_change() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    RAISE EXCEPTION '%', TG_ARGV[0] USING ERRCODE = 'restrict_violation';
END;
$$;


-- Keep updated_at current. The backend sets it itself; this only fills it in
-- when someone changes a row without setting it.
CREATE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF NEW.updated_at IS NOT DISTINCT FROM OLD.updated_at THEN
        NEW.updated_at := now();
    END IF;
    RETURN NEW;
END;
$$;
