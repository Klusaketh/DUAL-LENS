# Dual Lens — API Specification (v1)

## Pilot features

POST /workspaces/{space_id}/events/{event_id} links owned unreleased events. POST /reports/submissions/{submission_id}/certificate issues a personal certificate after release. GET /reports/certificates/{certificate_id} provides public verification with no scores or contact details. Event metrics group usage by provider and model with nullable estimated_usd.

| Item | Value |
|---|---|
| Project | Dual Lens — Team Deep Spark |
| Version | 0.2 (implemented in the prototype; section 13 lists additions and differences) |
| Date | 2026-12-05 |
| Base URL | `/api/v1` |
| Format | JSON over HTTPS (file uploads: `multipart/form-data`) |

Endpoints marked **(added)** are not in the spec's suggested list; each one is needed for a requirement (reason given).

---

## 1. Conventions

### 1.1 Authentication
Every endpoint except `GET /health` needs `Authorization: Bearer <Supabase access token>`. The backend verifies the token and loads the user's role from the database.

Roles: `student`, `organizer`, `evaluator`, `admin`. "Owner" = the organizer who created the hackathon. "Assigned evaluator" = evaluator listed in `hackathon_evaluators`.

### 1.2 Error format (same for every error)

```json
{
  "error": {
    "code": "INVALID_STATE",
    "message": "This submission has already been finalized.",
    "details": {"current_status": "auto_finalized"},
    "request_id": "8f1c2a7e-..."
  }
}
```

| HTTP | Codes |
|---|---|
| 400 | `BAD_REQUEST`, `FILE_REJECTED`, `DEADLINE_PASSED` |
| 401 | `UNAUTHENTICATED` |
| 403 | `FORBIDDEN` (role is wrong) |
| 404 | `NOT_FOUND` (also used when a user may not know the object exists) |
| 409 | `INVALID_STATE`, `ALREADY_FINALIZED`, `RUBRIC_NOT_APPROVED`, `DUPLICATE` |
| 413 | `FILE_TOO_LARGE` |
| 422 | `VALIDATION_ERROR` (field-level `details.fields`) |
| 429 | `RATE_LIMITED` |
| 500 | `INTERNAL_ERROR` (generic message only) |

### 1.3 Idempotency
`POST .../evaluate` and `POST /reviews/{id}/finalize` require an `Idempotency-Key` header (UUID). Repeating the request with the same key returns the original result instead of doing the work again.

### 1.4 Numbers
Scores are sent as JSON **strings** (e.g. `"82.50"`) so no precision is lost between Python `Decimal` and JavaScript. Timestamps are ISO-8601 UTC.

### 1.5 Pagination
List endpoints accept `?limit=` (default 20, max 100) and `?cursor=` and return `{ "items": [...], "next_cursor": "..." }`.

### 1.6 What is never returned
API keys, prompt templates, Supabase service keys, storage credentials. Raw model responses only to organizer (own hackathon), assigned evaluator and admin. Students never receive evaluation internals.

---

## 2. System

### GET `/health` **(added — FR-ADM-02)**
Role: none. Response `200 {"status":"ok","database":"ok","providers_configured":{"openai":true,"anthropic":true}}`. Never reveals key values.

## 3. Users

### GET `/users/me`
Role: any logged-in user. Response `200`:
```json
{"id":"b1f...","email":"student@kluniversity.in","full_name":"Example Student","role":"student"}
```
Errors: 401.

### PATCH `/users/me` **(added — FR-AUTH-06)**
Role: any. Request `{"full_name":"New Name"}` (1–120 chars). Response `200` user. Errors: 401, 422. Role cannot be changed here (extra fields rejected).

### GET `/users`
Role: admin. Query: `role`, `q` (name/email search). Response: paginated users. Errors: 401, 403.

### PATCH `/users/{id}/role` **(added — FR-ADM-01)**
Role: admin. Request `{"role":"evaluator"}`. Response `200` user. Audited (`USER_ROLE_CHANGED`). Errors: 401, 403, 404, 422.

## 4. Hackathons

### POST `/hackathons`
Role: organizer.
Request:
```json
{
  "title": "KLU Hack Horizon 2026",
  "description": "One-day hackathon",
  "problem_statement": "Build ...",
  "submission_deadline": "2026-12-20T12:30:00Z",
  "registration_deadline": "2026-12-18T12:30:00Z"
}
```
Validation: title 3–200 chars; problem statement required; deadlines in the future. `registration_deadline` is optional (Phase 2.3): teams are created and changed until then, submissions until the submission deadline. Empty means "until the submission deadline". It must not be after the submission deadline (422).
Every hackathon response also has `registration_deadline` and `registration_open`.
Response `201` hackathon (`status: "draft"`). Errors: 401, 403, 422.

### GET `/hackathons`
Role: any. Students see `open`, `closed`, `completed`; organizers see their own; evaluators see assigned; admin sees all. Response: paginated list.

### GET `/hackathons/{id}`
Role: as above. Response: hackathon + `active_rubric` (approved version summary). Errors: 404.

### PATCH `/hackathons/{id}`
Role: owner. Allowed fields: title, description, problem_statement, submission_deadline, registration_deadline, status (`draft → open → closed`). Rejected once status is `evaluating` or later (409 `INVALID_STATE`). Errors: 403, 404, 409, 422.

### POST `/hackathons/{id}/evaluators` **(added — FR-HACK-04)**
Role: owner. Request `{"user_id":"..."}` (user must have role evaluator). Response `201`. Errors: 404, 409 `DUPLICATE`, 422.

### POST `/hackathons/{id}/teams` **(added — FR-TEAM-01)**
Role: student. Request `{"name":"Deep Spark"}`. Creates team, caller = leader. Errors: 409 `DUPLICATE` (name taken, or caller already in a team for this hackathon), 400 `DEADLINE_PASSED` (after the registration deadline).

### POST `/teams/{id}/members` **(added — FR-TEAM-02)**
Role: team leader. Request `{"email":"member@kluniversity.in"}`. Errors: 404 (no such student), 409 (already in a team), 400 `DEADLINE_PASSED` (after the registration deadline).

### DELETE `/hackathons/{id}/teams/{team_id}/members/{user_id}` **(added — Phase 2.3)**
Role: owner. Removes a member before the registration deadline. Never the leader, and never after the team has submitted (the project keeps the members it was submitted by). Response: the team. Audit `TEAM_MEMBER_REMOVED`. Errors: 400 `DEADLINE_PASSED`, 404, 409 `INVALID_STATE`.

### POST `/hackathons/{id}/release-results` **(added — FR-HACK-07)**
Role: owner. Allowed only when every submission is `auto_finalized`, `manually_finalized` or `failed`. Sets `results_released_at`. Errors: 409 with the count of unfinished submissions.

## 5. Rubrics

### POST `/hackathons/{id}/rubrics`
Role: owner. Creates a **draft** rubric with the next version number.
Request:
```json
{
  "title": "Main rubric",
  "total_max_score": "100",
  "criteria": [
    {"criterion_key": "innovation", "name": "Innovation", "description": "Originality of the idea",
     "max_score": "20", "evaluation_guidance": "Reward novel approaches ...",
     "scoring_bands": [{"min": "16", "max": "20", "label": "Excellent", "descriptor": "..."}]},
    {"criterion_key": "technical_implementation", "name": "Technical Implementation", "description": "...",
     "max_score": "25", "evaluation_guidance": "..."}
  ]
}
```
Validation: unique `criterion_key` (pattern `^[a-z][a-z0-9_]{1,49}$`); `max_score > 0`, multiple of 0.5. (The sum check happens on approval, so drafts can be incomplete.)
Response `201` rubric with `version`, `status: "draft"`. Errors: 403, 404, 422.

### GET `/hackathons/{id}/rubrics`
Role: owner, assigned evaluator, admin (all versions); students (approved active version only). Response: list with version, status, approved_at.

### GET `/rubrics/{id}`
Role: as above. Response: rubric with criteria and `content_hash` (approved only).

### PATCH `/rubrics/{id}` **(added — FR-RUB-05)**
Role: owner. Draft rubrics only; approved → 409 `INVALID_STATE` ("create a new version").

### POST `/rubrics/{id}/approve`
Role: owner.
Validation: status is `draft`; at least one criterion; sum of `max_score` = `total_max_score` = 100.
Effect: status `approved`, `content_hash` computed, `approved_by/at` set, becomes the hackathon's `active_rubric_id` (only allowed before evaluation starts). Audited.
Response `200`:
```json
{"id":"r12...","version":2,"status":"approved","content_hash":"3b9a...","approved_at":"2026-12-05T10:00:00Z"}
```
Errors: 409 `INVALID_STATE`, 422 `VALIDATION_ERROR` with `details: {"sum_of_criteria":"95","expected":"100"}`.

## 6. Submissions

### POST `/submissions`
Role: student (team member). Request:
```json
{"hackathon_id":"h1...","project_title":"Dual Lens","project_description":"...",
 "github_url":"https://github.com/deep-spark/dual-lens","demo_url":"https://...","additional_info":"",
 "problem_statement":"...","proposed_solution":"...","tech_stack":"Python, FastAPI, Next.js"}
```
The last three fields (Phase 2.5) are optional (up to 5000, 5000 and 500 characters). Both AI evaluators receive them inside the student-written part of the prompt; they are scanned for prompt injection like the description.
Validation: caller is in a team for this hackathon; one submission per team; URLs must be `https://`; before deadline.
Response `201` (`status: "draft"`). Errors: 400 `DEADLINE_PASSED`, 409 `DUPLICATE`, 422.

### GET `/submissions`
Role: students → own team's; organizer → `?hackathon_id=` of own hackathons; evaluator → assigned; admin → all. Filter `status`.

### GET `/submissions/{id}`
Role: see `can_view_submission` (LLD §12). Response includes files with extraction status. Students get **no** evaluation data until results are released. Errors: 404.

### POST `/submissions/{id}/files`
Role: team member. `multipart/form-data`, field `file`, optional field `category`: `presentation`, `documentation` or `supporting` (default; Phase 2.5).
Validation: ≤ 15 MB; ≤ 5 active files; content must be real PDF/DOCX/PPTX; submission is `draft` and before deadline.
Response `201`:
```json
{"id":"f9...","original_filename":"project_report.pdf","detected_mime_type":"application/pdf",
 "size_bytes":1830221,"sha256":"a3f1...","extraction_status":"extracted","page_count":14,"category":"presentation"}
```
Errors: 400 `FILE_REJECTED` (`details.reason`: `UNSUPPORTED_TYPE`, `CORRUPT_FILE`, `ARCHIVE_TOO_LARGE`), 409 `INVALID_STATE`, 413 `FILE_TOO_LARGE`.

### DELETE `/submissions/{id}/files/{file_id}` **(added — FR-SUB-06)**
Role: team member, draft only. Marks the file inactive (kept for audit). Response `204`.

### PATCH `/submissions/{id}/files/{file_id}` **(added — Phase 2.5)**
Role: team member, draft only. Request `{"category":"documentation"}`. Response: the file. Audit `FILE_CATEGORY_CHANGED`.

### GET `/submissions/{id}/history` **(added — Phase 2.5)**
Role: student in the team. The team's own history from the audit log, newest first: team created, members added or removed, draft created and changed, files uploaded, removed or recategorized, submitted, reopened. Evaluation, verification and review events are never included. Each entry: `action`, `at`, `actor_name`, `detail` (a file name or a person's name). Errors: 403 for other roles, 404 for students outside the team.

### POST `/submissions/{id}/submit` **(added — FR-SUB-06, LLD §15)**
Role: team member. Requires ≥ 1 file with `extraction_status = extracted`. `draft → awaiting_evaluations`. Errors: 409 (`NO_USABLE_CONTENT` in details), 400 `DEADLINE_PASSED`.

### POST `/submissions/{id}/send-to-review` **(added — OD-12)**
Role: owner. `failed → manual_review_required`. Errors: 409.

## 7. Evaluations

### POST `/submissions/{id}/evaluate`
Role: owner. Header `Idempotency-Key`.
Validation: status `awaiting_evaluations`; hackathon has an approved active rubric; deadline passed *(OD-15)*.
Effect: locks `rubric_id` on the submission, creates `evaluation_jobs` row, starts background job.
Response `202`:
```json
{"job_id":"j7...","attempt_number":1,"status":"queued","submission_status":"awaiting_evaluations"}
```
Errors: 409 `INVALID_STATE` / `RUBRIC_NOT_APPROVED`, 429 `RATE_LIMITED`.

### POST `/hackathons/{id}/evaluate` **(added — FR-EVAL-01)**
Role: owner. Same as above for every `awaiting_evaluations` submission. Response `202 {"jobs_created": 18, "skipped": 2}`.

### GET `/submissions/{id}/evaluations`
Role: owner, assigned evaluator, admin. Response: jobs with both evaluations (summary).
```json
{"items":[{"job_id":"j7...","attempt_number":1,"status":"completed","evaluations":[
  {"id":"e1...","slot":"A","provider":"openai","model_id":"<configured>","status":"valid","calculated_total":"82.00"},
  {"id":"e2...","slot":"B","provider":"anthropic","model_id":"<configured>","status":"valid","calculated_total":"85.00"}]}]}
```
Students → 404.

### GET `/evaluations/{id}`
Role: owner, assigned evaluator, admin. Full result: criterion scores, feedback, evidence (with `is_verified`, `match_ratio`), strengths, weaknesses, recommendations, limitations, validation errors, token usage, timestamps. `raw_response` included only with `?include_raw=true`.

## 8. Verification

### GET `/submissions/{id}/verification`
Role: owner, assigned evaluator, admin.
Response `200`:
```json
{
  "job_id": "j7...",
  "decision": "auto_finalize_eligible",
  "total_a": "80.00",
  "total_b": "85.00",
  "difference": "5.00",
  "threshold": "5.00",
  "reasons": [],
  "criterion_differences": [
    {"criterion_key":"innovation","score_a":"16","score_b":"18","difference":"2","flagged":false}
  ],
  "engine_version": "1.0.0",
  "final_result": {"source":"auto","final_score":"82.500","display_score":"82.50","aggregation_method":"mean_of_two_v1"}
}
```
Example (manual): `"decision":"manual_review_required","reasons":["EVALUATION_B_FAILED"],"total_b":null,"difference":null,"final_result":null`.
Errors: 404 (no verification yet).

## 9. Human review

### GET `/reviews/pending`
Role: evaluator (assigned hackathons only). Response: list of `{review_id, submission_id, project_title, hackathon_title, reasons, created_at}`.

### GET `/reviews/{id}`
Role: assigned evaluator; owner and admin read-only. Response: submission info, problem statement, approved rubric, **full** evaluation A and B, verification result (difference, reasons, criterion differences), evidence with verification status, validation errors.

### POST `/reviews/{id}/finalize`
Role: assigned evaluator (not on a team in that hackathon). Header `Idempotency-Key`.
Request:
```json
{
  "criterion_scores": [
    {"criterion_key":"innovation","score":"17"},
    {"criterion_key":"technical_implementation","score":"20.5"}
  ],
  "justification": "Evaluator A missed the deployment section on page 9; the implementation evidence supports 20.5 ..."
}
```
Validation: every rubric criterion exactly once; `0 ≤ score ≤ max`; multiple of 0.5; justification ≥ 30 characters after trimming. Reviewer and time are taken from the token and server clock (any such fields in the body are rejected).
Response `200`:
```json
{"review_id":"m3...","status":"finalized","final_score":"80.500","submission_status":"manually_finalized","finalized_at":"2026-12-21T09:14:03Z"}
```
Errors: 403, 404, 409 `ALREADY_FINALIZED`, 422.

## 10. Reports

### GET `/reports/hackathons/{id}`
Role: owner, admin. Response:
```json
{"hackathon_id":"h1...","total_submissions":20,"draft":0,"awaiting_evaluations":0,"evaluating":1,
 "auto_finalized":12,"manual_review_required":4,"manually_finalized":2,"failed":1,
 "evaluations_failed":3,"evaluations_validation_failed":5}
```

### GET `/reports/submissions/{id}`
Role: owner, assigned evaluator, admin → full internal report (FR-REP-01). Student of that team → **student view** only after release: `{project_title, final_score_display, criteria:[{name, max_score, final_score}], strengths, recommendations}`. No raw outputs, evidence checks or reviewer justification.

### GET `/reports/hackathons/{id}/export.csv` **(added — FR-REP-04, Should)**
Role: owner, admin. CSV of team, total A, total B, difference, decision, final score, source.

## 11. Audit

### GET `/audit-logs` **(added — FR-AUD-04)**
Role: admin (all); owner (`?hackathon_id=` of own). Filters: `entity_type`, `entity_id`, `action`, `from`, `to`. Response: paginated records (details shown without secrets).

### GET `/audit-logs/verify` **(added — FR-AUD-03)**
Role: admin. Response `{"ok": true, "records_checked": 1532}` or `{"ok": false, "first_broken_sequence_no": 811}`.

---

## 12. Endpoint summary

| Method | URL | Role | Spec / added |
|---|---|---|---|
| GET | /health | public | added |
| GET | /users/me | any | spec |
| PATCH | /users/me | any | added |
| GET | /users | admin | spec |
| PATCH | /users/{id}/role | admin | added |
| POST | /hackathons | organizer | spec |
| GET | /hackathons | any | spec |
| GET | /hackathons/{id} | any (scoped) | spec |
| PATCH | /hackathons/{id} | owner | spec |
| POST | /hackathons/{id}/evaluators | owner | added |
| POST | /hackathons/{id}/teams | student | added |
| POST | /teams/{id}/members | team leader | added |
| DELETE | /hackathons/{id}/teams/{team_id}/members/{user_id} | owner | added (2.3) |
| POST | /hackathons/{id}/release-results | owner | added |
| POST | /hackathons/{id}/rubrics | owner | spec |
| GET | /hackathons/{id}/rubrics | scoped | spec |
| GET | /rubrics/{id} | scoped | spec |
| PATCH | /rubrics/{id} | owner | added |
| POST | /rubrics/{id}/approve | owner | spec |
| POST | /submissions | student | spec |
| GET | /submissions | scoped | spec |
| GET | /submissions/{id} | scoped | spec |
| POST | /submissions/{id}/files | team member | spec |
| DELETE | /submissions/{id}/files/{file_id} | team member | added |
| PATCH | /submissions/{id}/files/{file_id} | team member | added (2.5) |
| GET | /submissions/{id}/history | team member | added (2.5) |
| POST | /submissions/{id}/submit | team member | added |
| POST | /submissions/{id}/send-to-review | owner | added |
| POST | /submissions/{id}/evaluate | owner | spec |
| POST | /hackathons/{id}/evaluate | owner | added |
| GET | /submissions/{id}/evaluations | owner / evaluator / admin | spec |
| GET | /evaluations/{id} | owner / evaluator / admin | spec |
| GET | /submissions/{id}/verification | owner / evaluator / admin | spec |
| GET | /reviews/pending | evaluator | spec |
| GET | /reviews/{id} | evaluator (+ owner, admin read) | spec |
| POST | /reviews/{id}/finalize | assigned evaluator | spec |
| GET | /reports/hackathons/{id} | owner / admin | spec |
| GET | /reports/submissions/{id} | scoped (student view after release) | spec |
| GET | /reports/hackathons/{id}/export.csv | owner / admin | added |
| GET | /audit-logs | admin / owner | added |
| GET | /audit-logs/verify | admin | added |

FastAPI will also generate an OpenAPI document at `/docs` from the real code; this file will be updated to match it in each phase.

---

## 13. Additions and differences in the prototype

The exact, always current schema is shown at `http://localhost:8000/docs` while the backend runs.

**Added endpoints**

| Method | Path | Role | Purpose |
|---|---|---|---|
| POST | /auth/login | public | Prototype only: email and password give a signed JWT. Supabase Auth replaces it. |
| GET | /hackathons/{id}/evaluators | owner | Assigned and still available evaluators |
| GET | /hackathons/{id}/teams | owner, admin, student (own team) | Teams and members |
| PATCH | /submissions/{id} | team member | Change a draft |
| POST | /submissions/{id}/reopen | team member | Submitted back to draft, until the deadline (OD-17) |
| GET | /submissions/{id}/files/{file_id}/download | who may see the submission | Download as attachment |

**Differences**

- `GET /health` also returns `ai_mode` (`mock` or `real`).
- `GET /reports/hackathons/{id}` also returns `awaiting_verification` and one row per submission (`submissions`).
- `GET /evaluations/{id}` returns `raw_response` only with `?include_raw=true`.
- Students also see hackathons that are being evaluated.
- The page cursor is an encoded position. `GET /reviews/pending` returns the whole queue without paging.
- `PATCH /rubrics/{id}` expects the complete rubric, not single fields.
- Requests larger than 16 MB are refused with 413 before the body is read.

## Sprint 1 local verification

Run backend migrations against a dedicated PostgreSQL database with python -m app.database.migrate. Start the app as in README. In Settings a student requests organizer access. An administrator reviews requests. An organizer can group owned events and invite judges by email address. An active evaluator with that address accepts in Settings within seven days. Access remains event-specific. These are in-app invitations. Multi-owner tenancy and outgoing invitations remain pending.

Hosted mode requires AUTH_MODE=supabase, SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY on the backend and NEXT_PUBLIC_AUTH_MODE=supabase, NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY in the frontend build. Use only the publishable client identifier. Keep private keys server-side. Enable email confirmation and Google login, allow the login callback and reset query, and configure Mailjet SMTP in Supabase Auth. Use a fresh database without demo accounts. Bootstrap an administrator separately. Hosted login validates each bearer token with the configured Auth user endpoint. Never publish demo mode.
