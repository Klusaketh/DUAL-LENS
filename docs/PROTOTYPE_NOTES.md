# Dual Lens — Prototype Notes

Date: 2026-12-05. This file lists what is simplified in the prototype and how to upgrade it. The rules for scoring, verification and human review are **not** simplified.

## 1. How the prototype works

```
Browser (Next.js, port 3100)
   |  JSON + login token
   v
FastAPI backend (port 8000) ---- SQLite file + private upload folder
   |
   |-- checks role and ownership on every request
   |-- extracts text from PDF / DOCX / PPTX
   |-- freezes one input package and sends it separately to
   |       Evaluator A (OpenAI)      Evaluator B (Claude)
   |-- validates each answer on its own (schema, totals, quotes)
   |-- verification rule in plain Python: both valid AND difference <= 5
   |       yes -> mean of A and B is saved as final result
   |       no  -> a human evaluator scores and writes a justification
   '-- every step is added to a hash-chained audit log
```

**Mock mode** (`AI_MODE=mock`, the default) replaces only the network call to the AI providers. Retries, validation, verification and storage are the same code as in real mode. All mock texts start with `[Mock output]`, and every page shows a banner.

## 2. Simplifications and upgrades

This table describes the demo on one computer. Several upgrades exist by now and are used on a public server: PostgreSQL with triggers, Row Level Security and two limited logins, Supabase login, private storage, a virus scan, a separate worker, a content security policy, a security page and tested copies. See [DEPLOYMENT.md](DEPLOYMENT.md) and [SECURITY_SUMMARY.md](SECURITY_SUMMARY.md).

| Area | Prototype | Risk or limit | Upgrade |
|---|---|---|---|
| Database | SQLite file, tables created from the SQLAlchemy models | One writer at a time, one machine | Write the SQL migrations (`DATABASE_DESIGN.md` section 8), add a PostgreSQL driver such as `psycopg[binary]` to `requirements.txt`, set `DATABASE_URL=postgresql+psycopg://...`. The code was **not tested on PostgreSQL** yet. |
| Database rules | SQLite triggers | Not valid for PostgreSQL | Write the same rules as PostgreSQL triggers |
| Row Level Security | None. The backend checks everything | No second safety layer | Add the RLS policies (`DATABASE_DESIGN.md` section 7) |
| Login | Seeded accounts, own signed JWT, no registration, no password reset | Demo accounts share one known password. Never put this on the internet | Supabase Auth. In the backend, `decode_token()` then checks Supabase's signing keys. Remove `/auth/login` and the table `prototype_credentials` |
| Login token in the browser | `sessionStorage` (each tab can have its own role) | A script injected into the page could read it | Use the Supabase client with secure cookies and a content security policy |
| Files | Private folder `backend/data/uploads` | One machine. Copies are made by hand (`python -m app.backup create`) | Private Supabase Storage bucket. Only `file_storage.py` changes |
| Malware scan | Off (OD-19). `MALWARE_SCAN=clamav` checks every upload, and holds older files until they are checked | While it is off, an organizer could download a harmful file | Switch it on, after one test with a real ClamAV server |
| Background work | FastAPI `BackgroundTasks` + table `evaluation_jobs` | A restart interrupts running jobs. They are closed safely and go to a human or can be started again | Celery + Redis calling the same `run_jobs()` function |
| Number of servers | Exactly one backend process | Restart recovery and the rate limiter assume this | Shared rate limiter (Redis), and a time limit per job before recovery closes it |
| Status in the browser | Polling every 2 seconds | Small extra load | Supabase Realtime, if really needed (OD-02) |
| AI models | Mock answers. The real adapters were tested only against fake servers | Real answers may fail the checks more often | Choose models, set the keys, start with a few submissions, and measure how often quotes are not found (OD-08) |
| Temperature | Not sent to Claude, optional for OpenAI | Two runs can give different scores | None: current models reject the parameter |
| Monitoring | Server log, `/ready` and the security page | Nobody gets a message, somebody has to look | A scheduler for `python -m app.alerts`, and a mail to two people (OD-92) |
| Audit log | Hash chain in the same database | Someone with full database access could remove the newest rows | Write down the checkpoint of the audit page regularly, or keep copies (`BACKUP_AND_RECOVERY.md`) |
| PDF library | PyMuPDF has an AGPL or commercial licence | Matters if the product is sold or kept closed | Check the licence, or change to another PDF library |

## 3. Known limits of the evaluation

- Only text is evaluated: documents, and up to 20 text files of a public GitHub repository. Images, videos and demo pages are not read.
- Scanned PDFs have no text. They get the status `needs_ocr`.
- Two models that agree can both be wrong. Agreement is not proof.
- The scan for hidden instructions to the AI looks for typical sentences only. It can miss some and can flag harmless text. A match never changes a score, it only sends the submission to a human.

## 4. Pinned package versions

- On the development laptop, Windows Application Control blocked files of SQLAlchemy 2.1.9 and lxml 6.2.0. SQLAlchemy 2.0.44 is used instead. lxml is 6.1.0 since 2026-12-26, because 6.0.2 has a known security problem. **Check on the laptop that Windows loads it.**
- `opentelemetry-api` is pinned to 1.45.2, because version 1.46 does not work with the FastAPI version used here.

## 5. From the prototype to Supabase and real AI keys

1. **Real AI first (no Supabase needed):** see "Real AI mode" in the `README.md`. Evaluate two or three projects and read the results.
2. Create a Supabase project and write the SQL migrations 0001 to 0008, including triggers and RLS.
3. Change `DATABASE_URL`, run the test suite against PostgreSQL and fix what differs.
4. Move the files to a private Storage bucket.
5. Replace the login with Supabase Auth.
6. Deploy the frontend (Vercel) and the backend (Render), with all keys as backend environment variables.
