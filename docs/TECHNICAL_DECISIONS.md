# Dual Lens — Technical Decisions

| Item | Value |
|---|---|
| Project | Dual Lens — Team Deep Spark |
| Version | 0.1 (Phase 1) |
| Date | 2026-12-04 |

**Status meanings**

| Status | Meaning |
|---|---|
| **Fixed by spec** | The project specification requires it. We only decide *how* to implement it. |
| **Proposed** | Our recommendation; becomes Accepted when the team approves. |
| **Open** | A real choice with trade-offs; linked to an open decision (OD-xx) in `ASSUMPTIONS_AND_OPEN_DECISIONS.md`. Not used as final anywhere. |
| **Approved for prototype** | The recommendation was approved on 2026-12-05 and is used in the prototype. It can still change before production. |

## Summary

| ID | Decision | Status |
|---|---|---|
| TD-01 | All data access goes through the FastAPI backend | Proposed (used in the prototype) |
| TD-02 | Evaluator A = OpenAI, Evaluator B = Anthropic Claude | Fixed by spec |
| TD-03 | Model IDs in configuration; exact models chosen in Phase 4 | Fixed by spec / Approved for prototype (OD-04) |
| TD-04 | One frozen input package, two separate requests | Fixed by spec (design proposed) |
| TD-05 | Deterministic verification, inclusive threshold, exact decimals | Fixed by spec (Decimal proposed) |
| TD-06 | Final score = mean of the two totals | **Approved for prototype (OD-05)** |
| TD-07 | Model-reported total mismatch fails validation | **Approved for prototype (OD-07)** |
| TD-08 | Evidence must be found in extracted text | **Approved for prototype (OD-08)** |
| TD-09 | Provider-native structured output + strict Pydantic | Proposed (used in the prototype) |
| TD-10 | BackgroundTasks + job table instead of Celery/Redis | **Approved for prototype (OD-01)** |
| TD-11 | Polling instead of Supabase Realtime | **Approved for prototype (OD-02)** |
| TD-12 | Plain SQL migrations in `supabase/migrations/` | **Approved for prototype (OD-03)** |
| TD-13 | Supabase JWT verified in FastAPI; role from database | **Decided (OD-26, 2026-12-05)**; built in Phase 2 |
| TD-14 | Backend permission checks + RLS as second layer | Fixed by spec |
| TD-15 | Separate `final_results` table + compare-and-set state machine | Proposed (used in the prototype) |
| TD-16 | Append-only, hash-chained audit log | Proposed (used in the prototype) |
| TD-17 | Retry only transient provider errors | **Approved for prototype (OD-11)** |
| TD-18 | Prompt-injection defenses; flag forces review | Defenses fixed by spec; flag **Approved for prototype (OD-10)** |
| TD-19 | `document_segments` table for evidence checks | Proposed (used in the prototype) |
| TD-20 | Approved rubrics immutable, enforced by database trigger | Fixed by spec (trigger proposed) |
| TD-21 | Move from SQLite to Supabase PostgreSQL in Phase 2 | **Decided (OD-27, 2026-12-05)** |
| TD-22 | Role onboarding: students self-register, organizers request + admin approval, judges by invitation | **Decided (OD-41, OD-42, 2026-12-05)** |
| TD-23 | Required student profile fields | **Decided (OD-43, 2026-12-05)** |
| TD-24 | Auth e-mails sent by Mailjet through Supabase custom SMTP | **Decided (2026-12-05)**; sender domain pending |
| TD-25 | Small own migration runner; tests on a local PostgreSQL, one database copy per test | Built in slice 2.1 (2026-12-15) |
| TD-26 | Secrets and identities are removed before the input package is frozen | Built in version 1.2 (2026-12-27); extent to confirm (OD-66) |
| TD-27 | The server remembers every login and can end it | Built in version 1.2 (2026-12-27) |
| TD-28 | Two limited database logins, and rules that hold without the program | Built in version 1.2 (2026-12-27) |
| TD-29 | Documents are read in a separate process without keys | Built in version 2.0 (2026-12-27) |
| TD-30 | One structured text (`submission.md`) and a list of all files for both evaluators | Built in version 2.0 (2026-12-27) |
| TD-31 | Similarity check with fingerprints, on the own server | Built in version 2.0 (2026-12-27) |
| TD-32 | An own backup tool that tests every copy by restoring it | Built in version 2.0 (2026-12-27) |

---

## TD-01 — All data access goes through the FastAPI backend
- **Context:** Supabase lets a frontend read tables directly. Then permissions live only in RLS policies, which are easy to get subtly wrong.
- **Alternatives:** (a) Frontend reads Supabase directly with RLS. (b) Frontend uses Supabase only for login; all data via FastAPI.
- **Selected:** (b).
- **Reason:** One place for business rules and permission checks; easier to test; secrets and raw model outputs never reach the browser.
- **Trade-offs:** Slightly more backend code; Supabase Realtime is not usable directly (see TD-11).
- **Consequences:** Every endpoint needs role and ownership checks and security tests.

## TD-02 — OpenAI as Evaluator A, Anthropic Claude as Evaluator B
- **Context:** The problem statement needs two *distinct* LLMs; the spec names these providers.
- **Alternatives considered (for the record):** Google Gemini, open-weight models (e.g. Llama via a hosting service), two models from one provider.
- **Selected:** OpenAI + Anthropic.
- **Reason:** Different companies and training pipelines → lower chance that both make the *same* mistake; both offer structured output and official Python SDKs.
- **Trade-offs:** Two paid accounts and two sets of rate limits; submission text is sent to two outside companies.
- **Consequences:** We **do not** claim two providers guarantee unbiased or correct scores. Agreement is checked against human-scored examples (TEST_PLAN, Phase 8).

## TD-03 — Configurable model IDs
- **Context:** Model names and prices change often.
- **Selected:** `OPENAI_MODEL_ID` and `ANTHROPIC_MODEL_ID` environment variables; the model ID is stored on every evaluation row.
- **Approved for prototype (OD-04):** model IDs are settings. The exact models are chosen before real mode is used, after checking current availability, structured-output support and cost per submission. No model name is hard-coded.

## TD-04 — One frozen input package, two separate requests
- **Context:** Both evaluators must see exactly the same material and must never see each other's results.
- **Alternatives:** (a) Each adapter builds its own input from the database. (b) Build one package once and give the same frozen copy to both.
- **Selected:** (b), a frozen dataclass of tuples, hashed with SHA-256; the hash is stored on the job and on both evaluations.
- **Reason:** (a) could drift (e.g. a file re-extracted between the two calls). With (b) we can **prove** both models got identical input.
- **Trade-offs:** The package is held in memory for the length of the job (acceptable at MVP size).
- **Consequences:** Results are combined only in the verification engine, after both calls finish. A test checks that neither request contains the other's output.

## TD-05 — Deterministic verification with an inclusive threshold and exact decimals
- **Context:** Spec Part 7: pure Python, no LLM, `difference ≤ 5` is eligible.
- **Selected:** A pure function `verify(eval_a, eval_b, job)` with `Decimal` arithmetic; scores stored as PostgreSQL `NUMERIC`; the threshold value is saved on each verification row; default outcome is manual review.
- **Reason (simple words):** computers store numbers like 0.1 as approximate binary fractions, so `85.0 − 80.0` could become `5.000000001` and wrongly fail the "≤ 5" test. `Decimal` stores exact decimal numbers, so 5 is exactly 5.
- **Consequences:** Mandatory unit tests at 0, 3, 5, 5.5, 6, 7 and 85 differences, and for every invalid/missing case.

## TD-06 — Final score for auto-finalized submissions — **Approved for prototype (OD-05)**
- **Context:** The problem statement asks students to propose and justify a method. The spec proposes the mean and asks for advantages, limitations and alternatives.
- **Proposal:** `final = (total_A + total_B) / 2`, stored exactly; displayed to 2 decimals (round half-up).

| Option | Advantages | Limitations |
|---|---|---|
| **Mean** (proposed) | Treats both evaluators equally; simple to explain; since the two are within 5 marks, the final is at most 2.5 marks from either | Hides which model was stricter; inherits any bias both share |
| Lower of the two | Conservative; never over-rewards | Systematically favours the harsher model; unfair if one model is just stricter |
| Higher of the two | Generous | Rewards the more lenient model; LLMs already tend to be lenient |
| Weighted mean (by each model's accuracy on the human benchmark) | Uses evidence of which model is more accurate | Needs a large enough human-scored dataset, which we don't have yet |
| Criterion-wise mean, then sum | Same total as the mean of totals | No difference in the total; only useful for criterion reports (we store it anyway) |

- **Consequence if approved:** `aggregation_method = "mean_of_two_v1"` recorded on every final result, so a future policy change never silently alters old results.

## TD-07 — Model-reported total that doesn't match — **Approved for prototype (OD-07)**
- **Proposal:** The backend always computes its own total. If the model's `total_score` differs from the sum of its criterion scores, the evaluation is `validation_failed` (`TOTAL_MISMATCH`).
- **Alternative:** Treat it as a warning and continue with the recalculated total.
- **Trade-off:** Strict = more manual reviews, but a model that cannot add its own scores is a signal of unreliable output.

## TD-08 — Evidence grounding — **Approved for prototype (OD-08)**
- **Context:** A model can quote text that does not exist (hallucination). Spec 5.3: a citation is not proof.
- **Proposal:** ≥ 1 evidence item per criterion; each excerpt (20–500 chars) must match extracted text in the cited file with similarity ≥ 90% after normalisation. Found in the same file but a different page/slide → accepted with a `LOCATION_MISMATCH` note. Not found → `EVIDENCE_NOT_FOUND` → evaluation invalid → manual review.
- **Trade-offs:** Fair evaluations may fail because of extraction noise (tables, bullet symbols). We will measure the false-failure rate on sample submissions and adjust the threshold **with team approval**.

## TD-09 — Structured output + strict Pydantic validation
- **Selected:** Ask each provider for output that follows a JSON schema using its own official mechanism (OpenAI structured output; Anthropic forced tool use), then validate with Pydantic in strict mode with `extra="forbid"`.
- **Reason:** Provider features reduce malformed output; our own validation is still required because we never trust provider output.
- **Consequence:** Exact SDK parameters are confirmed against current documentation in Phase 4.

## TD-10 — Background processing — **Approved for prototype (OD-01)**
- **Context:** The tech-stack image lists Redis + Celery; spec Part 9 and Part 16 say to start simple and add Celery when needed.
- **Proposal:** FastAPI `BackgroundTasks` + `evaluation_jobs` table holding job state. On restart, stale `running` jobs are closed as failed → manual review.
- **Alternative:** Celery + Redis now: survives restarts better, handles retries and concurrency, but adds two services to deploy and learn.
- **Consequence:** The orchestrator is written as plain async functions so a Celery task can call the same code later.

## TD-11 — Status updates — **Approved for prototype (OD-02)**
- **Context:** The Supabase image shows Realtime for evaluation status.
- **Proposal:** Poll `GET /submissions/{id}` every 5 seconds while a job is running.
- **Reason:** Realtime requires the browser to subscribe to tables directly (contradicts TD-01) and correct RLS on those tables. Polling is simple and safe at MVP size.
- **Alternative:** Realtime on a narrow, non-sensitive "status" table. Possible later.

## TD-12 — Database migrations — **Approved for prototype (OD-03)**
- **Proposal:** Numbered SQL files in `supabase/migrations/` are the only source of truth; SQLAlchemy models mirror them; a test checks the models match the database.
- **Alternative:** Alembic (mentioned in the spec). Good for Python-only schemas, but RLS policies, triggers and the `auth` schema would still need raw SQL.
- **Trade-off:** SQLAlchemy models must be updated by hand when SQL changes.

## TD-13 — Authentication
- **Selected:** Supabase Auth issues tokens; FastAPI verifies signature, expiry and audience; the role is loaded from our `users` table.
- **Reason:** Users can edit their own Supabase user metadata, so a role stored there could be faked.

- **Decided 2026-12-05 (OD-26):** Supabase Auth handles sign-up, e-mail confirmation, password reset and refresh tokens. The prototype login (`app/security/passwords.py`, `prototype_credentials`, our own token signing) is removed in the same phase, so there is only one login system. The backend checks the token's signature against the Supabase project's published signing keys, plus expiry and audience.

## TD-21 — Move to Supabase PostgreSQL in Phase 2 — **Decided (OD-27)**
- **Selected:** Write SQL migrations for the current tables in `supabase/migrations/`, port the SQLite triggers to PostgreSQL, add RLS, and run the whole test suite on PostgreSQL before any new table is added.
- **Reason:** Requirement "authorization in database policies" needs RLS, which SQLite does not have. Writing each new table once, for PostgreSQL, avoids doing the work twice.
- **Consequence:** Tests need a PostgreSQL database (a Supabase project, or a local PostgreSQL installation). None is installed on the development laptop today.

## TD-22 — Role onboarding — **Decided (OD-41, OD-42)**
- **Students:** public registration; the only role it can create.
- **Organizers:** request at sign-up; the account is a student account until an admin approves. Stored as a request row (who, reason, status, decided by, decided at), never as a role the user can set.
- **Judges (`evaluator`):** invitation by an admin (any hackathon) or by an organizer (own hackathons only, assigned automatically). The invitation is sent by Supabase Auth from the backend; the role is written by the backend into our `users` table, never into Supabase user metadata (users can edit their own metadata).
- **Admins:** never through the website; the first admin is created by a server command.

## TD-23 — Student profile fields — **Decided (OD-43)**
- **Selected:** roll number, institution, department and year of study are required for students; roll number unique within one institution (database constraint).
- **Reason:** organizers need to identify participants. These fields are never sent to AI providers (OD-21).

## TD-24 — E-mail delivery: Mailjet via Supabase custom SMTP — **Decided (2026-12-05)**
- **Selected by the team:** Mailjet sends the sign-up confirmation, password reset and invitation e-mails. Supabase Auth sends them through Mailjet's SMTP relay (`in-v3.mailjet.com`, port 465 with SSL or 587 with TLS; user name = Mailjet API key, password = Mailjet secret key).
- **Where the credentials live:** only in the Supabase dashboard (Authentication → Emails → SMTP Settings). Never in this repository, an `.env` file, the frontend or a chat.
- **Sender identity:** an address on a domain the team owns, with the SPF and DKIM records Mailjet gives published in that domain's DNS, and the domain validated in Mailjet. A free webmail sender (for example `@gmail.com`) fails DMARC checks when sent through Mailjet, so the e-mails land in spam or are refused. **Pending: the team's domain.**
- **Limits (Mailjet free plan, checked 2026-12-05):** 200 e-mails per day and 6,000 per month; e-mails over the daily limit are queued until the next day. Supabase's e-mail rate limit is set per hour; 8 per hour is the highest value that can never pass 200 per day. Revisit before public registration opens (a busy registration day may need a paid plan).

## TD-25 — Migration runner and PostgreSQL tests — **Built in slice 2.1 (2026-12-15)**
- **Selected:** `backend/app/database/migrate.py` applies `supabase/migrations/*.sql` in name order, one transaction per file, and records each file with a SHA-256 in `schema_migrations`. An applied file that was edited later stops the run. Tests run on PostgreSQL when `TEST_DATABASE_URL` points to a server **on this computer**: the migrations go once into a template database, and each test gets a fresh copy (`CREATE DATABASE … TEMPLATE`) that is dropped afterwards.
- **Reason:** About 70 lines, no new tool to learn, works the same on a laptop and in CI. Copying a template is much faster than migrating for each of the ~300 tests, and every test starts empty, as on SQLite. A test (`test_postgres_schema.py`) compares the migrated schema with the SQLAlchemy models, so TD-12's "models mirror the SQL" is checked, not hoped for.
- **Alternatives:** the Supabase CLI (`supabase db push`, `supabase test db`) needs Docker for a local stack, and Docker is not installed; Alembic (see TD-12). The files keep the Supabase CLI naming (`<number>_<name>.sql`), so the CLI can take over later.
- **Not tested against Supabase itself yet**, only against PostgreSQL 17. Supabase's `anon` and `authenticated` roles are simulated in the RLS test by a role with full table privileges.

## TD-26 — Clean the evidence before it is frozen — **Built in version 1.2 (2026-12-27)**
- **Selected:** `services/redaction.py` is the only place that removes private keys, API keys, passwords, login tokens, names, e-mail addresses and phone numbers. It runs before the package is frozen and hashed, so both evaluators get the same cleaned text. A second, independent check of the finished package looks for known secret formats. If one of the two steps fails, nothing is sent and a judge decides.
- **Reason (simple words):** a student may leave a password in a README. After it was sent to a provider nobody can take it back, so the program cleans first and sends later.
- **Trade-offs:** Fixed rules do not find every secret, and harmless text can be removed by mistake. Only numbers by kind are stored, so nobody can look up what was removed.
- **Alternative:** a scanning library or service. More rules, but a new dependency, and a service would receive the text we want to protect.

## TD-27 — Logins that can be ended on the server — **Built in version 1.2 (2026-12-27)**
- **Selected:** The table `user_sessions` holds the ID of each login (`sid` in the demo token, `session_id` in a Supabase token). Every request checks it. Logging out, "log out on all devices", blocking an account and a new password end logins immediately.
- **Reason:** A signed token alone stays valid until it expires, even after logging out. With Supabase this is documented behaviour.
- **Trade-off:** One more small query per request, and the rows are not deleted yet.

## TD-28 — Limited database logins and rules in the database — **Built in version 1.2 (2026-12-27)**
- **Selected:** The owner of the tables runs migrations only. The API uses `dual_lens_app`, the evaluation worker `dual_lens_worker`, each with grants per table and column, and Row Level Security applies to both. Triggers and checks protect submitted projects, evaluations, decisions, results and the audit log also from these two logins.
- **Reason:** If one part of the program has a mistake, it cannot do more than its own work. A public server does not start with the login of the owner.
- **Trade-off:** Two more settings, and the tests on PostgreSQL need the owner for a few direct changes.

## TD-29 — Documents are read in a separate process — **Built in version 2.0 (2026-12-27)**
- **Selected:** The API starts a small Python process for each document. It gets the file through a pipe, has no key and no address in its environment, and has limits for time and memory. The answer is JSON.
- **Reason (simple words):** the libraries for PDF and Office files are large, and the files come from strangers. When one of them hangs or crashes, only this process ends.
- **Trade-off:** About 0.2 seconds more for each upload. On Windows there is no limit for the memory.
- **Alternative:** a container without network for each document. Safer, but it needs Docker on the server.

## TD-30 — One structured text for both evaluators — **Built in version 2.0 (2026-12-27)**
- **Selected:** `app/pipeline/` turns all files into `submission.md` with 23 fixed sections, and writes one line for every file (the manifest). Both are stored with the job and never change. Only fixed rules are used, no AI.
- **Reason:** Both evaluators read the same well-ordered evidence, a judge can read exactly this text, and nobody has to guess which files were left out.
- **Trade-offs:** The kind of a file comes from its path, so a file can land in another section. The text is about 10 % longer than before.
- **Alternative:** let an AI write a summary first. Shorter, but the summary could be wrong, and nobody could check the evidence word for word.

## TD-31 — Similarity with fingerprints instead of a service — **Built in version 2.0 (2026-12-27)**
- **Selected:** Winnowing for code (once with names, once without), runs of 8 words and TF-IDF for documents, Git hashes for files. Plain Python, only on request, only inside one hackathon.
- **Reason:** It finds the exact places, so a person can check every number. No student project leaves the server, and it costs nothing.
- **Trade-offs:** Text in other words is not found. With 200 large projects it needs about 20 seconds.
- **Alternative:** MOSS or a paid plagiarism service. Better known, but private projects would leave the server, which is not approved.

## TD-32 — An own tool for backups — **Built in version 2.0 (2026-12-27)**
- **Selected:** `python -m app.backup` copies the database and the documents into one file, restores it into an empty place and checks the audit chain. Only a restored copy counts.
- **Reason:** `pg_dump` knows only the database, not the documents, and it is not installed on every laptop. The free plan of Supabase makes no copies.
- **Trade-off:** Our own code has to follow every new table. It reads the list of tables from the database, and a test restores a whole demo.

## TD-14 — Authorization in two layers
- **Selected:** FastAPI dependencies check role and ownership on every endpoint; RLS is enabled on all tables as defense in depth. Students get 404 for other teams' data.

## TD-15 — Separate final result and a safe state machine
- **Selected:** `verification_results` (decision) and `final_results` (score) are separate tables. `final_results.submission_id` is UNIQUE and cannot be updated or deleted. Status changes use compare-and-set (`UPDATE ... WHERE status = expected`).
- **Reason:** The spec requires the decision to be stored separately and double finalization to be impossible. The database enforces it even if application code has a bug or a request is repeated.

## TD-16 — Append-only, hash-chained audit log
- **Selected:** Audit rows written in the same transaction as the change; UPDATE/DELETE blocked by trigger and permissions; each row stores the previous row's hash.
- **Reason (simple words):** like page numbers in a sealed register: if someone tears out or edits a page, the numbers no longer line up and `verify_chain()` shows where.
- **Trade-off:** Writes to the audit table are serialised (small cost at MVP size).

## TD-17 — Retry policy — **Approved for prototype (OD-11)**
- **Proposal:** Retry timeouts, HTTP 429 and 5xx up to 2 times (2 s, 4 s + jitter, respect `Retry-After`). Do **not** re-ask a model whose output was invalid.
- **Reason:** Re-asking until the output passes could hide that the model is unreliable for this submission; a human should look instead.
- **Alternative:** One "repair" attempt with the same model and the same input (never the other model's output).

## TD-18 — Prompt-injection defenses
- **Fixed by spec:** fixed system prompt; rubric and rules separated from submission content; content inside clear delimiters and labelled untrusted; structured output; strict validation; no execution of student instructions; validation failures logged.
- **Approved for prototype (OD-10):** a simple pattern scan that, on a match, adds `SUSPECTED_PROMPT_INJECTION` and forces manual review even when scores agree. This adds a rule beyond the spec, so it needs approval.
- **Limitation:** These measures reduce risk; they do not eliminate it.

## TD-19 — `document_segments` table
- **Selected:** Store extracted text per page / slide / paragraph.
- **Reason:** Needed to check evidence quickly and to show the human reviewer the exact source passage.
- **Trade-off:** More storage (text only, small at MVP size).

## TD-20 — Rubric immutability
- **Selected:** Once approved, a rubric and its criteria cannot change (database trigger + service check). Editing creates version N+1. The submission and every evaluation record the rubric version and hash.
- **Reason:** Spec Part 4.4: historical evaluations must never silently change.

---

## Changes made while building the prototype (2026-12-05)

| Decision | What changed, and why |
|---|---|
| TD-09 | Both providers now have a real structured-output mode, so Claude no longer uses a forced tool (current models reject it). See `LLD.md` section 6.2. |
| TD-12 | Plain SQL migrations stay the plan for Supabase. Written on 2026-12-15 (slice 2.1, see TD-25); SQLite still creates its tables from the SQLAlchemy models. |
| TD-13 | The prototype signs its own JWT instead of checking Supabase tokens. The role is still read from the database on every request. |
| A-05 | Temperature 0 is not sent to Claude (the current API rejects it) and is optional for OpenAI (`OPENAI_TEMPERATURE`). |

## Product roadmap decision

The owner accepted the recommended options for OD-28 through OD-40 and D-1 through D-5 for development. The newer account decisions OD-26 and OD-41 through OD-43 govern hosted registration. Keep demo login local. Student code is never executed. No paid runs or production rollout have been performed.
