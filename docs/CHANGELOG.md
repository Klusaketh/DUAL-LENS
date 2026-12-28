# Changelog

## 2026-12-28 · Academy presentation and staging

- Added an isolated, mobile-friendly build of the six-project walkthrough. It bundles its own logo, fonts, icons, scripts, styles and license information.
- Recorded approval to display the Academy name and logo on the website. Certificates remain unbranded.
- Added ignore rules for local review material and generated presentation files.

- Added a staging-only launcher that keeps the API and worker offline until required settings are present. It uses separate restricted logins and the normal hosted startup script.

## 2026-12-28 · Local product work on 2.1

- The public demo, sign-in screen and workspace share the Academy logo. The certificate stays independent. The offline walkthrough uses six sample projects.
- The Insights page now shows criterion ranges and means for each rubric. Only final decisions count. A separate view compares valid evaluator marks with a judge on the same criterion and shows how many cases support each comparison.
- A judge may leave a separate message for the team. Only the released student report contains it. The private reason stays internal.
- Admins can select allowed models before a first job, record prices prospectively and run up to five isolated local repeat checks. Judges may request a separate scripted third opinion after the stored decision qualifies.
- Local claim review checks exact document quotes and displays related source lines for human confirmation. It cannot decide whether a feature works.
- The project list supports date filtering, sorting, pagination, a mobile layout and selected CSV exports within one event. Judges see half-mark validation, a private observation draft and a typed confirmation. Closing an event and releasing results also use typed confirmation.
- Added a temporary demo launcher, two database migrations and a [deployment checklist](DEPLOYMENT_GUIDE.md). Historical entries below describe the original releases.

## [2.1.0] — not released yet — Same limits for things that happen at once, held files, alerts

Local branch `upgrade/security-hardening`, on top of 2.0.0. The updated plan of the team was compared with 2.0 line by line,
and this version closes what was missing. No migration is needed. The 5-mark rule and the final score did not change. There
is one new reason for a judge (`FILE_HELD`). Please confirm [ASSUMPTIONS_AND_OPEN_DECISIONS.md](ASSUMPTIONS_AND_OPEN_DECISIONS.md), section 4.11.

### Fixed
- **PostgreSQL: several uploads at the same moment could go over the limit of 5 files.** They are now counted one after the other.
- **Files from before the virus check:** when `MALWARE_SCAN` was switched on later, documents that were never checked still went to the evaluation. They are now held until the check says that they are clean. If it finds something, no evaluator gets the project, nobody can open the document, and a judge decides from the cleaned text (`FILE_HELD`). If the scanner does not answer, no evaluation starts.
- **An evaluation that is delivered twice** to the worker runs once. Before, the second delivery stopped the first one, and a judge got the project although nothing was wrong. One worker does not do this by itself, but a queue may.
- The security page showed 0 failed logins on a hosted server, although only Supabase can see them. It now shows "Unknown".
- **Similar projects:** the page said that every pair was compared, and showed pairs with nothing to compare as "low". They are now counted
  separately, and a missing comparison says "not compared" instead of "–". That is not the same as 0 %.
- **Similar projects:** two teams that kept the README of the starter project got a high number. Its words do not count any more, also when it
  contains an example password. All texts are now cleaned before they are compared.

### Added
- `processing_manifest.json`: every file of a project with its status, whether the evaluators received it, the reason and the places. For organizers, judges and admins, next to `submission.md`.
- `submission.md` says what is a claim of the team and what our program saw in the files. It never says that something works, because nothing is executed.
- `python -m app.alerts` for a scheduler: writes everything that needs attention into the server log and ends with an error when something is broken. Nothing runs by itself, and no mail service is connected (OD-92).
- The security page shows how long the last test of a backup took, and how many documents were missing. It says "Evaluator A" and "Evaluator B" instead of the names of the companies.
- The log line of a request has the role of the person and the first 8 characters of the ID, still no name and no complete address.
- Tests: no test can reach another computer any more. All refused requests together change no record and no file. The pair 79.5 and 85, and answers that have a total but are incomplete, wrong or from another model.

### Update an existing installation
- Nothing to migrate. Evaluations that wait during the update are closed and started again by the organizer, as after every change of the evidence text.

## [2.0.0] — not released yet — Protected uploads, one evidence text, similar projects

Local branch `upgrade/security-hardening`, on top of 1.2.0. The team still has to confirm the choices in
[ASSUMPTIONS_AND_OPEN_DECISIONS.md](ASSUMPTIONS_AND_OPEN_DECISIONS.md), section 4.10. The code of the 5-mark rule, of
the final score and of the reasons for a judge did not change. One new check can make the answer of an evaluator invalid (`MODEL_MISMATCH`).

### Added: evidence for the evaluators
- **One text for both evaluators.** All readable files of a project are put into `submission.md` with 23 fixed sections: overview, problem, architecture, code, tests, packages and so on. Only fixed rules are used, no AI. Organizers, judges and admins can read and download exactly this text. See [SUBMISSION_PROCESSING.md](SUBMISSION_PROCESSING.md).
- **A list of every file** with its kind, status and reason: read, skipped, unsupported, refused. Files that were not read are no longer invisible.
- The code of a repository is chosen better: README, main files and one file of every kind first.

### Added: similar projects
- **Compare projects** on the Insights tab: finds the same words, copied passages, copied code (also with other names) and identical files inside one hackathon, and shows both places side by side. Text that everybody has, the problem statement and an optional starter project do not count. The organizer can write a note. It never changes a score and starts no review. See [PLAGIARISM_DETECTION.md](PLAGIARISM_DETECTION.md).

### Added: protection
- **Uploads:** name, type and content must fit together. A separate process without keys reads each document, with limits for pages, time and memory. Documents with macros are refused. Refused uploads leave nothing behind.
- **Requests:** limits for size, duration and number of requests. A Content Security Policy on the website blocks foreign scripts.
- **Second login step** with an authenticator app, ready but switched off (`SECOND_FACTOR_ROLES`), only for hosted servers.
- **ZIP files with source code**, ready but switched off (`ZIP_UPLOADS_ENABLED`). Section 4 of [FILE_PROCESSING_SECURITY.md](FILE_PROCESSING_SECURITY.md) is the proposal.
- An answer of another AI model than the configured one goes to a judge (`MODEL_MISMATCH`).

### Added: operation
- **Security page** for admins: failed logins, refused access and uploads, errors of the evaluators, database, storage, worker and the last tested copy. `GET /ready` for the hosting service. A log line for every request, without personal data.
- **Copies:** `python -m app.backup create`, `verify` and `restore`. Only a copy that was restored in a test counts. See [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md).
- An evaluation that hangs is stopped and goes to a judge. One broken evaluation no longer stops the others.
- **Browser tests** of the complete program, a check of all packages for every push, and fixed package versions with fingerprints.

### Changed
- A file that a team removes from its draft is deleted at once, together with its text.
- The privacy notice mentions the comparison and the notes. Teams accept the new version when they hand in.
- Three demo projects now have invented source code. Two of them share one piece on purpose, so the demo shows a similar pair. One contains an invented password that is removed before the evaluation.
- The instructions for the evaluators have three new rules about the structure of the text. Results of older versions keep their version number.
- `GET /reports/hackathons/{id}/similarity` has a new answer. The old one had two numbers for each pair, but not the places behind them.

### Fixed
- **Hosted login:** when somebody else logged in in a second browser tab, the first tab changed to this person too. Every tab now keeps its own login.
- The browser refused to save changes that use `PUT`, because the server did not allow this method for the website.
- The names of files are now also searched for hidden instructions.
- Starting many evaluations at once no longer makes other people wait for a long time.
- A page that cannot be opened has a main heading for screen readers.

### Update an existing installation
- **Make a copy first:** `python -m app.backup create`. The new tool also works with a database of 1.1 or 1.2. [DEPLOYMENT.md](DEPLOYMENT.md), section 7, has the steps and the way back.
- `python -m pip install -r requirements.txt` and `npm ci`.
- SQLite: just start the program. PostgreSQL: `python -m app.database.migrate`.
- A waiting evaluation is closed without a result, because its input was frozen by the older rules. The organizer starts it again.
- New settings, all with safe defaults: `READER_SECONDS`, `READER_MEMORY_MB`, `TRUSTED_PROXIES`, `SECOND_FACTOR_ROLES`, `ZIP_UPLOADS_ENABLED`, `DATABASE_CA_FILE`, `LOG_FORMAT`, `BACKUP_TEST_DATABASE_URL`.

## [1.2.0] — not released yet — Security hardening, phase 1

Local branch `upgrade/security-hardening`, on top of 1.1.0. It is a part of 2.0.0 and was never released alone. [SECURITY_SUMMARY.md](SECURITY_SUMMARY.md) explains the result.

### Added
- **Secrets are removed before the evaluation.** One service removes private keys, API keys, passwords, login tokens, names, e-mail addresses and phone numbers before the evaluation package is frozen. A second check looks at the finished package. If cleaning fails, nothing is sent and a judge decides (`SANITIZATION_FAILED`). Only numbers by kind are stored. The project page tells the organizer when a document contains secrets. No set of rules finds every secret: the summary lists the limits.
- **Logins on the server.** `POST /auth/logout` ends one login or all logins of a person, also from Settings ("Log out on all devices"). A new password ends all logins.
- **Blocking accounts:** an admin can block and unblock an account on the Users page. All its logins end immediately.
- **Audit log:** logins, failed logins, logouts, blocked accounts, refused access, reached limits, downloads and exports. Every entry has an outcome and the ID of the request. A checkpoint on the audit page also finds removed newest entries.
- **Two limited database logins** for the API and the evaluation worker, and `python -m app.database.roles`, which gives them passwords.
- `docs/ACCESS_CONTROL_MATRIX.md`. A test reads it and calls all 71 endpoints as eight different kinds of people.

### Changed
- **The limit of 5 marks is no longer a setting.** A program with another value does not start, and the database refuses such a row.
- The database itself protects submitted projects, their documents, evaluation jobs and released results, and it compares every final result with its decision.
- A public server starts only with an encrypted database connection, an up-to-date schema and a limited database login. The demo login starts only on the own computer or in the own network.
- Organizers see only judges they already work with. New judges join by invitation.
- An admin cannot change a role while the person takes part in a running hackathon.
- Adding a team member that is not possible gives one answer for every reason (`CANNOT_ADD_MEMBER`, before 404 or 409), and a leader has 20 tries per hour.
- An object of somebody else and an unknown ID give the same answer everywhere.
- The privacy notice mentions the log of logins and what is removed before the evaluation. Teams accept the new version when they hand in.
- Keyboard users can scroll wide tables. The dark hover colour of buttons has more contrast.
- `docs/REQUIREMENTS.md`: FR-AUTH-04 now says what the team decided in OD-42 (an accepted invitation gives the judge role).

### Update an existing installation
- **First make a copy of the database.** It is the only way back to version 1.1, see [DEPLOYMENT.md](DEPLOYMENT.md), section 7.
- SQLite: just start the program. New columns, tables and rules are added, and the audit log stays valid.
- PostgreSQL: `python -m app.database.migrate`. Everybody has to log in again once.
- A job that waits in the queue during the update is closed without a result, because its input was frozen by the older rules. The organizer starts it again.
- Remove `SCORE_THRESHOLD` from old settings files if it has another value than 5.

## [1.1.0] — 2026-12-26 — Launch preparation and new design

### Added
- **Judge invitations that work for new people** (OD-42): accepting an invitation gives the judge role. No admin step is needed. An account that belongs to a student team cannot become a judge. Organizers see open invitations, copy the text and withdraw them. Invited judges register without student details.
- **Privacy:** a public notice at `/privacy`, agreement at every hand-in, "Download my data", "Delete my account", and `python -m app.retention` for old documents. See `PRIVACY.md`.
- **Virus check** of uploads with ClamAV, off by default.
- **Progress of a hackathon:** six stages and one next step, from the rubric to the release. All project links are read with one button.
- **Agreement map, ranking with shared places, AI usage and judge reasons** on the new "Insights" tab. Appeals have their own tab.
- Certificates with a QR code, on one landscape page. Dark theme.
- **Going live:** `render.yaml` creates the API server on Render with six questions, `backend/start.sh` runs the API and the worker together on a free plan, and `docs/DEPLOYMENT.md` explains every step.
- The Calibo logo on the website and the login page.

### Changed
- **New design:** the distance between two lenses shows the difference between both totals, to scale, on every project. Dark frame, cool page, one style for all screens.
- **Evaluator B is now orchid instead of violet.** A measurement showed that blue and violet were hard to tell apart (colour difference 12.3, needed 15). The new pair reaches 23.5 and also works for colour-blind readers.
- The home page explains the 5-mark rule with two sliders. The earlier example section is gone.
- The interface says "judge" for the human evaluator. The API and the database keep `evaluator`.
- **GitHub reading:** 2 API requests per project instead of up to 14, an optional token, 20 files instead of 12, chosen from all folders, and more file types: Jupyter notebooks, HTML, C, PHP, SQL, README and others. Every file is checked against its Git hash.
- `POST /submissions/{id}/submit` needs the agreement to the privacy notice.
- A hosted server names every missing setting when it refuses to start, hides the API documentation, and answers 503 when the database is down.
- The report of a hackathon needs the same number of database queries for 5 projects and for 500. The page asks for it every few seconds.
- `lxml` 6.1.0 and `opentelemetry-api` 1.45.2 close known security problems. `pillow` 13.0.0 still has one without a fix.

### Security
- **A password could end up in the address bar.** Whoever pressed "Log in" before the page had finished loading sent the form with GET, so e-mail and password stood in the address and in the browser history. Every form now uses POST, and a test checks it.
- The website sends headers that forbid other sites to show it in a frame.

### Fixed
- The automatic checks on GitHub failed because the public certificate page was missing in the login test.
- On PostgreSQL, the slower of two judges who finalize together got `INVALID_STATE` instead of `ALREADY_FINALIZED`.
- `.env.example` allowed port 3000, but the website runs on 3100, so nobody could log in after copying it.
- A new evaluation worker stopped with an error while the old one was still running, which can cancel a deployment. It now waits and takes over. A worker that is stopped finishes its running evaluation first.
- The hackathon page sometimes stopped updating right after "Start evaluation".
- On phones, a long e-mail address made the student page wider than the screen.
- Accessibility: the search button, the 404 page, and the score lists and headings of the decision page work with screen readers.
- The warning about hidden instructions names the place in plain words, for example "report.pdf, page 3: asks for a score".

## Pilot features

Added workspace event linking, opt-in participation certificates, printable verification pages, per-model cost estimates and hosted startup checks.

## Product preview

- Added student profiles, hosted auth and storage options, workspace requests, approval and judge invitations.
- Added bounded source snapshots, masked text, BM25 retrieval, missing evidence review and source inspection.
- Added event metrics, ranked results, advisory similarity, appeals and rubric draft recovery.
- Added worker mode, SQLite compatibility columns, isolated PostgreSQL test templates and CI configuration.
- See PRODUCT_PREVIEW.md for launch gaps.

All notable changes to Dual Lens (Team Deep Spark).

## [Unreleased]

### Added — Phase 2 slices 2.3 and 2.5 (2026-12-16)
- **Registration deadline** (2.3): optional per hackathon, never after the submission deadline. Teams are created and members added until then; projects can still be submitted until the submission deadline. Without one, teams form until the submission deadline, as before.
- **Organizer manages teams** (2.3): new "Teams" tab on the organizer's hackathon page with every team, its members and the state of its project. Before the registration deadline the organizer can remove a member (with a confirmation), but never the leader and never after the team has submitted. Recorded as `TEAM_MEMBER_REMOVED`.
- **New project fields** (2.5): problem addressed, proposed solution, tech stack. Optional, locked after submitting like the rest. Both AI evaluators receive them inside the student-written part of the prompt (rule 10: data, not instructions), and the prompt-injection scan covers them. The prompt version changes with the template.
- **File categories** (2.5): presentation, documentation or supporting material, chosen before the upload and changeable while the project is a draft.
- **Team history** (2.5): students see what their team did (team, members, draft, files, submit, reopen), newest first. Evaluation, verification and review events are never shown.
- 2.4 (criterion weight) needed no change: the rubric table already shows each criterion's share as a bar and a percentage.
- Migration `0009_registration_and_submission_fields.sql`; 12 new tests in `tests/test_phase2.py`; API specification updated.

### Changed — AI SDKs load only when needed (2026-12-16)
- `openai` and `anthropic` are imported only when a real request is made. Mock mode, and every test that does not call a fake provider, no longer loads them. This also made 252 tests runnable while Windows Smart App Control was blocking `jiter`.
- Two tests compared SQLite-only details (an error text and `typeof()`); they now check the PostgreSQL equivalent when they run there.

### Added — Phase 2 slice 2.1: PostgreSQL schema (2026-12-15)
- `supabase/migrations/0001` … `0008`: enum types, all 20 tables with the same columns, constraint names and indexes as the models, the PostgreSQL versions of every SQLite trigger (append-only tables, frozen evaluations and reviews, immutable approved rubrics, team-hackathon match, human score ≤ maximum), `TRUNCATE` refused on append-only tables, a check that criteria add up to the total on approval, and RLS on every table with no policies yet (direct access with a Supabase user token sees nothing).
- `backend/app/database/migrate.py`: `python -m app.database.migrate` applies the migrations once each and refuses an applied file that was edited later (TD-25).
- Tests run on PostgreSQL when `TEST_DATABASE_URL` points to a local server; each test gets a fresh copy of a migrated template database. New `tests/test_postgres_schema.py` (16 tests): schema equals the models, RLS everywhere, triggers, the exact-5 threshold inside the database, the migration runner.
- `psycopg[binary]==3.3.10` added to `requirements.txt`. README: how to use PostgreSQL.

### Changed
- `audit_logs.sequence_no` is `BigInteger` in the model, as in the design.
- `tests/conftest.py` imports the web app only inside the `client` fixture, so database-only tests do not load the AI SDKs.
- The audit tamper test removes the triggers with PostgreSQL syntax when it runs there.

### Known problem (solved 2026-12-16)
- On 2026-12-15 Windows Smart App Control blocked `jiter` (used by the `openai` and `anthropic` SDKs) on the development laptop. It was not bypassed. On 2026-12-16 the same file loaded again (Smart App Control still on), and all tests ran; see `TEST_RESULTS.md` 1.1.

### Changed — no search for students (2026-12-07)
- Team decision: the student workspace has only "My hackathons" and "Settings", so the search bar and the command palette (`Ctrl K`) were only clutter there. Students no longer see the search bar, `Ctrl K` opens nothing, and the keyboard-shortcuts list leaves the palette out. Organizers, judges and admins keep both.
- Files: `frontend/components/Shell.tsx`, `frontend/components/ShortcutsDialog.tsx`, `docs/UX_IMPLEMENTATION.md`.
- Checked: type check clean, 26 frontend unit tests passed, the dev server compiles the student page without errors. Not yet checked by eye in a browser.

### Changed — project rules published (2026-12-05)
- New `docs/PROJECT_RULES.md`: the ten rules that must never break, the mandatory tests and how each phase is done, in one public file. Listed in the README documentation table.
- References to the rules in `ASSUMPTIONS_AND_OPEN_DECISIONS.md`, `AUDIT_AND_IMPLEMENTATION_PLAN.md`, `UX_IMPLEMENTATION.md` and this changelog now point to `PROJECT_RULES.md`.
- Local tool configuration files are no longer tracked in the repository.
- No application code was changed.

### Decided — Phase 2 accounts and roles (2026-12-05)
- OD-26: Supabase Auth for sign-up, e-mail confirmation, password reset and sessions. The prototype login is removed when it is replaced.
- OD-27: move from SQLite to Supabase PostgreSQL (migrations, triggers, RLS) in Phase 2.
- New OD-41 to OD-43: organizers request access at sign-up and an admin approves; judges are invited by an admin or by an organizer for their own hackathons; students give roll number, institution, department and year.
- Recorded in `ASSUMPTIONS_AND_OPEN_DECISIONS.md` (section 4.7) and `TECHNICAL_DECISIONS.md` (TD-13, TD-21 to TD-23).
- No application code was changed. Phase 2 code waits for a Git repository, a Supabase project with keys and a custom SMTP e-mail provider.

### Added — UX upgrade Phase 1: application frame (2026-12-05)
- `docs/UX_IMPLEMENTATION.md`: audit of the frontend against the 20 requested UX patterns, an honest status for each, a plan for phases 2–4, and the open decisions D-1 … D-5.
- Command palette (`Ctrl K` / `⌘ K`, or the search button in the top bar): pages and actions of the own role, and search in the hackathons, projects and pending reviews the role may open. Keyboard: arrows, `Enter`, `Esc`.
- Collapsible sidebar (button or `[`), remembered in the browser.
- Keyboard shortcuts `?` (list of shortcuts), `/` (search field of the page), `[` (sidebar). Single keys do nothing while typing.
- Arrow keys, `Home` and `End` in the account and row menus.
- Branded 404 page, an error page for a page that crashes, and a last-resort error page.
- Error states that say what went wrong (offline, server not reachable, timeout, server error, no permission, not found), offer "Try again" only when it can help, and show the request reference of server errors.
- Offline bar. When a login ends, a dialog asks for the password without leaving the page.
- 13 frontend unit tests for the search ranking and the error messages (26 in total).
- Screenshots 11–19 in `docs/screenshots/`.

### Fixed — UX upgrade Phase 1
- Live updates stopped for good after one failed request. They now retry with growing pauses (4 s up to 30 s) and resume when the network or the login comes back.
- An ended login sent the user to `/login` at once and lost everything typed on the page.
- An older answer from the server could replace a newer one (for example in the user search).
- Pages whose data failed to load showed a line of red text without a retry or a way back.
- "New hackathon" did not open its dialog when the Hackathons page was already open.
- `Ctrl K` right after `Esc` sometimes closed the palette instead of opening it (found by the browser checks: 10 of 25 tries failed; 25 of 25 after the fix).
- Requests now stop after 30 seconds (uploads after 2 minutes) instead of waiting forever.

### Not changed — UX upgrade Phase 1
- Backend, database and API contract. Verification rules, scores, finalization and the audit log are untouched.

### Added — Master prompt Phase 1: audit and architecture (2026-12-05)
- `docs/AUDIT_AND_IMPLEMENTATION_PLAN.md`: feature status of the prototype against the 30 sections of the *Complete Product Implementation Master Prompt*, technical debt (T-01 … T-12), target architecture, phase plan 2–9, and the 17 mandatory test cases mapped to existing tests.
- `docs/ASSUMPTIONS_AND_OPEN_DECISIONS.md` section 4.6: open decisions OD-26 … OD-40 raised by the master prompt, each with options and a recommendation. **None is approved yet.** OD-35 (running student code) conflicts with `PROJECT_RULES.md` rule 10.
- Baseline test run before any change: 281 backend tests passed, 13 frontend tests passed, type check clean.

### Fixed
- README: the link to the local frontend said `locanplhost` instead of `localhost`.

### Not changed
- No application code was changed in this phase.

### Added — Website and redesign
- Public website at `/`: hero with the "two paths, one result" figure, the problem, the approach, a four-stage process, an interactive example of the 5-mark rule, capabilities with interface previews, trust and accountability, and a closing call to action. It needs no login; all application pages still do.
- New application pages, all built on existing endpoints: Submissions, Evaluations, Human reviews, Rubrics, Reports and Settings (change the own name with `PATCH /users/me`).
- Navigation per role: organizers, admins, evaluators and students see only the pages their permissions allow.
- Two frontend unit tests for the exact mean of score strings (13 frontend tests in total).
- `docs/screenshots/`: the website, the login and the main application screens.

### Changed
- Complete visual redesign: warm light theme (#F7F7F3), Geist with Geist Mono for technical labels, thin rules instead of heavy boxes, evaluator A always blue and B always violet with a letter mark.
- The automatic verification is shown as an equation: A − B = difference, compared with the 5-mark limit. The comparison sign repeats the decision stored by the engine; the browser decides nothing.
- Criterion-wise comparison as a table with an A-left, B-right bar for every criterion; flagged criteria are highlighted and open by default.
- The review workspace separates "Automatic verification" from "Human decision", and an audit trail marks each step as Team, AI, Automatic or Human.
- Login page redesigned in the same identity (the previous lens scene is gone). Login, "remember my email" and the mock-mode banner work as before.
- The team name is no longer shown anywhere in the website or the application.

### Removed
- The large animated verification lens (`frontend/lens/`), the `/lens-preview` test page, the count-up numbers and the earlier login scenes. Its tested state logic moved to `frontend/evaluations/progress.ts`.

## [0.2.0] — 2026-12-05 — Working prototype

### Added
- Backend (FastAPI, SQLAlchemy, SQLite): login, roles and ownership checks, hackathons, teams, versioned rubrics, submissions, document processing, two independent AI evaluators, output validation, deterministic verification, human review, reports, hash-chained audit log.
- AI adapters for OpenAI and Claude with structured output, and a mock mode with scripted answers.
- Frontend (Next.js, Tailwind) for students, organizers, evaluators and admins.
- Seed command with 4 demo accounts and 6 demo submissions that cover both decision paths.
- 281 automated tests (results in `docs/TEST_RESULTS.md`).
- `docs/PROTOTYPE_NOTES.md`: every simplification and how to upgrade it.

### Changed
- OD-01 to OD-25 are approved for the prototype.
- LLD, database and API documents now list every difference to the code.
- Claude uses the structured-output setting instead of a forced tool, and no temperature.

### Not done
- Supabase (PostgreSQL, Auth, Storage, RLS), SQL migrations, deployment.
- No evaluation with real AI models was run. The adapters were tested against fake servers only.

## [0.1.0] — 2026-12-04 — Phase 0 and Phase 1 (documentation only)

### Added
- Repository skeleton following spec Part 20 (empty folders, no code).
- `docs/ASSUMPTIONS_AND_OPEN_DECISIONS.md`: repository inspection result, assumptions A-01–A-10, open decisions OD-01–OD-25.
- `docs/REQUIREMENTS.md`: functional requirements (AUTH, HACK, TEAM, SUB, DOC, RUB, EVAL, VER, REV, AUD, REP, ADM), NFR-01–NFR-16, user stories, exclusions.
- `docs/HLD.md`: architecture, technology justification, component responsibilities, 6 Mermaid diagrams.
- `docs/LLD.md` (initial): module list, adapter design, orchestrator, verification and scoring algorithms, state machine, idempotency, planned test cases, class and 3 sequence diagrams.
- `docs/DATABASE_DESIGN.md`: 19 tables (spec's 15 + 4 justified additions), ER diagram, constraints, RLS summary, migration plan.
- `docs/API_SPECIFICATION.md`: v1 REST endpoints with roles, schemas, errors and examples.
- `docs/TECHNICAL_DECISIONS.md`: TD-01–TD-20.
- `README.md` with team information.

### Not done (by design)
- No application code, migrations, tests or deployment. Waiting for team approval of open decisions.
- All Mermaid diagrams were rendered with Mermaid CLI to check their syntax. This checks the diagrams only; no application tests exist yet.
