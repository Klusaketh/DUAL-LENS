# Release checklist for the local product update

Production release remains blocked. The archived instructions for the original 2.1 database do not cover these additions. Review [the hosting steps](DEPLOYMENT.md) with current service settings and pricing before provisioning anything. Keep the offline walkthrough and private review material outside a public release.

## Database handoff

1. Stop creation of new evaluation jobs and let active jobs finish. Record the last successfully applied migration. Create a tested backup of the old installation, including the documents. Keep it separate from the target. See [Backup and recovery](BACKUP_AND_RECOVERY.md).
2. Restore to an isolated test environment. Test team consent, the approved retention period, rights of the two limited logins and login revocation. Rehearse recovery of hosted identity records separately.
3. This copy includes 22 SQL files. The additions are `20261228090000_student_feedback.sql` and `20261228100000_model_studies.sql`. Use the migration owner in a separate migration process. Run `python -m app.database.migrate` from `backend`. Verify the migration list and the role grants before starting the API and worker. Keep the owner credentials out of the runtime services.
4. Check that the API and worker agree on mode and model allowlists. For an older event that has no selection row, confirm that existing recorded provider IDs match the configuration. Do not silently substitute a new model.
5. For rollback, keep the new installation intact for investigation and restore the paired old build and tested backup into a new environment. Reconcile activity after the backup separately. This particular rollback on a hosted server has not been rehearsed. Do not drop the new tables in place.

## Singapore staging

The public sample walkthrough has its own static deployment. The staging website is a protected Next.js preview. Its only Supabase credential is the publishable key. Configure the preview URL as the allowed origin and use it for Supabase Auth redirects as described in [deployment notes](DEPLOYMENT.md).

The staging web service uses `backend` as its root and `python staging.py` as its start command. It uses the hosted settings from `render.yaml` with scripted evaluators. While setup is incomplete, only `GET /api/v1/health` returns 200 with `waiting_for_configuration`. The application and worker are offline and `/api/v1/ready` returns 503. No student data belongs here.

1. After migrations, issue separate login passwords for `dual_lens_app` and `dual_lens_worker`. Keep them in the hosting service as `STAGING_API_PASSWORD` and `STAGING_WORKER_PASSWORD`. Never use the owner password. The launcher builds the two encrypted session URLs at startup.
2. In the project's Connect panel, find **Session pooler** on port 5432. Put only the Singapore hostname in `SUPABASE_POOLER_HOST`. Use the actual host for this project.
3. In the backend service settings only, set `SUPABASE_SERVICE_KEY` to a Supabase secret key. Set `PRIVACY_CONTACT` to an approved, monitored mailbox. Its address is displayed in the privacy notice. A contact is never granted administrator privileges automatically.
4. Set `CORS_ORIGINS` to the exact protected preview origin. Restart the service. The launcher passes control to `start.sh` with the normal hosted checks. Confirm readiness, private storage and worker activity before testing with fictional submissions. Create the first admin only after verifying the intended account.

The standard production startup command and the deployment approval checklist remain unchanged.

## Before a pilot

| Owner | Required evidence |
|---|---|
| Team lead | Reviewed changes on a branch, green hosted CI, protected main, a tested rollback, backup owners, agreed data loss and recovery targets |
| Backend | Isolated Supabase project with verified sign-up, confirmation, recovery, logout and private storage. Demonstrate the separate database roles, RLS and object access with test accounts. |
| Operations | Real scanner including held and previously unchecked documents. Confirm worker and readiness monitoring. Run `python -m app.alerts` under an approved scheduler and prove delivery to the agreed destination. Test hosted restore. |
| Evaluation team | Approved model identifiers and budget, provider privacy review, sample projects owned by the team, quote quality measurements and human calibration. Live claim extraction and advisory experiments still need integration. |
| Integration | Fresh dependency and licence review including the PDF library, browser coverage beyond Chromium, target operating system checks and independent security review |
| Academy and organizers | A monitored privacy contact, team membership rules and decisions on optional features, retention and alert thresholds |

No live service is enabled by this guide. Keep ZIP uploads and the optional second factor at their reviewed defaults until the team has decided and tested them. The earlier 99/114 security count is historical. This update does not certify any of the remaining controls.
