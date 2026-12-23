# Dual Lens — Audit and Implementation Plan

| Item | Value |
|---|---|
| Date | 2026-12-05 |
| Input | *Dual Lens — Complete Product Implementation Master Prompt* (30 sections, 9 phases), called "the master prompt" below |
| Phase | Master prompt Phase 1: audit and architecture |
| Status | **Done. Waiting for team approval before Phase 2.** |

## 1. Purpose

The master prompt asks us to turn the prototype into a production-ready platform. Before any code changes, this document records:

1. what the prototype already does, checked in the code and by running the tests;
2. where the master prompt conflicts with decisions the team already approved, or with the rules in `PROJECT_RULES.md`;
3. a phase-by-phase plan, and which decisions the team must make before each phase.

No application code was changed in Phase 1.

## 2. How the audit was done

- Read every document in `docs/`, every backend model, service, AI adapter and endpoint, and the frontend shell, pages, components and design tokens.
- Ran the existing tests on 2026-12-05:

| Suite | Command | Result |
|---|---|---|
| Backend | `.\.venv\Scripts\python -m pytest` (in `backend`) | **281 passed** in 44.8 s |
| Frontend unit tests | `npm.cmd test` (in `frontend`) | **13 passed** |
| Frontend type check | `npm.cmd run typecheck` | no errors |

- Tools on the development laptop: Python 3.11.9, Node 24.19, Git. **Not installed:** Docker, PostgreSQL (`psql`), Supabase CLI. PostgreSQL can therefore only be tested against a Supabase cloud project, or after installing PostgreSQL locally.
- **Not checked** (not possible yet): calls to real AI providers, PostgreSQL, deployment.
- The project folder is **not a Git repository**. There is no history to go back to if a change goes wrong (see T-11).

## 3. What exists today

### 3.1 Architecture

```
Browser (Next.js 16, port 3100)
   |  JSON + login token
   v
FastAPI backend (port 8000) ---- SQLite file + private upload folder
   |-- app/api/v1/     44 endpoints, role and ownership checks on every one
   |-- app/services/   documents, validation, verification, review, reports, audit
   |-- app/ai/         Evaluator A (OpenAI), Evaluator B (Claude), mock mode
   '-- app/models/     20 tables (19 designed + 1 prototype-only login table)
```

The two AI evaluators get one frozen input package (SHA-256 hash), are called separately and never see each other's output. A plain-Python engine decides; the database refuses impossible results (one final result per submission, "eligible" only when the difference is at most the threshold, approved rubrics and audit rows cannot be changed).

### 3.2 Feature status against the master prompt

**Done** = works and has tests. **Partial** = some of it works. **Not started**. **Conflict** = would break an approved decision or a `PROJECT_RULES.md` rule, so the team must decide first.

| § | Feature | Status | What exists | What is missing |
|---|---|---|---|---|
| 3 | Accounts and roles | Partial | Login, logout, 4 roles read from the database on every request, role matrix tests, admin changes roles, user edits own name | Registration, password reset, real sessions (refresh, revocation), Supabase Auth. Demo accounts share one password |
| 4 | Hackathon management | Partial | Create, edit (until evaluation), submission deadline, status draft → open → closed → evaluating → completed, teams list, judge assignment, progress counts | Registration deadline, organizer manages participants and teams |
| 5 | Rubrics | Done | Criteria with description, guidance, scoring bands and maximum marks; draft editing; approval; versions locked by trigger and hash; every evaluation records the version | Separate weights (see interpretation I-02) |
| 6 | Submissions | Partial | Title, description, GitHub and demo URL (https only), team, PDF/DOCX/PPTX upload (5 × 15 MB) checked by content, private storage, status, reopen | Problem statement, proposed solution, tech stack fields; file categories (presentation, documentation, supporting); history view for the team |
| 7 | Document processing and RAG | Partial | Text from PDF pages, DOCX paragraphs and tables, PPTX slides and notes; scanned PDFs detected; prompt-injection defenses | GitHub reading (store-only by OD-20), chunking of long segments, retrieval per criterion, embeddings. Long submissions are cut at 200 000 characters (OD-13) |
| 8 | Evidence-based scoring | Partial | Per criterion: score, maximum, reason, quotes with file and page/slide/paragraph; every quote checked against the extracted text (≥ 90 % match); invented quote → evaluation invalid → human | Evidence from code (file path and lines); explicit "insufficient evidence" per criterion; demo observations |
| 9 | PPT / GitHub / demo cross-check | Not started | — | Everything |
| 10 | Dual AI evaluation | Done in code, **never run with real models** | Structured output for both providers, provider and model ID set by the adapter (never by the model), raw response, tokens, latency, retries, strict validation | A first real run (Phase 4) |
| 11 | Criterion-wise comparison | Done | Table with A and B per criterion, difference, both explanations, evidence, flag when a criterion differs by more than 25 % of its maximum (OD-09) | — |
| 12 | Verification engine | Done | All master prompt rules, inclusive threshold, `Decimal`, totals recalculated, mean stored exactly, `aggregation_method` and `engine_version` stored | Policy chosen in code, not in settings (only the threshold is a setting) |
| 13 | Human review | Done | Assigned list, side-by-side comparison, evidence viewer, criterion scores, justification (≥ 30 characters), finalize once, conflict-of-interest block, audit trail | Red-flag panel, demo notes |
| 14 | Blind evaluation | Partial | Names, e-mails and student IDs from our database are never sent to the AI (OD-21) | Names written inside documents are sent; no anonymous codes; judges see team names |
| 15 | Red flags | Partial | Scanned/empty/unreadable files, suspected prompt injection, failed evaluations are shown | No red-flag list, link checks, claim mismatches |
| 16 | Third AI model | Not started | — | Everything |
| 17 | Similarity checker | Not started | — | Everything |
| 18 | AI dashboard | Partial | Submissions, completed evaluations, pending reviews, average final score, status chart, A-vs-B chart, recent activity; all from real records | Agreement percentage, average duration, model usage, cost, red-flag counts. Metrics are computed in the browser from one request per hackathon |
| 19 | Cost-aware model selection | Partial (data only) | Tokens, latency and retry count stored on every evaluation | Price table, cost estimate, failure rate view, model choice per hackathon |
| 20 | Consistency testing | Not started | — | Everything |
| 21 | Automatic code testing | **Conflict** | — | Breaks `PROJECT_RULES.md` rule 10 (see OD-35) |
| 22 | Student feedback | Partial | After release: final score, final criterion scores, strengths and recommendations (OD-16) | Missing-evidence notes, criterion-wise suggestions linked to evidence |
| 23 | What-if simulator | Not started | — | Everything |
| 24 | Bias monitoring | Not started | — | Everything |
| 25 | SaaS UX patterns | Partial | Persistent sidebar, mobile drawer, skeleton loaders on some pages, filters on 3 lists, confirm dialogs, keyboard-navigable tabs, reduced motion, skip link | Command palette, shortcuts, 404 page, error boundaries, autosave, debounce, bulk actions, one reusable table, onboarding, optimistic updates |
| 26 | Design system | Done | Warm `#F7F7F3` canvas, charcoal ink, cobalt `#315CEB`, violet `#7765B8`, Geist, thin rules, focus rings | Keep it; extend only |
| 27 | Database and API | Partial | 20 tables with constraints and indexes; SQLite triggers; API documented in `API_SPECIFICATION.md` and at `/docs` | PostgreSQL migrations, PostgreSQL triggers, RLS, tables for the new features |
| 28 | Testing | Partial | 281 backend + 13 frontend tests, mocked providers only | See section 8 |

### 3.3 Strengths to keep

- The rule-critical code is small, pure and well tested: `verification_engine.verify()` has a test over every pair of totals, and the database refuses results the engine would never produce.
- Provider code (`app/ai/`) and decision code (`app/services/`) are separate, and a test checks it.
- One frozen input package with a hash proves both models saw the same input.
- The audit log is hash-chained and has a "check the chain" endpoint.
- The visual design already matches §26 of the master prompt.

## 4. Technical debt and risks

| ID | Item | Why it matters | When |
|---|---|---|---|
| T-01 | Real AI never called; adapters tested against fake servers only | Real outputs may fail the evidence check often (OD-08) | Phase 4 |
| T-02 | SQLite only, tables created from the models, no SQL migrations, triggers SQLite-only, code never run on PostgreSQL | Migrations and RLS are deliverables; embeddings need pgvector | Phase 2 (OD-27) |
| T-03 | Prototype login: one shared demo password, our own JWT in `sessionStorage`, no revocation | Must never go on the internet | Phase 2 (OD-26) |
| T-04 | Background work runs inside the web process (OD-01); one server assumed; rate limiter in memory | Repository reading and retrieval make jobs longer | Review in Phase 3; Celery when needed |
| T-05 | Dashboard numbers computed in the browser, one report request per hackathon | Slow with many hackathons; cost and usage need server-side sums | Phase 6 |
| T-06 | PyMuPDF has an AGPL or commercial licence | Matters if the product is sold or kept closed | Before production |
| T-07 | No malware scan (OD-19) | Judges download student files | Before production |
| T-08 | Frontend has unit tests only; mobile layout checked by screenshots only | Master prompt test 17 | Phase 8 |
| T-09 | The engine test covers "Model A missing" but not "Model B missing" (B is tested as *failed*) | Master prompt test 5 | Phase 5 (small) |
| T-10 | README link typo `locanplhost` | Broken link | **Fixed in Phase 1** |
| T-11 | The folder is not a Git repository | No history, no rollback, no review during a large change | **Done**: GitHub repository Klusaketh/DUAL-LENS |
| T-12 | Long submissions are cut at the end (OD-13) | Evidence late in a long document is lost | Phase 3 (OD-29) |

## 5. Conflicts and new decisions

Some requests in the master prompt change decisions the team approved (OD-01 … OD-25) or break a rule in `PROJECT_RULES.md`. They are **not resolved here**. Each one is listed in `ASSUMPTIONS_AND_OPEN_DECISIONS.md` section 4.6 with options and a recommendation.

| ID | Topic | Changes | Recommendation (short) | Needed before |
|---|---|---|---|---|
| OD-26 | Registration, password reset, sessions | TD-13 timing | Supabase Auth; self-registration creates students only | Phase 2 |
| OD-27 | Move to PostgreSQL (Supabase) | OD-03 timing | Now, before new tables are added | Phase 2 |
| OD-28 | Read GitHub repositories, check demo links | OD-20, A-03 | GitHub REST API read-only; demo: reachability check only | Phase 3 |
| OD-29 | Which text the models receive (RAG) | OD-13 | Send all when it fits; above the limit, select chunks per criterion by keyword search | Phase 3 |
| OD-30 | Blind evaluation | OD-21 | Replace known names in the text; judges see anonymous codes | Phase 3 |
| OD-31 | Criterion without evidence | OD-08, prompt rule 5 | Allowed only with score 0, and it sends the submission to a human | Phase 4 |
| OD-32 | Finding feature claims in slides | new | Separate AI step, checked like evaluator output, never sees scores | Phase 5 |
| OD-33 | Do red flags change the decision? | verification rule | A short fixed list forces human review; the rest is display only | Phase 5 |
| OD-34 | Third AI model | A-04, TD-02 | Advisory only: never finalizes | Phase 7 |
| OD-35 | Running student code | **`PROJECT_RULES.md` rule 10** | Keep rule 10; do not build | Phase 7 |
| OD-36 | Cost estimates and model choice | OD-04 | Admin price table, labelled "estimate"; model locked per hackathon | Phase 6–7 |
| OD-37 | Similarity checking | new | Same hackathon only, organizers and admins only, "not proof" | Phase 7 |
| OD-38 | Consistency testing | new | Admin only, cost shown first, at most 5 repeats, never official | Phase 7 |
| OD-39 | Bias monitoring | new | AI vs human scores; no demographic data | Phase 7 |
| OD-40 | Student feedback | OD-16 | Built by code from verified data; no new AI call | Phase 6 |

### Interpretations used unless the team objects

| ID | Master prompt says | How we read it |
|---|---|---|
| I-01 | Role "Judge" | The existing `evaluator` role. The interface says "Judge"; the database value stays `evaluator`, so no data or test has to change. |
| I-02 | Rubric "weights where applicable" | The maximum marks of a criterion are its weight, because every rubric totals 100 (A-01). No second weight field: two numbers for the same thing could disagree. |
| I-03 | "Tier-based UI indicators" (§25.14) | Dual Lens has no paid tiers. The same badge pattern is used for what exists: mock or real mode, role, status. |
| I-04 | Referral pages (§25.16) | Not on the roadmap, so not built (the master prompt allows this). |
| I-05 | "Demo observations" as evidence | An AI model cannot use a live demo. A judge writes a demo note on a criterion during review. The automatic check only reports whether the link answers. |
| I-06 | What-if simulator (§23) | Runs in the browser only and saves nothing. Only "Finalize" in the review workflow creates a result. |

## 6. Target architecture

The rules in `PROJECT_RULES.md` do not change. New steps are added **before** the frozen package (so both models still get identical input) and **after** verification (so they only add information for humans).

```
Submission: documents + GitHub URL + demo URL
  1. Ingest      extract document text (exists) · read repository files [OD-28] · check demo link [OD-28]
  2. Anonymise   replace known names and IDs [OD-30]
  3. Index       chunks with source locations · select evidence per criterion [OD-29]
  4. Claims      claims in slides vs code found [OD-32] -> red flags
  5. Freeze      ONE input package + hash                       (unchanged rule 1)
  6. Evaluate    Evaluator A and Evaluator B, separately         (unchanged rule 1)
  7. Validate    each on its own: schema, totals, quotes in documents AND code
  8. Verify      plain Python: both valid AND |A - B| <= 5 AND no blocking flag [OD-33]
  9. Route       auto-finalize (mean)  |  judge (+ optional advisory third opinion [OD-34])
```

### 6.1 Where new code goes

| Module | Folder | Purpose |
|---|---|---|
| `repository_reader.py` | `app/services/` | Read a public GitHub repository at one commit: file list and allowed text files, with size limits. Never executes anything. |
| `link_checker.py` | `app/services/` | One safe reachability check of the demo and repository URLs |
| `anonymizer.py` | `app/services/` | Replace known identities with placeholders |
| `retrieval.py` | `app/services/` | Chunking and evidence selection per criterion |
| `claim_checker.py` | `app/services/` | Match claimed features with code evidence |
| `red_flags.py` | `app/services/` | Collect red flags from all steps in one place |
| `similarity.py`, `usage_service.py` | `app/services/` | Phase 7 |
| `claim_extractor.py`, third evaluator | `app/ai/` | Only if OD-32 and OD-34 approve them. Provider code stays in `app/ai/` (rule 8) |

### 6.2 Data changes (proposed; final after the decisions)

| Change | Phase |
|---|---|
| SQL migrations for the current 20 tables in `supabase/migrations/`, PostgreSQL versions of the triggers, RLS policies | 2 |
| `users` linked to Supabase `auth.users`; `prototype_credentials` removed | 2 |
| `hackathons.registration_deadline` | 2 |
| `submissions`: `problem_statement`, `proposed_solution`, `tech_stack`; `submission_files.category` | 2 |
| `repository_snapshots` (URL, commit SHA, status), `repository_files` (path, language, size, text) | 3 |
| `link_checks` (URL, kind, time, HTTP status, outcome) | 3 |
| `document_chunks` (source, location, text; optional embedding later) | 3 |
| `evidence_references`: `source_kind` (document, repository, judge note), `path`, `line_start`, `line_end` | 4 |
| `feature_claims`, `red_flags` | 5 |
| `model_prices` | 6–7 |
| `similarity_results`, `consistency_runs` | 7 |

"Model usage" is **not** a new table: every evaluation already stores provider, model, tokens, latency and retries. Usage and cost are computed from those rows plus `model_prices`, so the same numbers are never stored twice.

## 7. Phase plan

Each phase follows `PROJECT_RULES.md`: explain → list files → build → run tests → update docs and changelog → summarise → **ask for approval**. Large phases are built in slices; each slice is tested before the next starts.

### Phase 2 — Accounts, hackathons, rubrics, submissions

*Needs:* OD-26, OD-27; a Git repository (T-11); a Supabase project if OD-26/27 (a) are approved.

| Slice | Work | Tests |
|---|---|---|
| 2.1 | SQL migrations for the current tables, PostgreSQL triggers, RLS; run the whole suite on PostgreSQL | Existing 281 tests on PostgreSQL; triggers refuse changes; RLS denies direct access. **Done 2026-12-16:** migrations, runner, triggers and RLS; the whole suite passes on PostgreSQL (309 tests, `TEST_RESULTS.md` 1.1). Not yet applied to a Supabase project |
| 2.2 | Supabase Auth: sign-up as student, e-mail confirmation, password reset, logout, session refresh; backend checks Supabase tokens; prototype login removed; profile page | Token checks with a test signing key; role always from our table; registration cannot choose a role |
| 2.3 | Hackathons: registration deadline (teams until then, submissions until the submission deadline); organizer view of participants and teams, remove a member before the deadline | Deadline rules; only the owner manages teams. **Done 2026-12-16** (never the leader, never after the team submitted) |
| 2.4 | Rubrics: show criterion share (maximum marks ÷ 100) as the weight (I-02) | — (display only). **Already existed**: the rubric table shows a weight bar and percentage |
| 2.5 | Submissions: new fields, file categories, team history view from the audit log (internal events hidden) | Fields saved and locked after submit; students never see internal events. **Done 2026-12-16** (the new fields go into the AI package as student data) |

### Phase 3 — Documents, repositories, retrieval, anonymisation

*Needs:* OD-28, OD-29, OD-30; optional read-only GitHub token.

Repository reader (public repositories, pinned commit, allowed extensions, size and file-count limits, no cloning or execution); safe link checker (https only, public IP addresses only, every redirect checked, short timeouts); chunking with locations (pages, slides, files and line ranges); evidence selection per criterion, frozen into the package; anonymiser.

*Tests:* broken GitHub URL (master prompt test 10), unreachable demo (test 11), private-network URL refused, very large repository limited, both models still receive identical chunks, quotes from redacted text still verify.

### Phase 4 — Dual AI with evidence from documents and code

*Needs:* OD-31; API keys, model IDs (OD-04) and a budget from the team.

Output schema and prompt v2 (quotes may cite a repository file and lines; "insufficient evidence" per OD-31); the validator checks code quotes against the repository snapshot; first real runs on 2–3 submissions the team owns; measure how often quotes are not found. Results go into `TEST_RESULTS.md` exactly as they happen.

### Phase 5 — Cross-checking, red flags, verification, judge workspace

*Needs:* OD-32, OD-33.

Claims list and claim-to-code matching with the five statuses of §9; `red_flags` table shown to organizers and judges; engine v1.1 only if OD-33 adds rules (`engine_version` changes, old tests stay); judge workspace: red-flag panel, demo notes, what-if simulator (I-06); the missing "Model B gave no response" test (T-09).

### Phase 6 — Dashboards, feedback, reports

*Needs:* OD-40; OD-36 for cost figures (without prices, the dashboard shows tokens only and says so).

One server-side metrics endpoint (all numbers from database rows; unavailable or estimated values labelled); agreement percentage, average evaluation time, model usage, red-flag counts; student feedback per OD-40; criterion-level reports.

### Phase 7 — Optional advanced features

*Needs:* OD-34 … OD-39. Each feature is a separate slice; the team can drop any of them.

Advisory third model · similarity reports · price table and model choice per hackathon · consistency runs · bias monitoring · code execution only if OD-35 changes rule 10.

### Phase 8 — UX patterns, responsiveness, refinement

Command palette (Ctrl+K) and shortcuts with a help dialog (?); custom 404 and error boundaries; one reusable data table (sort, filter, select, bulk actions); debounced search; autosave of drafts; optimistic updates where safe (**never** for finalization or evaluation start); onboarding checklist per role; empty states; typed confirmation for destructive or irreversible actions; browser tests at phone, tablet and desktop widths (master prompt test 17). New screens in earlier phases already follow these patterns where they apply; Phase 8 makes them consistent everywhere.

### Phase 9 — Testing, security review, deployment

Full suite on PostgreSQL; security review; RLS tests; dependency audit; PyMuPDF licence and malware scan decisions (T-06, T-07); deployment to Vercel and Render with the team's accounts; `DEPLOYMENT_GUIDE.md`; final report with screenshots and a completed / partial / pending list that separates real, mock and planned features.

## 8. Mandatory test cases (master prompt §28)

| # | Case | Covered today by | Status |
|---|---|---|---|
| 1 | Matching AI scores | `test_tc_int_01_agreement_is_finalized_automatically`, TC-VER-02 | Covered |
| 2 | Exactly 5 marks apart | TC-VER-03 (80 vs 85 → eligible, final 82.5), TC-VER-07, TC-VER-08 | Covered |
| 3 | 6 marks apart | TC-VER-04 (79 vs 85 → human) | Covered |
| 4 | No response from Model 1 | TC-VER-10 | Covered |
| 5 | No response from Model 2 | TC-VER-11 (*failed*), `test_tc_int_03_provider_timeout_goes_to_a_human` | Partly: add an explicit "missing" case (T-09) |
| 6 | Invalid score | TC-VAL-05, TC-VAL-06, `test_invalid_output_is_never_finalized_automatically` | Covered |
| 7 | Incomplete criterion evaluation | TC-VAL-02 | Covered |
| 8 | Rubric version mismatch | TC-VAL-08, TC-VER-15 | Covered |
| 9 | Missing evidence | TC-VAL-09, TC-VAL-10 | Covered (extended by OD-31) |
| 10 | Broken GitHub URL | — | Phase 3 |
| 11 | Unreachable demo URL | — | Phase 3 |
| 12 | Human review and finalization | `test_tc_int_02_disagreement_is_decided_by_a_human`, TC-INT-06 | Covered |
| 13 | Unauthorized access | TC-SEC-01 … 03, `test_role_matrix` | Covered |
| 14 | Duplicate evaluation requests | TC-INT-05, `test_two_simultaneous_starts_create_one_job` | Covered |
| 15 | Provider timeout | TC-INT-03 | Covered |
| 16 | Database failure | TC-INT-08, `test_database_error_while_a_human_finalizes_changes_nothing` | Covered |
| 17 | Mobile layout | Screenshots only | Phase 8 |

"Invalid evaluations can never be finalized automatically" is checked by `test_unusable_evaluations_are_never_finalized` and by a database constraint.

## 9. What the team needs to provide

| Item | Needed for |
|---|---|
| Answers to OD-26 and OD-27 | Phase 2 |
| A Git repository: start one in this folder, or share the existing GitHub repository (T-11) | Before Phase 2 |
| A Supabase project. Put the URL and keys into `backend/.env` and the frontend env file yourselves; never paste keys into a chat or commit them | Phase 2 |
| OpenAI and Anthropic keys, model IDs and a monthly budget | Phase 4 |
| Optional read-only GitHub token | Phase 3 |
| Third provider and key, only if OD-34 (b) | Phase 7 |
| Vercel and Render accounts | Phase 9 |
| Role allocation of team members (still pending) | Any time |

## 10. Scope note

The master prompt describes nine phases. Phases 2 to 6 make the core product trustworthy: accounts, evidence from documents and code, two real evaluators, red flags, human review and honest dashboards. Phase 7 features are optional and each can be dropped. A feature counts as done only when it works and has tests, not when its screen exists.

## Product roadmap decision

The owner accepted the recommended options for OD-28 through OD-40 and D-1 through D-5 for development. The newer account decisions OD-26 and OD-41 through OD-43 govern hosted registration. Keep demo login local. Student code is never executed. No paid runs or production rollout have been performed.
