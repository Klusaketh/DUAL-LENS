# Product preview

For the local Academy update, see [the update notes](CHANGELOG.md). It supersedes the earlier prototype notes below.

Use the local demo instructions in README. Skip the reset step for existing databases. Back up SQLite before first launch. PostgreSQL users run python -m app.database.migrate from backend with MIGRATION_DATABASE_URL, the login of the owner. The four migrations after 0009 add workspace access, repository snapshots, appeals and participation certificates. All new tables have RLS with direct client access denied. The web API checks ownership.

## Accounts and files

See the last section of API_SPECIFICATION for hosted configuration. Optional STORAGE_MODE=supabase uses a private submissions bucket and a backend-only SUPABASE_SERVICE_KEY. Keep Mailjet credentials in the Supabase SMTP configuration. Hosted password and Google sign-in, private objects, confirmation and recovery need live integration testing. Use the same browser tab for PKCE callbacks. Demo login is for isolated use.

## Evaluation

After closing submissions, the organizer reads all project links with one button before starting the evaluation. The reader takes up to 20 public text files at one revision, the first 32,000 characters of each, and the text of Jupyter notebooks. SUBMISSION_PROCESSING.md explains which files are chosen and how every other file is listed. One project needs two GitHub API requests. Without GITHUB_TOKEN GitHub allows 60 per hour. No student code runs. Demo checks use HEAD over HTTPS on port 443 without following redirects. Missing repository evidence requires review. Review public code for confidential information before sending anything to paid providers. Known names, emails, profile identifiers and team names are masked in evidence. Unknown names or identifying details can remain. The judge gets a text download. The keyword panel cannot establish that a feature works.

REAL_JOB_LIMIT optionally limits job count per event in real mode, including earlier jobs. This is not a spending cap. Keep AI_MODE=mock during testing. With PostgreSQL set JOB_MODE=worker for both processes and run python -m app.worker separately using a direct session connection. Only one worker is supported. Restarting it routes interrupted evaluations for recovery. Keep inline mode for local demos.

## Reports and reviews

Metrics include comparable pairs within threshold, provider latency, recorded tokens and review reasons. Similar projects are described in PLAGIARISM_DETECTION.md. They are for investigation only. An appeal never changes a final record. Draft rubrics use tab storage and optional If-Match revision checking.

## Certificates and event identity

In Settings, owners can link an unreleased event to one workspace. The first judge invitation also links an event. Once results are released, a student with a final result can request a printable certificate. The random verification link reveals the profile name, organization if linked, event and date to anyone who receives it. It records participation only. Names are self-reported and saved at issuance. There is no public directory. Do not include the link in analytics or public logs.

## Pilot configuration

Set DEPLOYMENT_MODE=hosted explicitly on the API and worker. Startup checks for hosted sign-in, private storage, PostgreSQL with an encrypted connection and a limited login, an up-to-date schema, HTTPS web origins, worker mode and, in real AI mode, both configured providers and a positive REAL_JOB_LIMIT. Use an isolated staging project first. Never run seed commands there. The job limit counts submissions and attempts, not money. Apply spending controls with each provider before paid runs.

MODEL_PRICES_USD takes a JSON object keyed by provider and exact model ID. The two decimal strings are input and output prices per million tokens, in that order. Example using a fictional model for illustration only

    {"openai:example-model":["2","4"]}

Event metrics estimate usage from current configured rates. Missing rates, mock models and incomplete token counts suppress the estimate. Discounts, caching, retries without usage data and taxes are excluded. Do not use these estimates to invoice customers.

## Launch gaps

The owner workspace groups owned events and in-app judge invitations. Shared organizational administration, invitation delivery by e-mail, independent claim verification, full identity removal, live provider calibration, alerts, payment processing, full white-label branding, winner certificates, hosting and a real college pilot remain unverified or unfinished. RISKS_AND_LIMITATIONS.md has the current list. Never deploy the demo configuration.
