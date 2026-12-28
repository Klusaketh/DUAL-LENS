-- Research data has no foreign key from any official score or verification.
CREATE TABLE model_rates (
	id UUID NOT NULL, 
	slot VARCHAR(1) NOT NULL, 
	model VARCHAR(120) NOT NULL, 
	incoming NUMERIC(14, 6) NOT NULL, 
	outgoing NUMERIC(14, 6) NOT NULL, 
	created_by UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_model_rates PRIMARY KEY (id), 
	CONSTRAINT fk_model_rates_created_by FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE TABLE model_studies (
	id UUID NOT NULL, 
	submission_id UUID NOT NULL, 
	job_id UUID NOT NULL, 
	performed_by UUID NOT NULL, 
	request_key UUID NOT NULL, 
	trial INTEGER NOT NULL, 
	readings JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_model_studies PRIMARY KEY (id), 
	CONSTRAINT uq_model_studies_submission_id_trial UNIQUE (submission_id, trial), 
	CONSTRAINT uq_model_studies_request_key UNIQUE (request_key), 
	CONSTRAINT ck_model_studies_trial_range CHECK (trial BETWEEN 0 AND 5), 
	CONSTRAINT fk_model_studies_submission_id FOREIGN KEY(submission_id) REFERENCES submissions (id), 
	CONSTRAINT fk_model_studies_job_id FOREIGN KEY(job_id) REFERENCES evaluation_jobs (id), 
	CONSTRAINT fk_model_studies_performed_by FOREIGN KEY(performed_by) REFERENCES users (id)
);

CREATE TABLE event_models (
	hackathon_id UUID NOT NULL, 
	model_a VARCHAR(120) NOT NULL, 
	model_b VARCHAR(120) NOT NULL, 
	mode VARCHAR(8) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_event_models PRIMARY KEY (hackathon_id), 
	CONSTRAINT fk_event_models_hackathon_id FOREIGN KEY(hackathon_id) REFERENCES hackathons (id)
);

ALTER TABLE event_models ENABLE ROW LEVEL SECURITY;
ALTER TABLE model_rates ENABLE ROW LEVEL SECURITY;
ALTER TABLE model_studies ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON event_models, model_rates, model_studies FROM PUBLIC;
GRANT SELECT, INSERT ON event_models, model_rates, model_studies TO dual_lens_app;
GRANT UPDATE (model_a, model_b, mode) ON event_models TO dual_lens_app;
GRANT SELECT ON event_models TO dual_lens_worker;
CREATE POLICY app_event_models ON event_models TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY app_rates ON model_rates TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY app_studies ON model_studies TO dual_lens_app USING (true) WITH CHECK (true);
CREATE POLICY worker_event_models ON event_models FOR SELECT TO dual_lens_worker USING (true);

CREATE FUNCTION protect_model_choice() RETURNS trigger LANGUAGE plpgsql SET search_path = public, pg_temp AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM evaluation_jobs j JOIN submissions s ON s.id = j.submission_id
               WHERE s.hackathon_id = OLD.hackathon_id) THEN
        RAISE EXCEPTION 'model choice is locked' USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION protect_model_choice() FROM PUBLIC;
CREATE TRIGGER check_model_choice BEFORE UPDATE ON event_models FOR EACH ROW EXECUTE FUNCTION protect_model_choice();
