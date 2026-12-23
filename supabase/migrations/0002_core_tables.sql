-- Dual Lens migration 0002: users, hackathons, judges, teams and team members.

CREATE TABLE users (
    id          uuid         NOT NULL DEFAULT gen_random_uuid(),
    email       varchar(320) NOT NULL,
    full_name   varchar(120) NOT NULL,
    role        user_role    NOT NULL DEFAULT 'student',
    is_active   boolean      NOT NULL DEFAULT true,
    created_at  timestamptz  NOT NULL DEFAULT now(),
    updated_at  timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_full_name_length CHECK (length(full_name) BETWEEN 1 AND 120)
);

-- PROTOTYPE ONLY: password hashes of the demo accounts. Supabase Auth replaces
-- this table in Phase 2 slice 2.2.
CREATE TABLE prototype_credentials (
    user_id        uuid NOT NULL,
    password_hash  text NOT NULL,
    CONSTRAINT pk_prototype_credentials PRIMARY KEY (user_id),
    CONSTRAINT fk_prototype_credentials_user_id FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE TABLE hackathons (
    id                   uuid             NOT NULL DEFAULT gen_random_uuid(),
    title                varchar(200)     NOT NULL,
    description          text,
    problem_statement    text             NOT NULL,
    submission_deadline  timestamptz      NOT NULL,
    status               hackathon_status NOT NULL DEFAULT 'draft',
    active_rubric_id     uuid,            -- foreign key added in 0003 (rubrics point back here)
    results_released_at  timestamptz,
    created_by           uuid             NOT NULL,
    created_at           timestamptz      NOT NULL DEFAULT now(),
    updated_at           timestamptz      NOT NULL DEFAULT now(),
    CONSTRAINT pk_hackathons PRIMARY KEY (id),
    CONSTRAINT fk_hackathons_created_by FOREIGN KEY (created_by) REFERENCES users (id)
);
CREATE INDEX ix_hackathons_status_deadline ON hackathons (status, submission_deadline);

-- Judges (role "evaluator") assigned to a hackathon.
CREATE TABLE hackathon_evaluators (
    hackathon_id  uuid        NOT NULL,
    user_id       uuid        NOT NULL,
    assigned_by   uuid        NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_hackathon_evaluators PRIMARY KEY (hackathon_id, user_id),
    CONSTRAINT fk_hackathon_evaluators_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id),
    CONSTRAINT fk_hackathon_evaluators_user_id FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT fk_hackathon_evaluators_assigned_by FOREIGN KEY (assigned_by) REFERENCES users (id)
);

CREATE TABLE teams (
    id            uuid         NOT NULL DEFAULT gen_random_uuid(),
    hackathon_id  uuid         NOT NULL,
    name          varchar(120) NOT NULL,
    created_by    uuid         NOT NULL,
    created_at    timestamptz  NOT NULL DEFAULT now(),
    updated_at    timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT pk_teams PRIMARY KEY (id),
    CONSTRAINT uq_teams_hackathon_id_name UNIQUE (hackathon_id, name),
    CONSTRAINT fk_teams_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id),
    CONSTRAINT fk_teams_created_by FOREIGN KEY (created_by) REFERENCES users (id)
);

CREATE TABLE team_members (
    team_id       uuid        NOT NULL,
    user_id       uuid        NOT NULL,
    hackathon_id  uuid        NOT NULL,  -- copied from the team, checked by a trigger
    member_role   varchar(10) NOT NULL DEFAULT 'member',
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_team_members PRIMARY KEY (team_id, user_id),
    -- A student can be in only one team per hackathon.
    CONSTRAINT uq_team_members_hackathon_id_user_id UNIQUE (hackathon_id, user_id),
    CONSTRAINT ck_team_members_member_role CHECK (member_role IN ('leader', 'member')),
    CONSTRAINT fk_team_members_team_id FOREIGN KEY (team_id) REFERENCES teams (id),
    CONSTRAINT fk_team_members_user_id FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT fk_team_members_hackathon_id FOREIGN KEY (hackathon_id) REFERENCES hackathons (id)
);


CREATE TRIGGER trg_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_hackathons_updated_at BEFORE UPDATE ON hackathons
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_teams_updated_at BEFORE UPDATE ON teams
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();


-- team_members.hackathon_id must be the hackathon of the team.
CREATE FUNCTION check_team_member_hackathon() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    IF (SELECT hackathon_id FROM teams WHERE id = NEW.team_id) IS DISTINCT FROM NEW.hackathon_id THEN
        RAISE EXCEPTION 'hackathon does not match the team' USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_team_members_hackathon BEFORE INSERT OR UPDATE ON team_members
    FOR EACH ROW EXECUTE FUNCTION check_team_member_hackathon();
