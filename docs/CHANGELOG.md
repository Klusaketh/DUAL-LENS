# Changelog

All notable changes to Dual Lens (Team Deep Spark).

## [Unreleased]

### Added — AI insights upgrade (2026-12-12)
- Decisions: the team approved the recommendations of OD-28 … OD-40 and UX D-1 … D-5 (`ASSUMPTIONS_AND_OPEN_DECISIONS.md`, TD-25 … TD-29).
- **Blind evaluation (OD-30):** member names, e-mails, roll numbers, the team name and institution names listed by the organizer are replaced with `[MEMBER_1]`, `[TEAM]`, `[INSTITUTION]` before any text reaches an AI model. Judges see an anonymous code (`DL-03`) instead of the team. New "Blind evaluation" card in the organizer's setup tab.
- **Evaluator C, advisory third opinion (OD-34):** after a submission was sent to a human, a third company's model (any OpenAI-compatible endpoint, configured with `ADVISORY_*`) evaluates the same frozen package. Shown in teal next to A and B; it never finalizes, never changes the decision and is not counted in reports.
- **Public GitHub repositories (OD-28):** read at one fixed commit right after submitting, in memory, with size and file limits; never cloned or run. The files go to both models as `repo/…` segments. The demo link gets one SSRF-safe reachability check. New "Repository and demo" card with the file list and a file viewer. `REPOSITORY_MODE=mock` uses built-in demo repositories.
- **Repository red flag (OD-33 b):** a repository link whose code could not be read adds `REPOSITORY_NOT_READABLE`, so a human decides (verification engine 1.1.0).
- **Similarity check (OD-37):** new "Similarity" tab for organizers and admins: document similarity (TF-IDF), code similarity (5-token sequences) and word-for-word passages, labelled "for investigation, not proof".
- Demo data: four projects have repository links (one answers "not found"), one document names its team and member, one names an institution that is hidden from the AI.
- 46 backend tests (327 in total). Screenshots 20–23.

### Changed — AI insights upgrade
- The system prompt explains placeholders and `repo/` files (the prompt version changes automatically).
- `httpx` moved from the test packages to the runtime packages.

### Not changed
- Rule 10: uploaded or repository code is never executed (OD-35 a). The 5-mark rule, the mean of A and B and human review work as before.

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
