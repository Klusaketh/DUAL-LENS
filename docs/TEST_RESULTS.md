# Dual Lens — Test Results

## Standalone presentation · 28 December 2026

The static build passed in local Chromium at 360, 390 and 1440 pixels. Checked the six example projects, filters, three evaluation outcomes including 80 and 85 → 82.5, horizontal fit and the absence of requests to external hosts. The deployed HTML, script, stylesheet and Academy logo returned HTTP 200. These checks cover only the public sample walkthrough.

## Branch verification · 28 December 2026

- The SQLite run before adding the staging launcher passed 903 tests, with 32 PostgreSQL-only skips. A Python database adapter emitted a deprecation warning.
- The frontend type check and production build succeeded. All 56 unit tests and 11 Chromium scenarios passed. The first browser run used the system Python interpreter and failed before the tests started. Pointing `PYTHON` at the virtual environment interpreter fixed it.
- The focused run of `test_staging.py`, `test_marks_limit.py` and `test_test_plan.py` passed 72 tests. The suites overlap.
- An isolated staging database recorded all 22 application migrations. All 39 public tables had row-level security enabled. The submissions bucket was private. This verifies schema configuration only.

## Academy demo update on 2.1 · 28 December 2026

These checks ran in a Linux workspace with invented submissions, local databases and simulated external services. Python 3.12.16, Node 24.24.0 and local PostgreSQL 16.2 were used. Each row is a separate run. The suites overlap.

| Check | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Backend full suite on SQLite | 902 | 0 | 32 |
| Backend full suite on PostgreSQL | 934 | 0 | 0 |
| Final focused rerun on SQLite | 89 | 0 | 31 |
| Final focused rerun on PostgreSQL | 120 | 0 | 0 |
| Frontend unit tests | 56 | 0 | 0 |
| Chromium browser suite | 11 | 0 | 0 |

The full backend suites ran before the last change to avoid repeating slide titles. The focused runs then covered the new regression and claim checking, reporting, studies, the inclusive five-mark rule, schema, permissions, backup recovery and the test plan. SQLite skips cases specific to PostgreSQL. There was one Python datetime adapter deprecation warning in the full SQLite run. The local PostgreSQL server was disposable and used test-only durability settings. The tests establish behaviour, not a production recovery time.

The website passed TypeScript checking and a production build. An early browser run timed out selecting the event in admin settings. A phone check also timed out at login during overlapping test runs. The model dropdown has a specific accessible name now. The subsequent standalone browser suites passed. The final browser flow checks the selected CSV, locked event, repeat study, independent third opinion, quote from an actual slide body, blank judge scores, invalid quarter marks, typed confirmations, results release and certificate. The demo startup check reached both the API readiness route and login page.

Commands run from `backend` included `python -m pytest -q --maxfail=6` with and without `TEST_DATABASE_URL`. The focused rerun selected `test_claim_checker.py`, `test_criterion_reports.py`, `test_studies.py`, `test_marks_limit.py`, `test_postgres_schema.py`, `test_database_roles.py`, `test_backup.py`, `test_access_matrix.py` and `test_test_plan.py`. Frontend checks used `npm run typecheck`, `npm test`, `next build` and `npm run test:browser`. The root command was `python run_demo.py --check`. The local browser used an installed Chromium executable and localhost services. The local Node process was configured to avoid external update requests.

## Original version 2.1 results supplied with the archive (2026-12-28)

Not released yet. Same rules as below: Linux, invented data, mocked AI providers, fake answers of GitHub, ClamAV and Supabase, and a PostgreSQL server on the same computer. No paid service was called, and no code of a project was executed. New: a lock in the tests stops every connection to another computer.

| Run | Passed | Failed | Skipped |
|---|---|---|---|
| Backend on SQLite, Python 3.13.18 | **891** | 0 | 32 (the PostgreSQL-only tests) |
| Backend on SQLite, Python 3.11.18 | **891** | 0 | 32 |
| Backend on PostgreSQL 17.12, Python 3.13.18 | **923** | 0 | 0 |
| Backend on PostgreSQL 17.12, Python 3.11.18 | **923** | 0 | 0 |
| Website: unit tests, Node.js 22.24 and 24.24, new `npm ci` for both | **56** | 0 | 0 |
| Website: type check and production build, Node.js 22.24 and 24.24 | no errors, built | – | – |
| Browser tests of the complete program, Chromium | **9** | 0 | 0 |

27 backend tests and 3 website tests are new. No test was removed. Five older tests check more than before: the sentence about claims of a team, the rights for the second download, the duration of a restore, the role in the log line, and the first sentence about the limits of the comparison.

**Fixed problems, before and after.** The same check ran with the old and the new code.

| Check | 2.0 | 2.1 | Test |
|---|---|---|---|
| 3 documents are there, and 5 more arrive at the same moment, PostgreSQL | 8 documents | 5 documents, three uploads are refused | `test_files_that_arrive_at_the_same_moment_respect_the_limit` |
| The same on SQLite | 5 documents | 5 documents | the same test |
| A document that was never checked, while the virus check is required | evaluated | checked first. Held when the check finds something, no start when it does not answer | `test_an_old_file_is_checked_before_its_evaluation`, `test_a_held_file_reaches_no_evaluator_and_nobody_can_open_it`, `test_without_an_answer_of_the_scanner_no_evaluation_starts` |
| The same evaluation is delivered twice | a judge gets the project without a reason | runs once, automatic result | `test_a_job_that_is_delivered_twice_runs_once`, `test_two_workers_cannot_run_the_same_job` |
| Two projects keep the README of the starter project, with an example password in it | 100 % the same words, and shown as an equal passage | 0 %, no passage | `test_everything_is_compared_without_secrets` |
| A project without readable text and code | its pairs count as compared | "2 of 3 pairs could not be compared" | `test_what_could_not_be_compared_is_unknown_and_not_zero` |

**The 5-mark rule**, through the whole program: 80 and 85 → 82.5, 85 and 80 → 82.5, 90 and 90 → 90, all automatic. 79.5 and 85, 78 and 85 → a judge decides. An answer that has a total but is incomplete, has invented quotes or comes from another model never gives an automatic result (`test_a_total_in_the_answer_is_not_enough`).

**Recovery exercise** with the demo projects on PostgreSQL 17.12. The API ran as `dual_lens_app` and the worker as `dual_lens_worker`. Six projects were evaluated, three of them decided by a judge, and the results were released. Then the database and all documents were deleted and restored from a copy.

| Check | Result |
|---|---|
| Copy, and its test in a separate empty database | 382 rows, 83 audit entries, 6 documents. The restore and all checks took 0.4 seconds |
| From an empty database to a server that answers | 3 to 5 seconds (three runs). The search for the copy and the decisions of people are not included |
| Rows in all 36 tables | Same numbers. 21 rows are not part of a copy and are made again: 20 migrations and the sign of life of the worker |
| Documents, final scores, audit log | Unchanged and valid. No project has two results |
| Triggers (51), policies (63), Row Level Security (36 tables), rights of both logins | Same as before |
| Login from before the copy | Refused |
| API login changes a result, deletes an audit entry, switches off a rule. Worker login writes a judge decision, reads logins | All five refused by the database |
| Worker killed, then `python -m app.alerts` | Reports `worker_silent` and ends with an error. After a restart of the worker: nothing to report |

**Update and way back** with the demo projects, on SQLite and on PostgreSQL:

| Check | Result |
|---|---|
| Database of 2.0 → 2.1 | No migration. All tables have the same rows, except the new logins of the check |
| 2.1 → 2.0 → 2.1, and 2.1 → 1.2 → 2.1, on the same database | All pages open. The older programs also show and decide a project that 2.1 held. Results released, audit log valid |
| Evaluations that waited during the update (PostgreSQL with a worker) | Closed without a result, started again, finished |

**Refused requests:** every address of the API was called as 8 kinds of people. All refused requests together changed no row in any table and no file, except the entries of the audit log about the refusals (`test_refused_requests_change_nothing`).

**Protections broken on purpose:** 21 changes, one at a time, each took away one protection of this version. The tests noticed 20. For the missing one (the lock of an evaluation that two workers get at once) a new test was written, and now all 21 are noticed.

**Speed of the comparison** with about 200 KB of code for each project, on the same computer: 40 projects 5 seconds as before, 180 projects 22 seconds (2.0: 14), because all texts are cleaned first.

**Known problems in packages** (checked again on 2026-12-28): website 0, backend 1 (`pillow`, still no fix available).

**Not tested:** the same list as for 2.0 below.

## Version 2.0 (2026-12-27)

Not released yet. Linux, invented data, mocked AI providers, fake answers of GitHub, ClamAV and Supabase, and a PostgreSQL server on the same computer. No paid service was called, and no code of a project was executed.

| Run | Passed | Failed | Skipped |
|---|---|---|---|
| Backend on SQLite, Python 3.13.18 | **864** | 0 | 32 (the PostgreSQL-only tests) |
| Backend on SQLite, Python 3.11.18 | **864** | 0 | 32 |
| Backend on PostgreSQL 17, Python 3.13.18 | **896** | 0 | 0 |
| Backend on PostgreSQL 17, Python 3.11.18 | **896** | 0 | 0 |
| Website: unit tests, Node.js 22.24 and 24.24 | **53** | 0 | 0 |
| Website: type check and production build, Node.js 22.24 and 24.24 | no errors, built | – | – |
| Browser tests of the complete program, Chromium | **9** | 0 | 0 |

On PostgreSQL the program connects with a login that has only the rights of the two limited roles, never as the owner.
Both Python environments were new and installed only with `python -m pip install -r requirements.txt`.

**How the number of backend tests grew**

| After | SQLite | PostgreSQL |
|---|---|---|
| Phase 1 (version 1.2) | 535 passed, 30 skipped | 565 passed |
| Phase 2 | 654 passed, 30 skipped | 684 passed |
| Phase 3 | 696 passed, 32 skipped | 728 passed |
| Phase 4 | 705 passed, 32 skipped | 737 passed |
| Phase 5 | 864 passed, 32 skipped | 896 passed |

New test files: `test_file_security.py`, `test_api_protection.py`, `test_archive.py`, `test_document_reader.py`, `test_second_factor.py`, `test_packages.py`, `test_monitoring.py`, `test_backup.py`, `test_pipeline.py`, `test_similarity.py` and `test_test_plan.py`. [SECURITY_TEST_PLAN.md](SECURITY_TEST_PLAN.md) shows the test for every required case.

**The seven mandatory cases**, through the whole program with the real libraries of both providers and fake servers:

| A | B | Result |
|---|---|---|
| 80 | 85 | finalized automatically, 82.5 |
| 85 | 80 | finalized automatically, 82.5 |
| 78 | 85 | a judge decides |
| 90 | 90 | finalized automatically, 90 |
| valid | failed | a judge decides |
| invalid | valid | a judge decides |
| incomplete | incomplete | a judge decides |

**Known problems in packages:** website 0, backend 1 (`pillow`, no fix available, see [RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md)). All 60 backend packages can be downloaded with their fingerprints for Windows (Python 3.11 and 3.13), and all 58 for macOS.

**Update and way back**, with the demo projects, on SQLite and on PostgreSQL:

| Check | Result |
|---|---|
| Database of 1.1 → 2.0 | All 337 rows in 29 tables unchanged. Audit log valid. Waiting projects were decided and released |
| Database of 1.2 → 2.0 | All 344 rows in 30 tables unchanged, the rest as above |
| Evaluations that waited during the update | Closed without a result, started again, finished |
| Copy made with the new tool from 1.1 and 1.2 | Tested by the tool, restored, and the older program worked with it. Same documents |
| Program 1.2 on a database of 2.0 | The whole demo works |

**Checked by hand** (own scripts with Chromium on the production build):

- **36 views with the Content Security Policy:** no violation. A script inside a page, a script in a link, a request to another server and a foreign frame were stopped.
- **54 views with axe-core** (WCAG 2.1 A and AA, best practices), light and dark, desktop and 390 px wide. One problem was found and fixed: a page that cannot be opened had no main heading. After that no problem was left, and no page is wider than the screen.
- **`backend/start.sh` in hosted mode** with the local PostgreSQL: the API ran as `dual_lens_app` and the worker as `dual_lens_worker`. It refused a missing worker address, the login of the owner, the demo login on a hosting service, and another marks limit.
- **Second login step** with a simulated login service, **database certificate** with a wrong and a right one, and very large documents (all three in Phase 2).
- All 22 diagrams in the documents can be drawn.

**Measured**

| What | Result |
|---|---|
| Comparison of all projects, about 200 KB of code each | 40 projects 3.3 s, 200 projects 18.9 s |
| Similarity of 106 public packages (2,952 pairs) | 2,946 low. The 6 others are really related |
| The same code with other names everywhere | Found for 75 of 76 packages |
| Length of the text for the evaluators | About 10 % longer than before |
| "Start evaluation" with 60 projects | 11 s. Other people wait at most 1.1 s for the audit log (10.5 s before the last change) |

**Tests that changed since version 1.2.** None was removed without a replacement, and none checks less than before.

| Tests | Reason |
|---|---|
| `test_document_processor.py` → `test_document_reader.py` | The code moved into the separate process |
| Similarity in `test_appeals.py` → `test_similarity.py` | New comparison with places |
| `test_launch.py`, `test_retrieval.py`, `test_redaction.py`, `test_phase2.py` | The evidence is one text now, and the reader for GitHub lists all files |
| `test_ai_adapters.py`, `test_integration.py` | An answer must name the configured model |
| `test_workspaces.py`, `test_launch.py` | An outage of the storage is a clear 503 |
| `test_database_roles.py`, `test_access_matrix.py`, `test_integrity.py`, `test_security.py` | New tables and endpoints |
| `test_marks_limit.py` | One evaluation that cannot be saved is reported, and the others go on |

**Not tested:** a real Supabase project, Render, Vercel, GitHub Actions, real OpenAI and Anthropic models, real e-mails, a real ClamAV server, Windows, Firefox and Safari. Nothing was pushed, so the new checks on GitHub have never run.

## Security hardening, phase 1 (2026-12-27)

Version 1.2.0, not released yet. Linux, invented data, mocked AI providers, fake answers of GitHub, ClamAV and Supabase, and a PostgreSQL server on the same computer. No request left the computer for an evaluation.

| Run | Result |
|---|---|
| Backend on SQLite, Python 3.13.18 | **535 passed, 30 skipped** (the PostgreSQL-only tests) |
| Backend on SQLite, Python 3.11.18 | 535 passed, 30 skipped |
| Backend on PostgreSQL 17.12, Python 3.13.18 | **565 passed** |
| Backend on PostgreSQL 17.12, Python 3.11.18 | 565 passed |
| Website: type check and production build | no errors, built |
| Website: unit tests, Node.js 22.24 and 24.24 | 37 passed |
| Known security problems | website packages 0, backend packages 1 (`pillow`, no fix available, see below) |

On PostgreSQL the program connects with a login that has only the rights of the two limited roles, never as the owner.

New test files:

| File | Tests | What it covers |
|---|---|---|
| `test_redaction.py` | 89 | Secrets and identities in every kind of text, both evaluators get the same cleaned package, nothing is sent when cleaning fails, server log, audit log and error messages |
| `test_integrity.py` | 33 | Rules inside the database, no decision without its audit entry |
| `test_marks_limit.py` | 32 | The limit of 5 marks: settings, requests, start checks and the database |
| `test_sessions.py` | 22 | Logging out, blocking, copied tokens, login limits, audit entries |
| `test_database_roles.py` | 13 | What the two database logins can and cannot do (PostgreSQL only) |
| `test_access_matrix.py` | 7 | Every endpoint, called by eight kinds of people, compared with [ACCESS_CONTROL_MATRIX.md](ACCESS_CONTROL_MATRIX.md) |

The mandatory pairs, through the whole API and with exact decimals:

| A | B | Result |
|---|---|---|
| 80 | 85 | finalized automatically, 82.5 |
| 85 | 80 | finalized automatically, 82.5 |
| 78 | 85 | a judge decides |
| 90 | 90 | finalized automatically, 90 |

Other checks:

- **Do the tests notice a missing protection?** 17 protections were broken on purpose, one at a time. Two tests were too weak and were made stricter. After that every broken protection made at least one test fail.
- **Update of existing data:** a SQLite and a PostgreSQL database of version 1.1 with the demo projects. All 337 rows in 29 PostgreSQL tables had the same values afterwards, the audit log stayed valid, and the waiting projects could be decided and released.
- **`backend/start.sh` in hosted mode** with the local PostgreSQL: the API ran as `dual_lens_app` and the worker as `dual_lens_worker`. It refused the owner's login, a missing worker address, the demo login on a hosting service, and another marks limit.
- **Chromium on the production build:** the whole demo from the evaluation to the certificate; a document with secrets shows the notice to the organizer; a copied token stops working after logging out, after "Log out on all devices" and after blocking the account; the three answers of the audit checkpoint. 30 views (light, dark, 390 px wide) with axe-core: no problems, none is wider than the screen.

Changed tests of version 1.1: none was removed. One has a new name because a login token now also holds the ID of the login. Twelve were adapted to stricter rules, for example because the database now refuses a change that the test makes, or because a leader gets the same answer for every reason. None checks less than before.

**Why two tests failed on PostgreSQL before version 1.1:**

1. `test_tc_int_06_two_simultaneous_decisions`: two judges decided at the same moment. The second one waited for the lock of the first and then went on with the state it had read before the wait. The status step refused it, but with the error `INVALID_STATE` instead of `ALREADY_FINALIZED`. Only one result was saved. SQLite locks earlier, so the problem did not show there. Version 1.1 reads the project again after the wait. Repeated 15 times without a failure.
2. `test_every_endpoint_except_health_and_login_needs_a_login`: the list of public endpoints in the test was older than the certificate check, which is public on purpose. It failed on both databases. Version 1.1 names the public endpoints. No login rule was loosened.

`pillow`: the known problem (CVE-2026-137940) is in a calculation function for images. Neither this program nor `python-pptx`, the only package that needs it, calls that function.

**Not tested:** a real Supabase project, Render, Vercel, GitHub Actions, real OpenAI and Anthropic models, real e-mails, a real ClamAV server, Windows, Firefox and Safari.

## Launch preparation (2026-12-26)

Linux, mocked AI providers, fake GitHub, fake ClamAV and fake Supabase answers.

| Run | Result |
|---|---|
| Backend on SQLite, Python 3.11.18 | **334 passed, 17 skipped** (the PostgreSQL-only tests) |
| Backend on SQLite, Python 3.13 | 334 passed, 17 skipped |
| Backend on PostgreSQL 16, Python 3.13 | **351 passed** |
| Website: unit tests, type check, production build | 33 passed, no errors, built |
| Known security problems | website packages 0, backend packages 1 (`pillow`, no fix available) |

Checked by hand-written browser scripts in Chromium, on the production build:

- The whole demo: start the evaluation, decide three projects as a judge, release, student result, certificate, printed certificate (one A4 page).
- A new project with a real GitHub link: hand in with agreement, close, read the link (this repository, 20 files), evaluate, open the code as a judge.
- Invite a new judge, accept with a new account, open the queue.
- An event with one project: the page shows the result by itself, 2 seconds after "Start evaluation", without a reload.
- 34 views with axe-core (WCAG 2.1 A and AA, best practices), light and dark: the first run found four problems, after the fixes none are left.
- 21 pages at 390 px width: none is wider than the screen.
- Signing in with JavaScript switched off: the password no longer appears in the address.

Checked with `backend/start.sh` and a local PostgreSQL 16: the API and the worker run together, six demo projects were evaluated in 13.5 seconds (mock mode), and both programs needed 262 MB of memory.

**Not tested:** `render.yaml` on Render, the website on Vercel, real OpenAI and Anthropic models, a real Supabase project, real e-mails, a real ClamAV server, Windows, Firefox and Safari. The sign-up screens were only looked at with a simulated session.

## Pilot features

Participation certificate checkpoint on local PostgreSQL passed 46 tests across appeals, schema and verification. SQLite passed 31 tests across appeals, cost guard and verification after adding per-model estimates. Frontend passed 26 unit tests.

## Product preview verification

At the earlier PostgreSQL checkpoint 321 tests passed. A subsequent PostgreSQL selection including workspaces, storage mocks, evidence, appeals, draft conflicts, queue handling and verification passed 38 tests. The final SQLite run passed 310 and skipped 16 PostgreSQL-only tests. The full PostgreSQL suite has not been repeated after all changes.

Frontend type checking and all 26 unit tests passed. Two files with invalid text encoding prevented the first production build. Converting them to UTF-8 resolved the issue and the build generated 18 static pages. The preview login returned HTTP 200 and backend health reported mock mode and a healthy database. The browser workflows and external services remain unverified.

This file contains only tests that were really run.

## 1. Automated backend tests

| Item | Value |
|---|---|
| Date | 2026-12-05 |
| Command | `python -m pytest -v` in `backend/` |
| Environment | Windows 11, Python 3.11.9, SQLite, mocked AI providers |
| Result | **281 passed in 41.32s** |

| File | Passed | What it covers |
|---|---|---|
| `test_verification_engine.py` | 22 | TC-VER-01 to TC-VER-16, and the rule for every possible pair of totals |
| `test_output_validator.py` | 33 | TC-VAL-01 to TC-VAL-12, and evidence matching |
| `test_integration.py` | 26 | TC-INT-01 to TC-INT-09: both decision paths, duplicate and simultaneous requests, independence of A and B, restarts, prompt injection |
| `test_security.py` | 46 | TC-SEC-01 to TC-SEC-08: login, roles, ownership, database triggers, uploads, no keys or prompts in responses |
| `test_ai_adapters.py` | 32 | Both real adapters and SDKs against fake servers: requests, retries, refusals, same input for both |
| `test_api_rules.py` | 31 | Rules for hackathons, rubrics, teams, submissions, human review and release |
| `test_audit_and_seed.py` | 5 | Audit chain and tampering, and the six demo projects with their expected results |
| `test_document_processor.py` | 24 | PDF, DOCX and PPTX checks and text extraction, safe file names |
| `test_scoring_and_states.py` | 62 | Exact mean, exact storage of decimals, allowed status changes |
| **Total** | **281** | |

The mandatory case A=80, B=85 (difference exactly 5) is tested three times: in the pure rule (TC-VER-03), through the whole API (TC-INT-01) and with the demo data. Result each time: finalized automatically with 82.5.

### 1.1 Phase 2 on PostgreSQL and SQLite: final run (2026-12-16)

| Item | Value |
|---|---|
| Date | 2026-12-16 |
| Environment | Windows 11, Python 3.11.9, PostgreSQL 17.12 (local), psycopg 3.3.10 (pure-Python mode), mocked AI providers |
| Code | Slices 2.1, 2.3 and 2.5, migrations 0001 … 0009 |

| Run | Result |
|---|---|
| SQLite: `python -m pytest` | **293 passed, 16 skipped** (the PostgreSQL-only tests) in 151 s |
| PostgreSQL: same command with `TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/postgres` | **309 passed** in 283 s |
| Frontend: `npx tsc --noEmit` and `npm test` | type check clean, **26 passed** |

309 = the 281 earlier tests + 16 PostgreSQL schema tests + 12 new tests in `test_phase2.py` (registration deadline, member removal, new fields, prompt, injection scan, file categories, team history). `jiter` loaded again on 2026-12-16 (Smart App Control still on), so the AI adapter tests ran too. The new screens (Teams tab, file category, team history, new fields) were type-checked but **not yet checked by eye in a browser**.

### 1.2 Phase 2 slice 2.1: first PostgreSQL run (2026-12-15)

| Item | Value |
|---|---|
| Date | 2026-12-15 |
| Environment | Windows 11, Python 3.11.9, PostgreSQL 17.12 (local), psycopg 3.3.10 in pure-Python mode, mocked AI providers |
| Command | `python -m pytest` in `backend/`, with and without `TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/postgres` |

**Blocked on this computer.** Windows Smart App Control is on and refuses to load `jiter` (a compiled part of the `openai` and `anthropic` SDKs): *"An Application Control policy has blocked this file."* On 2026-12-05 the same file loaded and all 281 tests passed. Every test that starts the web app or imports an AI SDK therefore cannot run here, on SQLite **or** PostgreSQL. The policy was not bypassed. The compiled `psycopg-binary` is blocked too; psycopg's pure-Python mode with the signed `libpq.dll` of PostgreSQL works.

| Run | Passed | Skipped | Could not run (jiter blocked) |
|---|---|---|---|
| SQLite | 139 | 16 (PostgreSQL-only tests) | 41 tests, plus `test_ai_adapters.py`, `test_integration.py`, `test_security.py` not collected |
| PostgreSQL | **155** (139 + 16) | 0 | the same 41 tests and 3 files |

Every one of the 41 errors on PostgreSQL is the same `ImportError` for `jiter`; none is a database error. The full 281 + 16 tests on PostgreSQL still have to be run once `jiter` can load.

New PostgreSQL-only tests (`tests/test_postgres_schema.py`), all passed:

```
test_migrations_create_exactly_the_tables_and_columns_of_the_models PASSED
test_constraint_and_index_names_match_the_models PASSED
test_every_table_has_row_level_security PASSED
test_a_role_without_policies_sees_and_changes_nothing PASSED
test_audit_log_is_append_only PASSED
test_approved_rubric_and_its_criteria_cannot_change PASSED
test_approved_rubric_can_be_archived_unchanged PASSED
test_rubric_is_approved_only_when_the_criteria_add_up PASSED
test_draft_rubric_can_be_deleted_with_its_criteria PASSED
test_team_member_must_be_in_the_hackathon_of_the_team PASSED
test_database_accepts_a_difference_of_exactly_5_and_refuses_more PASSED
test_finished_evaluation_cannot_change_or_disappear PASSED
test_criterion_score_above_its_maximum_is_refused PASSED
test_final_result_is_exact_written_once_and_never_changed PASSED
test_human_review_scores_and_finalized_reviews_are_protected PASSED
test_runner_skips_applied_migrations_and_refuses_edited_ones PASSED
16 passed in 14.35s
```

Also checked by hand on a scratch database: `python -m app.database.migrate` applied 0001 … 0008, a second run printed "The database is up to date", 21 tables with RLS on, 35 triggers; `python -m app.seed --demo` filled it with both demo hackathons and 12 submissions without an error.

## 2. Check in a real browser

On 2026-12-05 a script controlled Microsoft Edge against the built frontend and the running backend (mock mode, fresh demo data). The script is not part of the repository. These steps worked:

- Organizer starts the evaluation of the 6 demo projects and sees the progress. The results were:

| Project | A | B | Difference | Result |
|---|---|---|---|---|
| Smart Campus Energy Monitor | 82 | 85 | 3 | automatic, 83.5 |
| Rural Telehealth Connect | 80 | 85 | 5 | automatic, 82.5 |
| Crop Disease Scanner | 78 | 85 | 7 | human review |
| Accessible Exam Reader | 90 | 90 | 0 | automatic, 90 |
| Flood Alert Mesh Network | 84 | no answer (timeout) | – | human review |
| Campus Lost and Found AI | invalid (quote not in the document) | 79 | – | human review |

- The student sees no result before the release, and 83.50 after it.
- The evaluator finalizes all three reviews. A short justification is not accepted.
- The organizer cannot release results while a review is open, then releases them and downloads the CSV file.
- The student creates a team and a project, uploads a document, downloads it unchanged and submits. A program renamed to `.pdf` is refused.
- The organizer creates a hackathon. A rubric with 60 points is refused, and with 100 points it is approved.
- The admin checks the audit chain: all 85 entries were intact.
- Pages for other roles are refused, and the organizer page fits on a phone screen (390 pixels wide).

`npm run build` and the TypeScript check finished without errors.

## 3. Frontend checks after the redesign

Run on 2026-12-05 against the production build (`next build`, `next start`) and the local backend in mock mode, in Chrome (Playwright).

| Check | Result |
|---|---|
| `npm test` (frontend unit tests) | 13 passed, 0 failed |
| `tsc --noEmit` | 0 errors |
| `next build` | succeeded, 21 routes |
| Every application route for all four roles (36 visits) at 390×844, 1024×768 and 1440×900 | no console errors, no horizontal overflow; a student opening an organizer page sees "Your role cannot open this page." |
| Public website at 1440×900, 1024×768 and 390×844 | loads without login, no console errors, no horizontal overflow; every navigation link reaches its section |
| Signed out: `/organizer`, `/submissions`, `/reports`, `/settings`, `/admin/audit` | all send to `/login` |
| Login | empty form blocked, wrong password shows an error, correct login opens the role's start page |
| Forms and interactions | 17 of 17 passed: new-hackathon dialog validation, row menu, search filter, evidence dialog, tab keys, account menu, settings name change, finalize form (disabled until all scores, a 30-character justification and the confirmation are given) |
| Reduced motion | nothing waits hidden after load; the four process stages show as completed |

Write requests in the form checks (settings, finalize) were answered inside the test browser, so the database did not change. The check that a TXT upload is refused did not run, because the demo student has no editable draft.

## 4. UX upgrade Phase 1 checks

Run on 2026-12-05 after the last code change of UX Phase 1 (`docs/UX_IMPLEMENTATION.md`).

| Check | Result |
|---|---|
| `python -m pytest` in `backend/` | 281 passed (the backend was not changed) |
| `npm test` (frontend unit tests) | 26 passed, 0 failed: the 13 earlier ones, 7 for the search ranking of the command palette (`lib/commands.test.ts`), 6 for the error messages (`lib/errors.test.ts`) |
| `tsc --noEmit` | 0 errors |
| `next build` | succeeded (18 static pages, including the new `/_not-found`) |
| Browser checks | **39 of 39 passed** (list below) |

**How the browser checks ran.**
- Tools: a script outside the repository, using playwright-core 1.65.2 to control Microsoft Edge 158.0.4370.45 on Windows 11.
- Frontend: `next dev` on port 3200, with reduced motion switched on.
- Backend: a separate instance on port 8100, in mock mode, with its own SQLite file and upload folder in a temporary folder, filled with fresh demo data (`python -m app.seed --reset --demo`). The normal database in `backend/data/` was not used.
- Simulated failures:
  - "Server not reachable", "Server error" and "network fails": the test browser blocked the requests or answered them itself.
  - "Offline": the browser's offline mode.
  - "Session ends": an invalid login token.

| # | Check |
|---|---|
| 1 | Login through the form still works (organizer) |
| 2 | `Ctrl K` opens the command palette with the search field focused |
| 3 | Arrow keys move the selection |
| 4 | Typing filters; `Enter` opens the page and closes the palette |
| 5 | The palette finds a project by name and opens its evaluation page |
| 6 | The palette finds a project by its team name |
| 7 | No match shows a helpful empty state; `Esc` closes |
| 8 | `Ctrl K` opens the palette again every time, also right after `Esc` (15 fast rounds) |
| 9 | The search button in the top bar opens the palette with the mouse |
| 10 | The action "Create a hackathon" opens the dialog, also on the Hackathons page itself |
| 11 | `?` opens the shortcuts dialog; typing `?` in a field does not |
| 12 | `/` jumps to the search field of the page |
| 13 | `[` collapses the sidebar, the state survives a reload, `[` expands it |
| 14 | The sidebar button expands it again and reports `aria-expanded` |
| 15 | Account menu: the keyboard opens it, focus starts on the first entry, arrows and `End` move |
| 16 | Unknown address: branded 404 with the sidebar and a way back |
| 17 | A submission that does not exist: "Not found" with a way back and no useless "Try again" |
| 18 | Server not reachable: clear message; "Try again" recovers once it is back |
| 19 | Server error 500: no internal details; the request reference is shown |
| 20 | A page that crashes while drawing shows the error page with "Try again" |
| 21 | A failed refresh keeps the data already on screen |
| 22 | The label of the search button stays on one line |
| 23 | Offline: the bar appears, and disappears when the connection is back |
| 24 | Live progress keeps updating after the network fails for a few seconds |
| 25 | The login ends while typing: page and typed text stay; logging in again continues the work |
| 26 | No unexpected console errors (organizer, desktop) |
| 27 | 404 when signed out: logo, "Log in" and "Back to the website" |
| 28–33 | Student, evaluator and admin: the palette lists only the role's pages and finds the role's own records; no unexpected console errors |
| 34–37 | 390 px wide: no horizontal overflow on the main pages, the 404 page and with the palette open; the menu button opens the drawer and a link closes it; top-bar buttons at least 40 px; no unexpected console errors |
| 38–39 | 1024 px wide: no horizontal overflow (same pages); no unexpected console errors |

"Unexpected console errors" leaves out:
- the messages the simulated failures cause on purpose: the app's own `[Dual Lens]` error log and the browser's "Failed to load resource";
- everything during check 20, which crashes a page on purpose.

**Earlier runs while building.** The list grew while the work went on. One run had 2 failures:
- **A real bug.** `Ctrl K` right after `Esc` did not open the palette.
  - A separate script tried it 25 times: it failed 10 times.
  - After the fix in `components/Dialog.tsx` (`useModal`): palette 25 of 25, shortcuts dialog 25 of 25.
  - Check 8 was added so the bug cannot come back unnoticed.
- **A timing problem in the check script itself.** The account menu check read the focus before the menu had opened. The script now waits for the focus. The application was not changed for this.

The final run above used the final code and freshly seeded demo data.

**Not tested in Phase 1**
- Screen readers. Firefox and Safari.
- A login that really ends after 8 hours (simulated with an invalid token).
- A real network loss (simulated as described above).
- The last-resort error page `app/global-error.tsx` (it only appears when the whole application fails to start).
- The browser checks ran against `next dev`. The production build was compiled, but these checks did not run against it.

## 5. Not tested

- **Real AI models.** No request was sent to OpenAI or Anthropic. The quality of real scores is unknown.
- **PostgreSQL and Supabase.** All tests use SQLite.
- The browser checks are scripts outside the repository; `npm test` runs only the frontend unit tests. Firefox and Safari were not checked.
- Load with many users, deployment, and a full accessibility check.

## 6. Complete pytest output

<details>
<summary>281 passed in 41.32s</summary>

```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\HP\Desktop\DUAL LENS\backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\HP\Desktop\DUAL LENS\backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0
collecting ... collected 281 items

tests/test_ai_adapters.py::test_openai_request_and_answer PASSED         [  0%]
tests/test_ai_adapters.py::test_openai_temperature_is_optional PASSED    [  0%]
tests/test_ai_adapters.py::test_claude_request_and_answer PASSED         [  1%]
tests/test_ai_adapters.py::test_tc_int_04_rate_limit_then_success[openai] PASSED [  1%]
tests/test_ai_adapters.py::test_tc_int_04_rate_limit_then_success[claude] PASSED [  1%]
tests/test_ai_adapters.py::test_server_errors_are_retried_twice_then_failed[openai-500] PASSED [  2%]
tests/test_ai_adapters.py::test_server_errors_are_retried_twice_then_failed[openai-503] PASSED [  2%]
tests/test_ai_adapters.py::test_server_errors_are_retried_twice_then_failed[openai-529] PASSED [  2%]
tests/test_ai_adapters.py::test_server_errors_are_retried_twice_then_failed[claude-500] PASSED [  3%]
tests/test_ai_adapters.py::test_server_errors_are_retried_twice_then_failed[claude-503] PASSED [  3%]
tests/test_ai_adapters.py::test_server_errors_are_retried_twice_then_failed[claude-529] PASSED [  3%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[openai-400] PASSED [  4%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[openai-401] PASSED [  4%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[openai-403] PASSED [  4%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[openai-404] PASSED [  5%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[claude-400] PASSED [  5%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[claude-401] PASSED [  6%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[claude-403] PASSED [  6%]
tests/test_ai_adapters.py::test_our_own_mistakes_are_not_retried[claude-404] PASSED [  6%]
tests/test_ai_adapters.py::test_timeouts_and_lost_connections_are_retried[openai] PASSED [  7%]
tests/test_ai_adapters.py::test_timeouts_and_lost_connections_are_retried[claude] PASSED [  7%]
tests/test_ai_adapters.py::test_total_time_of_a_call_is_limited PASSED   [  7%]
tests/test_ai_adapters.py::test_unusable_answers_are_not_asked_again PASSED [  8%]
tests/test_ai_adapters.py::test_invalid_output_is_not_asked_again[openai] PASSED [  8%]
tests/test_ai_adapters.py::test_invalid_output_is_not_asked_again[claude] PASSED [  8%]
tests/test_ai_adapters.py::test_mock_mode_never_uses_the_network PASSED  [  9%]
tests/test_ai_adapters.py::test_mock_rate_limit_uses_the_normal_retry_path PASSED [  9%]
tests/test_ai_adapters.py::test_package_cannot_be_changed_and_its_hash_shows_every_difference PASSED [  9%]
tests/test_ai_adapters.py::test_both_providers_receive_the_same_texts PASSED [ 10%]
tests/test_ai_adapters.py::test_student_text_stays_between_the_markers PASSED [ 10%]
tests/test_ai_adapters.py::test_schema_fits_the_rules_of_both_providers PASSED [ 11%]
tests/test_ai_adapters.py::test_provider_code_and_decision_code_are_separate PASSED [ 11%]
tests/test_api_rules.py::test_health_shows_the_mode PASSED               [ 11%]
tests/test_api_rules.py::test_hackathon_status_moves_only_forward PASSED [ 12%]
tests/test_api_rules.py::test_deadline_must_be_in_the_future PASSED      [ 12%]
tests/test_api_rules.py::test_students_do_not_see_drafts PASSED          [ 12%]
tests/test_api_rules.py::test_rubric_must_add_up_to_100 PASSED           [ 13%]
tests/test_api_rules.py::test_approved_rubric_is_replaced_by_a_new_version PASSED [ 13%]
tests/test_api_rules.py::test_bad_criteria_are_refused[changes0] PASSED  [ 13%]
tests/test_api_rules.py::test_bad_criteria_are_refused[changes1] PASSED  [ 14%]
tests/test_api_rules.py::test_bad_criteria_are_refused[changes2] PASSED  [ 14%]
tests/test_api_rules.py::test_bad_criteria_are_refused[changes3] PASSED  [ 14%]
tests/test_api_rules.py::test_bad_criteria_are_refused[changes4] PASSED  [ 15%]
tests/test_api_rules.py::test_evaluation_needs_an_approved_rubric_and_closed_submissions PASSED [ 15%]
tests/test_api_rules.py::test_one_team_per_student_and_one_submission_per_team PASSED [ 16%]
tests/test_api_rules.py::test_leader_adds_members_who_share_the_submission PASSED [ 16%]
tests/test_api_rules.py::test_links_must_use_https[https://github.com/team/project-True] PASSED [ 16%]
tests/test_api_rules.py::test_links_must_use_https[-True] PASSED         [ 17%]
tests/test_api_rules.py::test_links_must_use_https[http://github.com/team-False] PASSED [ 17%]
tests/test_api_rules.py::test_links_must_use_https[javascript:alert(1)-False] PASSED [ 17%]
tests/test_api_rules.py::test_links_must_use_https[https://-False] PASSED [ 18%]
tests/test_api_rules.py::test_links_must_use_https[https://a b-False] PASSED [ 18%]
tests/test_api_rules.py::test_at_most_five_files PASSED                  [ 18%]
tests/test_api_rules.py::test_submitted_project_is_locked_until_it_is_reopened PASSED [ 19%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores0-None] PASSED [ 19%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores1-None] PASSED [ 19%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores2-None] PASSED [ 20%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores3-None] PASSED [ 20%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores4-None] PASSED [ 20%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores5-Too short] PASSED [ 21%]
tests/test_api_rules.py::test_incomplete_human_decisions_are_refused[scores6-short                                        ] PASSED [ 21%]
tests/test_api_rules.py::test_results_are_released_once_and_only_when_everything_is_final PASSED [ 22%]
tests/test_api_rules.py::test_lists_are_paged PASSED                     [ 22%]
tests/test_audit_and_seed.py::test_every_important_action_is_recorded PASSED [ 22%]
tests/test_audit_and_seed.py::test_tampering_with_the_log_is_found[UPDATE audit_logs SET details = '{}' WHERE sequence_no = 3] PASSED [ 23%]
tests/test_audit_and_seed.py::test_tampering_with_the_log_is_found[UPDATE audit_logs SET actor_id = NULL, actor_type = 'system' WHERE sequence_no = 3] PASSED [ 23%]
tests/test_audit_and_seed.py::test_tampering_with_the_log_is_found[DELETE FROM audit_logs WHERE sequence_no = 3] PASSED [ 23%]
tests/test_audit_and_seed.py::test_demo_data_gives_the_six_expected_results PASSED [ 24%]
tests/test_document_processor.py::test_pdf_has_one_segment_per_page PASSED [ 24%]
tests/test_document_processor.py::test_docx_has_numbered_paragraphs_and_table_rows PASSED [ 24%]
tests/test_document_processor.py::test_pptx_has_slides_groups_and_speaker_notes PASSED [ 25%]
tests/test_document_processor.py::test_type_comes_from_the_content PASSED [ 25%]
tests/test_document_processor.py::test_other_content_is_rejected[MZ\x90\x00 this is a program] PASSED [ 25%]
tests/test_document_processor.py::test_other_content_is_rejected[] PASSED [ 26%]
tests/test_document_processor.py::test_other_content_is_rejected[plain text] PASSED [ 26%]
tests/test_document_processor.py::test_other_content_is_rejected[\xff\xd8\xff image] PASSED [ 27%]
tests/test_document_processor.py::test_ordinary_zip_is_rejected PASSED   [ 27%]
tests/test_document_processor.py::test_damaged_files_are_rejected PASSED [ 27%]
tests/test_document_processor.py::test_archive_bombs_are_rejected PASSED [ 28%]
tests/test_document_processor.py::test_documents_without_text_are_reported_as_empty PASSED [ 28%]
tests/test_document_processor.py::test_scanned_pdf_needs_ocr PASSED      [ 28%]
tests/test_document_processor.py::test_password_protected_pdf_fails_with_a_message PASSED [ 29%]
tests/test_document_processor.py::test_text_is_normalised PASSED         [ 29%]
tests/test_document_processor.py::test_file_names_are_sanitised[report.pdf-report.pdf] PASSED [ 29%]
tests/test_document_processor.py::test_file_names_are_sanitised[../../etc/passwd-passwd] PASSED [ 30%]
tests/test_document_processor.py::test_file_names_are_sanitised[C:\\Users\\me\\final report (2).docx-final report (2).docx] PASSED [ 30%]
tests/test_document_processor.py::test_file_names_are_sanitised[<img src=x onerror="1">.pdf-_img src_x onerror__1__.pdf] PASSED [ 30%]
tests/test_document_processor.py::test_file_names_are_sanitised[-document] PASSED [ 31%]
tests/test_document_processor.py::test_file_names_are_sanitised[None-document] PASSED [ 31%]
tests/test_document_processor.py::test_file_names_are_sanitised[...-document] PASSED [ 32%]
tests/test_document_processor.py::test_file_names_are_sanitised[raw7-safe7] PASSED [ 32%]
tests/test_document_processor.py::test_equal_names_get_a_number PASSED   [ 32%]
tests/test_integration.py::test_tc_int_01_agreement_is_finalized_automatically[Smart Campus Energy Monitor-82.00-85.00-3.00-83.500] PASSED [ 33%]
tests/test_integration.py::test_tc_int_01_agreement_is_finalized_automatically[Rural Telehealth Connect-80.00-85.00-5.00-82.500] PASSED [ 33%]
tests/test_integration.py::test_tc_int_01_agreement_is_finalized_automatically[Accessible Exam Reader-90.00-90.00-0.00-90.000] PASSED [ 33%]
tests/test_integration.py::test_tc_int_02_disagreement_is_decided_by_a_human PASSED [ 34%]
tests/test_integration.py::test_review_page_shows_both_results_side_by_side PASSED [ 34%]
tests/test_integration.py::test_tc_int_03_provider_timeout_goes_to_a_human PASSED [ 34%]
tests/test_integration.py::test_invalid_output_is_never_finalized_automatically[missing_criterion-CRITERION_MISSING] PASSED [ 35%]
tests/test_integration.py::test_invalid_output_is_never_finalized_automatically[fake_evidence-EVIDENCE_NOT_FOUND] PASSED [ 35%]
tests/test_integration.py::test_invalid_output_is_never_finalized_automatically[not_json-SCHEMA_INVALID] PASSED [ 35%]
tests/test_integration.py::test_tc_int_04_rate_limit_then_success PASSED [ 36%]
tests/test_integration.py::test_tc_int_05_duplicate_start_creates_one_job PASSED [ 36%]
tests/test_integration.py::test_duplicate_start_of_a_whole_hackathon PASSED [ 37%]
tests/test_integration.py::test_two_simultaneous_starts_create_one_job PASSED [ 37%]
tests/test_integration.py::test_tc_int_06_two_simultaneous_decisions PASSED [ 37%]
tests/test_integration.py::test_repeated_finalize_request_returns_the_first_result PASSED [ 38%]
tests/test_integration.py::test_tc_int_07_neither_request_contains_the_other_result PASSED [ 38%]
tests/test_integration.py::test_one_crashing_evaluator_does_not_stop_the_other PASSED [ 38%]
tests/test_integration.py::test_tc_int_08_database_error_while_finalizing_rolls_back PASSED [ 39%]
tests/test_integration.py::test_database_error_while_a_human_finalizes_changes_nothing PASSED [ 39%]
tests/test_integration.py::test_server_restart_before_the_ai_calls PASSED [ 39%]
tests/test_integration.py::test_server_restart_during_the_ai_calls PASSED [ 40%]
tests/test_integration.py::test_changed_input_is_never_evaluated PASSED  [ 40%]
tests/test_integration.py::test_tc_int_09_unreadable_document_gets_no_ai_call_but_a_human PASSED [ 40%]
tests/test_integration.py::test_prompt_injection_always_goes_to_a_human PASSED [ 41%]
tests/test_integration.py::test_long_submission_is_cut_once_for_both PASSED [ 41%]
tests/test_integration.py::test_only_one_review_and_one_result_exist_per_submission PASSED [ 41%]
tests/test_output_validator.py::test_good_output_is_valid_and_the_total_is_recalculated PASSED [ 42%]
tests/test_output_validator.py::test_tc_val_01_not_json_or_wrong_structure[I would give 90 points.] PASSED [ 42%]
tests/test_output_validator.py::test_tc_val_01_not_json_or_wrong_structure[] PASSED [ 43%]
tests/test_output_validator.py::test_tc_val_01_not_json_or_wrong_structure[[]] PASSED [ 43%]
tests/test_output_validator.py::test_tc_val_01_not_json_or_wrong_structure[{"total_score": 90}] PASSED [ 43%]
tests/test_output_validator.py::test_tc_val_01_not_json_or_wrong_structure[{"rubric_version": "one"}] PASSED [ 44%]
tests/test_output_validator.py::test_tc_val_02_missing_criterion PASSED  [ 44%]
tests/test_output_validator.py::test_tc_val_03_duplicate_criterion PASSED [ 44%]
tests/test_output_validator.py::test_tc_val_04_unknown_criterion PASSED  [ 45%]
tests/test_output_validator.py::test_tc_val_05_score_out_of_range[26] PASSED [ 45%]
tests/test_output_validator.py::test_tc_val_05_score_out_of_range[25.5] PASSED [ 45%]
tests/test_output_validator.py::test_tc_val_05_score_out_of_range[-1] PASSED [ 46%]
tests/test_output_validator.py::test_tc_val_05_score_out_of_range[-0.5] PASSED [ 46%]
tests/test_output_validator.py::test_tc_val_06_score_is_not_a_half_step PASSED [ 46%]
tests/test_output_validator.py::test_tc_val_07_wrong_total PASSED        [ 47%]
tests/test_output_validator.py::test_tc_val_08_wrong_rubric_version PASSED [ 47%]
tests/test_output_validator.py::test_tc_val_09_criterion_without_evidence PASSED [ 48%]
tests/test_output_validator.py::test_tc_val_10_invented_quote PASSED     [ 48%]
tests/test_output_validator.py::test_tc_val_11_right_quote_wrong_page PASSED [ 48%]
tests/test_output_validator.py::test_tc_val_12_model_cannot_claim_another_provider PASSED [ 49%]
tests/test_output_validator.py::test_result_from_the_wrong_adapter_is_refused PASSED [ 49%]
tests/test_output_validator.py::test_changed_maximum_score PASSED        [ 49%]
tests/test_output_validator.py::test_all_problems_are_collected PASSED   [ 50%]
tests/test_output_validator.py::test_strange_numbers_are_refused[NaN] PASSED [ 50%]
tests/test_output_validator.py::test_strange_numbers_are_refused[Infinity] PASSED [ 50%]
tests/test_output_validator.py::test_strange_numbers_are_refused[1e400] PASSED [ 51%]
tests/test_output_validator.py::test_strange_numbers_are_refused[true] PASSED [ 51%]
tests/test_output_validator.py::test_strange_numbers_are_refused[null] PASSED [ 51%]
tests/test_output_validator.py::test_strange_numbers_are_refused["many"] PASSED [ 52%]
tests/test_output_validator.py::test_line_breaks_capitals_and_one_typo_do_not_matter PASSED [ 52%]
tests/test_output_validator.py::test_quote_may_run_over_several_paragraphs PASSED [ 53%]
tests/test_output_validator.py::test_tiny_segment_does_not_confirm_a_long_invented_quote PASSED [ 53%]
tests/test_output_validator.py::test_quote_must_come_from_the_cited_file PASSED [ 53%]
tests/test_scoring_and_states.py::test_final_score_is_the_exact_mean PASSED [ 54%]
tests/test_scoring_and_states.py::test_human_score_is_the_sum_of_the_criteria PASSED [ 54%]
tests/test_scoring_and_states.py::test_display_is_rounded_half_up_only_for_people PASSED [ 54%]
tests/test_scoring_and_states.py::test_database_refuses_floats_and_never_rounds_silently PASSED [ 55%]
tests/test_scoring_and_states.py::test_mean_with_three_digits_is_stored_exactly PASSED [ 55%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[draft-draft] PASSED [ 55%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[draft-evaluating] PASSED [ 56%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[draft-awaiting_verification] PASSED [ 56%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[draft-auto_finalized] PASSED [ 56%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[draft-manual_review_required] PASSED [ 57%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[draft-manually_finalized] PASSED [ 57%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_evaluations-awaiting_evaluations] PASSED [ 58%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_evaluations-awaiting_verification] PASSED [ 58%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_evaluations-auto_finalized] PASSED [ 58%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_evaluations-manual_review_required] PASSED [ 59%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_evaluations-manually_finalized] PASSED [ 59%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_evaluations-failed] PASSED [ 59%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-draft] PASSED [ 60%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-awaiting_evaluations] PASSED [ 60%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-evaluating] PASSED [ 60%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-auto_finalized] PASSED [ 61%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-manual_review_required] PASSED [ 61%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-manually_finalized] PASSED [ 61%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[evaluating-failed] PASSED [ 62%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_verification-draft] PASSED [ 62%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_verification-awaiting_evaluations] PASSED [ 62%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_verification-evaluating] PASSED [ 63%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_verification-awaiting_verification] PASSED [ 63%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_verification-manually_finalized] PASSED [ 64%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[awaiting_verification-failed] PASSED [ 64%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-draft] PASSED [ 64%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-awaiting_evaluations] PASSED [ 65%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-evaluating] PASSED [ 65%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-awaiting_verification] PASSED [ 65%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-auto_finalized] PASSED [ 66%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-manual_review_required] PASSED [ 66%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-manually_finalized] PASSED [ 66%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[auto_finalized-failed] PASSED [ 67%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-draft] PASSED [ 67%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-awaiting_evaluations] PASSED [ 67%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-evaluating] PASSED [ 68%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-awaiting_verification] PASSED [ 68%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-auto_finalized] PASSED [ 69%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-manual_review_required] PASSED [ 69%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manual_review_required-failed] PASSED [ 69%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-draft] PASSED [ 70%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-awaiting_evaluations] PASSED [ 70%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-evaluating] PASSED [ 70%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-awaiting_verification] PASSED [ 71%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-auto_finalized] PASSED [ 71%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-manual_review_required] PASSED [ 71%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-manually_finalized] PASSED [ 72%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[manually_finalized-failed] PASSED [ 72%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-draft] PASSED [ 72%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-awaiting_evaluations] PASSED [ 73%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-evaluating] PASSED [ 73%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-awaiting_verification] PASSED [ 74%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-auto_finalized] PASSED [ 74%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-manually_finalized] PASSED [ 74%]
tests/test_scoring_and_states.py::test_transitions_outside_the_diagram_are_refused[failed-failed] PASSED [ 75%]
tests/test_scoring_and_states.py::test_final_states_cannot_be_left PASSED [ 75%]
tests/test_scoring_and_states.py::test_compare_and_set_refuses_a_stale_status PASSED [ 75%]
tests/test_security.py::test_every_endpoint_except_health_and_login_needs_a_login PASSED [ 76%]
tests/test_security.py::test_forged_and_expired_tokens_are_refused PASSED [ 76%]
tests/test_security.py::test_role_and_active_flag_are_read_from_the_database_every_time PASSED [ 76%]
tests/test_security.py::test_login_hides_which_emails_exist_and_is_limited PASSED [ 77%]
tests/test_security.py::test_validation_errors_never_repeat_the_input PASSED [ 77%]
tests/test_security.py::test_tc_sec_01_student_cannot_reach_another_teams_submission PASSED [ 77%]
tests/test_security.py::test_tc_sec_02_only_evaluators_can_finalize PASSED [ 78%]
tests/test_security.py::test_tc_sec_03_evaluator_must_be_assigned PASSED [ 78%]
tests/test_security.py::test_organizers_see_only_their_own_hackathons PASSED [ 79%]
tests/test_security.py::test_role_matrix[POST-hackathons-organizer] PASSED [ 79%]
tests/test_security.py::test_role_matrix[POST-hackathons/13368542-1abc-46c3-9b64-d40f875c9540/rubrics-organizer] PASSED [ 79%]
tests/test_security.py::test_role_matrix[POST-rubrics/13368542-1abc-46c3-9b64-d40f875c9540/approve-organizer] PASSED [ 80%]
tests/test_security.py::test_role_matrix[POST-hackathons/13368542-1abc-46c3-9b64-d40f875c9540/evaluate-organizer] PASSED [ 80%]
tests/test_security.py::test_role_matrix[POST-submissions/13368542-1abc-46c3-9b64-d40f875c9540/evaluate-organizer] PASSED [ 80%]
tests/test_security.py::test_role_matrix[POST-hackathons/13368542-1abc-46c3-9b64-d40f875c9540/release-results-organizer] PASSED [ 81%]
tests/test_security.py::test_role_matrix[POST-hackathons/13368542-1abc-46c3-9b64-d40f875c9540/teams-student] PASSED [ 81%]
tests/test_security.py::test_role_matrix[POST-submissions-student] PASSED [ 81%]
tests/test_security.py::test_role_matrix[POST-submissions/13368542-1abc-46c3-9b64-d40f875c9540/submit-student] PASSED [ 82%]
tests/test_security.py::test_role_matrix[GET-reviews/pending-evaluator] PASSED [ 82%]
tests/test_security.py::test_role_matrix[POST-reviews/13368542-1abc-46c3-9b64-d40f875c9540/finalize-evaluator] PASSED [ 82%]
tests/test_security.py::test_role_matrix[GET-users-admin] PASSED         [ 83%]
tests/test_security.py::test_role_matrix[PATCH-users/13368542-1abc-46c3-9b64-d40f875c9540/role-admin] PASSED [ 83%]
tests/test_security.py::test_role_matrix[GET-audit-logs/verify-admin] PASSED [ 83%]
tests/test_security.py::test_team_members_cannot_judge_their_own_hackathon PASSED [ 84%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE final_results SET final_score = '99.000'] PASSED [ 84%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[DELETE FROM final_results] PASSED [ 85%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE evaluations SET calculated_total = '99.00'] PASSED [ 85%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[DELETE FROM evaluations] PASSED [ 85%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE criterion_scores SET score = '1.00'] PASSED [ 86%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[DELETE FROM evidence_references] PASSED [ 86%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE verification_results SET decision = 'auto_finalize_eligible'] PASSED [ 86%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE manual_reviews SET justification = 'changed afterwards, long enough to pass'] PASSED [ 87%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE manual_review_scores SET score = '1.00'] PASSED [ 87%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE rubric_criteria SET max_score = '99.00'] PASSED [ 87%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE rubrics SET title = 'changed'] PASSED [ 88%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[UPDATE audit_logs SET action = 'NOTHING'] PASSED [ 88%]
tests/test_security.py::test_tc_sec_04_the_database_refuses_to_change_results[DELETE FROM audit_logs] PASSED [ 88%]
tests/test_security.py::test_tc_sec_05_program_renamed_to_pdf_is_rejected PASSED [ 89%]
tests/test_security.py::test_tc_sec_06_large_files_are_rejected PASSED   [ 89%]
tests/test_security.py::test_uploads_use_generated_names_outside_any_public_folder PASSED [ 90%]
tests/test_security.py::test_tc_sec_07_students_see_nothing_before_the_release PASSED [ 90%]
tests/test_security.py::test_tc_sec_08_responses_contain_no_prompts_and_no_keys PASSED [ 90%]
tests/test_security.py::test_unexpected_errors_show_no_details PASSED    [ 91%]
tests/test_security.py::test_csv_cells_cannot_start_a_formula PASSED     [ 91%]
tests/test_security.py::test_review_request_refuses_extra_fields PASSED  [ 91%]
tests/test_security.py::test_token_contains_only_the_user_id PASSED      [ 92%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-01] PASSED [ 92%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-02] PASSED [ 92%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-03-exactly-5-is-allowed] PASSED [ 93%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-04] PASSED [ 93%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-05] PASSED [ 93%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-06] PASSED [ 94%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-07-A-higher-than-B] PASSED [ 94%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-08] PASSED [ 95%]
tests/test_verification_engine.py::test_difference_rule[TC-VER-09] PASSED [ 95%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[TC-VER-10] PASSED [ 95%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[TC-VER-11] PASSED [ 96%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[TC-VER-12] PASSED [ 96%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[TC-VER-13] PASSED [ 96%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[TC-VER-14] PASSED [ 97%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[TC-VER-15] PASSED [ 97%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[different-input-package] PASSED [ 97%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[still-running] PASSED [ 98%]
tests/test_verification_engine.py::test_unusable_evaluations_are_never_finalized[valid-but-no-total] PASSED [ 98%]
tests/test_verification_engine.py::test_tc_ver_16_criterion_flag_does_not_change_the_decision PASSED [ 98%]
tests/test_verification_engine.py::test_suspected_prompt_injection_goes_to_a_human_even_when_scores_agree PASSED [ 99%]
tests/test_verification_engine.py::test_interrupted_job_is_never_finalized PASSED [ 99%]
tests/test_verification_engine.py::test_rule_holds_for_every_possible_pair_of_totals PASSED [100%]

============================ 281 passed in 41.32s =============================
```

</details>
Latest PostgreSQL run passed 10 tests across appeals and workspaces. The production frontend build passed with the certificate route included.
