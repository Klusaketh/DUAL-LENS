# Changelog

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
