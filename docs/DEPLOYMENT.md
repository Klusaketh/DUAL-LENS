# Dual Lens deployment notes

**For the 2.1 update, read [the database and release checklist](DEPLOYMENT_GUIDE.md) first.** The original 2.1 rollback table below predates both new migrations. The service terms and region examples below are historical, pending verification.

**Staging is for invented data only.** Verify the entire hosted sign-in, upload and evaluation flow and complete the release checklist before inviting students.

Keys go only into the settings pages below. Never into a chat, a document or Git.

| Service | What it does | Cost for a first test |
|---|---|---|
| Supabase | Database, accounts, files | Free plan. It pauses after about a week without use |
| Render | API and evaluation worker | Free plan. It sleeps after 15 minutes without visitors, and the next visit waits about a minute |
| Vercel | Website | Free plan |
| Mailjet | Confirmation and password e-mails | Free plan, but it needs a domain of your own (TD-24) |
| OpenAI, Anthropic | The two evaluators | Paid per use. Not needed at first: `AI_MODE=mock` |

## 1. Supabase

1. Create a project. Region: **Singapore**, the same as Render, because every page asks the database several times.
   Database password: only letters and digits, otherwise it breaks the connection string.
2. Click **Connect** and copy the **Session pooler** string (port 5432). The direct connection does not work from Render,
   and the transaction pooler (port 6543) does not work with the evaluation worker.
   Change the beginning from `postgresql://` to `postgresql+psycopg://` and put your password in.
   This string belongs to the **owner** of the database, who can remove every protection. It stays on your laptop.
3. Create the tables and the two database logins of the server from your laptop. `Read-Host` keeps the password out of the
   command history:

```powershell
cd backend
$env:MIGRATION_DATABASE_URL = Read-Host "Connection string"
.\.venv\Scripts\python -m app.database.migrate
.\.venv\Scripts\python -m app.database.roles
Remove-Item Env:MIGRATION_DATABASE_URL
```

   The last command prints two lines once: `DATABASE_URL` for the API and `WORKER_DATABASE_URL` for the evaluation worker.
   Copy them into the settings of Render in step 2 and nowhere else. Running it again gives new passwords.

4. **Storage**: create a bucket with the name `submissions`. Leave "Public bucket" off.
5. **Project settings, API keys**: you need the publishable key and the secret key in the next step.

## 2. Render

1. **New, Blueprint**, then choose the repository `DUAL-LENS`. Render reads `render.yaml`.
2. Fill in the seven values that Render asks for:

| Setting | Value |
|---|---|
| `DATABASE_URL`, `WORKER_DATABASE_URL` | the two lines from step 1.3. With the owner's string of step 1.2 the server refuses to start |
| `SUPABASE_URL` | `https://<project>.supabase.co` |
| `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_KEY` | the publishable key and the secret key |
| `PRIVACY_CONTACT` | an e-mail address that somebody really reads |
| `CORS_ORIGINS` | the address of the website. You get it in step 3, so enter `https://example.com` for now |

3. Open `https://<service>.onrender.com/api/v1/ready`. It must show `"status":"ready"`. If the server does not start,
   the log names the missing setting.
4. **Address of the visitors.** Some limits count per computer, so the server must know the real address behind the proxies
   of Render. After step 4, open **Security** as an admin. "Your address, as the server sees it" must be the public address
   of your own internet connection. If it is not, set `TRUSTED_PROXIES` to 1, then 2, until it fits. Too low: many visitors
   share one limit. Too high: a visitor can invent an address.
5. **Second login step (optional, decision of the team, OD-71).** `SECOND_FACTOR_ROLES=admin,organizer` asks these roles for a
   code from an authenticator app with every login. Everybody else can connect an app in the settings. Before you switch it
   on: try it with a test project, have **two** admins, and switch on "TOTP" in Supabase under Authentication, Multi-factor.
   Somebody lost the phone: another admin opens **Users**, "Reset step 2". Empty means switched off.
6. **Check that it is really our database.** Without this step the connection is encrypted, but the server does not check who
   answers. Supabase, Database settings, SSL configuration: download the certificate. Render, Environment, Secret files:
   add it as `supabase-ca.crt`, and set `DATABASE_CA_FILE=/etc/secrets/supabase-ca.crt`. Do it for the API and the worker.

## 3. Vercel

1. **Add new, Project**, choose `DUAL-LENS`, and set **Root directory** to `frontend`.
2. Add these settings before the first deployment:

| Setting | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://<service>.onrender.com/api/v1` |
| `NEXT_PUBLIC_AUTH_MODE` | `supabase` |
| `NEXT_PUBLIC_SUPABASE_URL` | the same address as on Render |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | the publishable key, never the secret key |

3. Copy the address of the finished website and put it into two places:
   - Render, Environment, `CORS_ORIGINS`: `https://<website>`
   - Supabase, Authentication, URL configuration. Site URL: `https://<website>`. Redirect URLs: `https://<website>/login`
     and `https://<website>/login?reset=1`

## 4. The first admin

1. Create your own account on the website and click the link in the e-mail. This works without Mailjet, because Supabase
   sends e-mails to the members of your Supabase team (2 per hour).
2. Supabase, SQL editor: `UPDATE users SET role = 'admin' WHERE email = 'your address';`
3. Log in again. You can now approve organizers.

For everybody else, Supabase needs an e-mail service: Authentication, Emails, SMTP settings, with the Mailjet details.

## 5. Real AI models

Try them on the laptop first ("Real AI mode" in the `README.md`), with two or three projects of your own, and set a monthly
limit at OpenAI and at Anthropic. Look at three things: how often an answer is invalid, how far apart both totals are, and
what one project costs. Then add on Render: `AI_MODE=real`, both keys, both model IDs, and `REAL_JOB_LIMIT`.

## 6. Before the first real hackathon

- [x] The Academy authorized its name and logo on the website (OD-65).
- [ ] Finish the list in `PRIVACY.md`, and read `RISKS_AND_LIMITATIONS.md`.
- [ ] Protect `main` on GitHub: Settings, Branches. Changes only with a pull request and green checks.
- [ ] Leave the free plan at Render: the web service with
      `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, plus a background worker with `python -m app.worker` and the same settings,
      but with the value of `WORKER_DATABASE_URL` as its `DATABASE_URL`.
- [ ] Run `python -m app.retention --apply` once a day, for example as a cron job on Render.
- [ ] Decide who gets a message when something is broken (OD-92). `python -m app.alerts` ends with an error when something is broken, so a
      scheduled job that runs it every 10 minutes fails visibly. Check that the hosting service tells you about a failed job.
- [ ] Set `GITHUB_TOKEN` (read access to public repositories only). Without it GitHub allows 60 requests per hour, and one project needs 2.
- [ ] Run a whole hackathon with test projects and one account of each role.
- [ ] Make and restore a copy once, with the documents and the login accounts (`BACKUP_AND_RECOVERY.md`).
- [ ] Let a judge score every project of the first hackathon as well, and compare with the AI. Only then can you say how good the AI is.

## 7. A new version, and the way back

Do it when no evaluation is running. An evaluation that still waits is closed without a result, and the organizer starts it again.

1. Get the new program on your laptop and install its packages.
2. **Make a tested copy**: `python -m app.backup create`, see `BACKUP_AND_RECOVERY.md`, section 2. The new tool also copies a
   database of version 1.1 or 1.2.
3. Run `python -m app.database.migrate` as in step 1.3, without `app.database.roles`.
4. Install the new program on the server.

| Way back | What to do | What is lost |
|---|---|---|
| From 2.1 to 2.0 | Install the older program. Both use the same database | Nothing. But 2.0 does not hold unchecked documents, so documents that 2.1 held can be opened again |
| From 2.1 or 2.0 to 1.2 | Install the older program. It works with the database of 2.0 and 2.1 | Nothing. The new functions are gone |
| From 2.1, 2.0 or 1.2 to 1.1 | `python -m app.backup restore <file> --keep-version` into a **new** database, **and** install the older program. The older program alone cannot finish judge decisions, and it reports newer audit entries as broken | Everything after the copy |

All of this was tried with the demo projects, on SQLite and on a local PostgreSQL 17 (`TEST_RESULTS.md`).

## If something does not work

| What you see | Reason |
|---|---|
| Render log: "Hosted deployment settings incomplete" | The message names the missing setting |
| Render log: "uses the owner of the database" | `DATABASE_URL` is the string from step 1.2. Use the two lines from step 1.3 |
| Render log: "The database is not up to date" | A new version needs a new migration. Repeat step 1.3 without `app.database.roles` |
| Log: "This looks like a public server" | The demo login is only for your own computer. Set `DEPLOYMENT_MODE=hosted` and the other settings of step 2 |
| "Tenant or user not found" | The name in the string must be `dual_lens_app.<project>`, exactly as the command printed it |
| The website says that the server cannot be reached | `CORS_ORIGINS` is not exactly the address of the website, or the free service is still waking up |
| An upload is refused with "try again in a few minutes" | The message names the service that does not answer: the file storage (see also the security page) or the virus check, a ClamAV server of your own |
| Projects stay on "waiting", and the log says "Another worker is still active" for several minutes | An old connection still holds the lock. Supabase, SQL editor: `SELECT pg_terminate_backend(pid) FROM pg_locks WHERE locktype = 'advisory' AND pid <> pg_backend_pid();` |
| No confirmation e-mail | Without an own e-mail service, Supabase writes only to members of your Supabase team |
