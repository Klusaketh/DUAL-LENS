CREATE TABLE organizer_requests (
	user_id UUID NOT NULL,
	organization VARCHAR(120) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_organizer_requests PRIMARY KEY (user_id),
	CONSTRAINT fk_organizer_requests_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
ALTER TABLE organizer_requests ENABLE ROW LEVEL SECURITY;
CREATE TABLE student_profiles (
	user_id UUID NOT NULL,
	institution VARCHAR(160) NOT NULL,
	roll_number VARCHAR(60) NOT NULL,
	department VARCHAR(120) NOT NULL,
	year INTEGER NOT NULL,
	CONSTRAINT pk_student_profiles PRIMARY KEY (user_id),
	CONSTRAINT uq_student_profiles_institution_roll_number UNIQUE (institution, roll_number),
	CONSTRAINT fk_student_profiles_user_id FOREIGN KEY(user_id) REFERENCES users (id)
);
ALTER TABLE student_profiles ENABLE ROW LEVEL SECURITY;
CREATE TABLE workspaces (
	id UUID NOT NULL,
	name VARCHAR(120) NOT NULL,
	owner_id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_workspaces PRIMARY KEY (id),
	CONSTRAINT fk_workspaces_owner_id FOREIGN KEY(owner_id) REFERENCES users (id)
);
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
CREATE TABLE workspace_events (
	hackathon_id UUID NOT NULL,
	workspace_id UUID NOT NULL,
	CONSTRAINT pk_workspace_events PRIMARY KEY (hackathon_id),
	CONSTRAINT fk_workspace_events_hackathon_id FOREIGN KEY(hackathon_id) REFERENCES hackathons (id),
	CONSTRAINT fk_workspace_events_workspace_id FOREIGN KEY(workspace_id) REFERENCES workspaces (id)
);
ALTER TABLE workspace_events ENABLE ROW LEVEL SECURITY;
CREATE TABLE workspace_invitations (
	id UUID NOT NULL,
	workspace_id UUID NOT NULL,
	hackathon_id UUID NOT NULL,
	email VARCHAR(320) NOT NULL,
	expires TIMESTAMP WITH TIME ZONE NOT NULL,
	accepted_by UUID,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT pk_workspace_invitations PRIMARY KEY (id),
	CONSTRAINT fk_workspace_invitations_workspace_id FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
	CONSTRAINT fk_workspace_invitations_hackathon_id FOREIGN KEY(hackathon_id) REFERENCES hackathons (id),
	CONSTRAINT fk_workspace_invitations_accepted_by FOREIGN KEY(accepted_by) REFERENCES users (id)
);
ALTER TABLE workspace_invitations ENABLE ROW LEVEL SECURITY;
