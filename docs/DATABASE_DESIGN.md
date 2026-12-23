# Dual Lens — Database Design

| Item | Value |
|---|---|
| Project | Dual Lens — Team Deep Spark |
| Document version | 0.2 |
| Date | 2026-12-04 |
| Database | Supabase PostgreSQL |
| Status | **Used by the prototype on SQLite** (through SQLAlchemy). The PostgreSQL migrations exist since 2026-12-15 (Phase 2 slice 2.1, section 8) and are tested on a local PostgreSQL 17; they are not yet applied to a Supabase project. Section 9 lists the differences. |

---

## 1. Design principles (in simple words)

1. **Each important thing gets its own table.** Scores, evidence and reviews are rows with columns, not one big JSON blob. That lets the database itself refuse bad data (e.g. a score above the maximum).
2. **UUID primary keys** everywhere (`gen_random_uuid()`), so IDs can't be guessed in URLs.
3. **Nothing important is overwritten.** AI results, verification results, human reviews and final results are separate rows. A human score never replaces an AI score.
4. **Exact numbers.** All scores are `NUMERIC(6,2)`. Final scores are `NUMERIC(7,3)` so the mean is always stored exactly, even if a later decision (OD-06) allows two-decimal criterion scores (e.g. (82.25 + 85.5) / 2 = 83.875). No floating point.
5. **The database enforces the most dangerous rules too**, not only Python: one final result per submission, immutable approved rubrics, append-only audit log.
6. **JSONB only for flexible or raw data**: raw provider responses, scoring bands, audit details, reason lists.

## 2. Changes from the spec's proposed entity list

The spec lists 15 entities and allows changes with justification. We keep all 15 and add 4:

| Added table | Why |
|---|---|
| `hackathon_evaluators` | Evaluators must only see reviews for hackathons they are assigned to (Part 8 "assigned manual-review submissions"). |
| `document_segments` | Evidence must be checked against real extracted text with page/slide/paragraph numbers (Part 5.3, Part 6). A separate table makes this lookup simple and fast. |
| `manual_review_scores` | Human criterion scores need the same range checks as AI scores (Part 8 "validate the human score"). Stored as rows, not JSON. |
| `final_results` | The spec requires "the verification decision must be stored separately from the final score". One row per submission, protected by a unique constraint → double finalization is impossible. |

## 3. Enumerated types

| Type | Values |
|---|---|
| `user_role` | `student`, `organizer`, `evaluator`, `admin` |
| `hackathon_status` | `draft`, `open`, `closed`, `evaluating`, `completed` |
| `rubric_status` | `draft`, `approved`, `archived` |
| `submission_status` | `draft`, `awaiting_evaluations`, `evaluating`, `awaiting_verification`, `auto_finalized`, `manual_review_required`, `manually_finalized`, `failed` |
| `extraction_status` | `pending`, `extracted`, `empty`, `needs_ocr`, `failed`, `unsupported` |
| `job_status` | `queued`, `running`, `completed`, `failed` |
| `evaluation_status` | `pending`, `running`, `valid`, `validation_failed`, `failed` |
| `ai_provider` | `openai`, `anthropic` |
| `verification_decision` | `auto_finalize_eligible`, `manual_review_required` |
| `review_status` | `pending`, `finalized` |
| `final_source` | `auto`, `manual` |

Note: the spec's status list mixes submission-level and evaluation-level states. We split them: `validation_failed` belongs to **one evaluation** (A or B); the **submission** then moves to `manual_review_required`. Transitions are in `LLD.md` §15.

## 4. Entity relationship diagram

```mermaid
erDiagram
    users ||--o{ hackathons : "creates"
    users ||--o{ team_members : "is"
    users ||--o{ hackathon_evaluators : "assigned as"
    hackathons ||--o{ hackathon_evaluators : "has"
    hackathons ||--o{ teams : "has"
    hackathons ||--o{ rubrics : "has versions"
    hackathons ||--o{ submissions : "receives"
    teams ||--o{ team_members : "has"
    teams ||--o| submissions : "makes"
    rubrics ||--|{ rubric_criteria : "contains"
    rubrics ||--o{ submissions : "locked to"
    submissions ||--o{ submission_files : "has"
    submission_files ||--o{ document_segments : "extracted into"
    submissions ||--o{ evaluation_jobs : "has attempts"
    evaluation_jobs ||--|{ evaluations : "runs A and B"
    evaluations ||--o{ criterion_scores : "has"
    rubric_criteria ||--o{ criterion_scores : "scored by"
    criterion_scores ||--o{ evidence_references : "supported by"
    submission_files ||--o{ evidence_references : "cited in"
    evaluation_jobs ||--o| verification_results : "verified by"
    verification_results ||--o| manual_reviews : "may require"
    manual_reviews ||--o{ manual_review_scores : "has"
    rubric_criteria ||--o{ manual_review_scores : "scored by"
    submissions ||--o| final_results : "ends with"
    users ||--o{ audit_logs : "acts in"

    users {
        uuid id PK "same as auth.users.id"
        text email UK
        text full_name
        user_role role
        boolean is_active
        timestamptz created_at
    }
    hackathons {
        uuid id PK
        text title
        text problem_statement
        timestamptz submission_deadline
        hackathon_status status
        uuid active_rubric_id FK
        timestamptz results_released_at
        uuid created_by FK
    }
    hackathon_evaluators {
        uuid hackathon_id PK
        uuid user_id PK
        uuid assigned_by FK
    }
    teams {
        uuid id PK
        uuid hackathon_id FK
        text name
        uuid created_by FK
    }
    team_members {
        uuid team_id PK
        uuid user_id PK
        uuid hackathon_id FK "for one-team rule"
        text member_role
    }
    rubrics {
        uuid id PK
        uuid hackathon_id FK
        int version
        rubric_status status
        numeric total_max_score
        text content_hash
        uuid approved_by FK
        timestamptz approved_at
    }
    rubric_criteria {
        uuid id PK
        uuid rubric_id FK
        text criterion_key
        text name
        numeric max_score
        text evaluation_guidance
        jsonb scoring_bands
        int display_order
    }
    submissions {
        uuid id PK
        uuid hackathon_id FK
        uuid team_id FK
        uuid rubric_id FK
        text project_title
        text github_url
        text demo_url
        submission_status status
        timestamptz submitted_at
    }
    submission_files {
        uuid id PK
        uuid submission_id FK
        text storage_path
        text original_filename
        text detected_mime_type
        bigint size_bytes
        text sha256
        extraction_status extraction_status
    }
    document_segments {
        uuid id PK
        uuid file_id FK
        text segment_type
        int segment_number
        text content
    }
    evaluation_jobs {
        uuid id PK
        uuid submission_id FK
        int attempt_number
        job_status status
        text input_package_hash
        text prompt_version
        text idempotency_key UK
    }
    evaluations {
        uuid id PK
        uuid job_id FK
        ai_provider provider
        text model_id
        evaluation_status status
        jsonb raw_response
        numeric calculated_total
        numeric reported_total
        int input_tokens
        int output_tokens
    }
    criterion_scores {
        uuid id PK
        uuid evaluation_id FK
        uuid criterion_id FK
        numeric score
        numeric max_score
        text feedback
    }
    evidence_references {
        uuid id PK
        uuid criterion_score_id FK
        uuid file_id FK
        int location_number
        text excerpt
        boolean is_verified
        numeric match_ratio
    }
    verification_results {
        uuid id PK
        uuid job_id FK
        uuid submission_id FK
        verification_decision decision
        numeric total_a
        numeric total_b
        numeric difference
        numeric threshold
        jsonb reasons
        jsonb criterion_differences
    }
    manual_reviews {
        uuid id PK
        uuid submission_id FK
        uuid verification_result_id FK
        review_status status
        uuid reviewer_id FK
        numeric final_score
        text justification
        timestamptz finalized_at
    }
    manual_review_scores {
        uuid id PK
        uuid manual_review_id FK
        uuid criterion_id FK
        numeric score
    }
    final_results {
        uuid id PK
        uuid submission_id FK "UNIQUE"
        final_source source
        numeric final_score
        text aggregation_method
        uuid verification_result_id FK
        uuid manual_review_id FK
        timestamptz finalized_at
    }
    audit_logs {
        uuid id PK
        bigint sequence_no UK
        uuid actor_id FK
        text actor_type
        text action
        text entity_type
        uuid entity_id
        jsonb details
        text prev_hash
        text record_hash
        timestamptz created_at
    }
```

## 5. Table definitions

Common columns not repeated below: every table has `created_at timestamptz NOT NULL DEFAULT now()`; mutable tables also have `updated_at timestamptz` maintained by a trigger.

### 5.1 `users`
Profile row for each Supabase Auth user.

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK, FK → `auth.users(id)` ON DELETE RESTRICT |
| email | text | NOT NULL, UNIQUE |
| full_name | text | NOT NULL, 1–120 chars |
| role | user_role | NOT NULL DEFAULT `student` |
| is_active | boolean | NOT NULL DEFAULT true |

Role changes only through the admin API (audited). The role is **never** read from `auth.users.raw_user_meta_data`, because users can edit their own metadata.

### 5.2 `hackathons`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| title | text | NOT NULL |
| description | text | |
| problem_statement | text | NOT NULL |
| submission_deadline | timestamptz | NOT NULL |
| status | hackathon_status | NOT NULL DEFAULT `draft` |
| active_rubric_id | uuid | FK → rubrics(id), NULL until a rubric is approved |
| results_released_at | timestamptz | NULL = not released |
| created_by | uuid | FK → users(id), NOT NULL |

Index: `(status, submission_deadline)`.

### 5.3 `hackathon_evaluators`

| Column | Type | Constraints |
|---|---|---|
| hackathon_id | uuid | PK part, FK → hackathons |
| user_id | uuid | PK part, FK → users (role must be `evaluator`, checked in API) |
| assigned_by | uuid | FK → users |

### 5.4 `teams` and `team_members`

`teams`: id PK; hackathon_id FK NOT NULL; name NOT NULL; created_by FK. **UNIQUE (hackathon_id, name).**

`team_members`: team_id FK, user_id FK, hackathon_id FK (copied from the team), member_role text CHECK in (`leader`,`member`). PK (team_id, user_id). **UNIQUE (hackathon_id, user_id)** → a student can be in only one team per hackathon. A trigger checks `hackathon_id` matches the team's hackathon.

### 5.5 `rubrics`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| hackathon_id | uuid | FK NOT NULL |
| version | int | NOT NULL, ≥ 1, **UNIQUE (hackathon_id, version)** |
| title | text | NOT NULL |
| total_max_score | numeric(6,2) | NOT NULL, CHECK = 100 *(A-01)* |
| status | rubric_status | NOT NULL DEFAULT `draft` |
| content_hash | text | SHA-256 of the canonical JSON of the rubric; set on approval |
| approved_by / approved_at | uuid / timestamptz | NOT NULL when status = `approved` (CHECK) |

**Immutability trigger:** once `status = 'approved'`, any UPDATE except `approved → archived` is rejected, and INSERT/UPDATE/DELETE on its `rubric_criteria` is rejected.

### 5.6 `rubric_criteria`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| rubric_id | uuid | FK NOT NULL ON DELETE CASCADE (only drafts can be deleted) |
| criterion_key | text | NOT NULL, pattern `^[a-z][a-z0-9_]{1,49}$`, **UNIQUE (rubric_id, criterion_key)** |
| name | text | NOT NULL |
| description | text | NOT NULL |
| max_score | numeric(6,2) | NOT NULL, CHECK > 0 and multiple of 0.5 |
| evaluation_guidance | text | NOT NULL |
| scoring_bands | jsonb | optional, e.g. `[{"min":16,"max":20,"label":"Excellent","descriptor":"..."}]` |
| display_order | int | NOT NULL |

Approval check (in the service and repeated in a trigger): `SUM(max_score) = total_max_score`.

### 5.7 `submissions`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| hackathon_id | uuid | FK NOT NULL |
| team_id | uuid | FK NOT NULL, **UNIQUE (hackathon_id, team_id)** |
| rubric_id | uuid | FK → rubrics, NULL until evaluation starts, then fixed |
| project_title | text | NOT NULL |
| project_description | text | NOT NULL |
| github_url / demo_url | text | optional, must start with `https://` |
| additional_info | text | optional |
| status | submission_status | NOT NULL DEFAULT `draft` |
| submitted_by | uuid | FK → users |
| submitted_at | timestamptz | |

Index: `(hackathon_id, status)`. Status changes only via the backend's transition function (compare-and-set, see LLD §15).

### 5.8 `submission_files`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| submission_id | uuid | FK NOT NULL |
| storage_path | text | NOT NULL, UNIQUE; format `{hackathon_id}/{submission_id}/{file_id}.{ext}` |
| original_filename | text | NOT NULL (display only, sanitised) |
| detected_mime_type | text | NOT NULL, one of PDF / DOCX / PPTX MIME types |
| size_bytes | bigint | NOT NULL, CHECK ≤ 15 MB *(OD-18)* |
| sha256 | text | NOT NULL, 64 hex chars |
| extraction_status | extraction_status | NOT NULL DEFAULT `pending` |
| extraction_error | text | |
| page_count | int | pages / slides / paragraphs found |
| uploaded_by | uuid | FK → users |
| is_active | boolean | NOT NULL DEFAULT true (false when replaced by a resubmission; never deleted while referenced) |

### 5.9 `document_segments`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| file_id | uuid | FK NOT NULL |
| segment_type | text | CHECK in (`page`,`slide`,`paragraph`,`notes`) |
| segment_number | int | NOT NULL, ≥ 1 |
| content | text | NOT NULL (normalised text) |

UNIQUE (file_id, segment_type, segment_number). Index on `file_id`.

### 5.10 `evaluation_jobs`
One row per evaluation attempt of a submission.

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| submission_id | uuid | FK NOT NULL |
| attempt_number | int | NOT NULL, **UNIQUE (submission_id, attempt_number)** |
| rubric_id | uuid | FK NOT NULL |
| prompt_version | text | NOT NULL |
| input_package_hash | text | NOT NULL — SHA-256 of the exact package both models received |
| status | job_status | NOT NULL DEFAULT `queued` |
| idempotency_key | text | NOT NULL, UNIQUE |
| triggered_by | uuid | FK → users |
| started_at / completed_at | timestamptz | |

Partial unique index: only **one** job per submission may be `queued` or `running` at a time.

### 5.11 `evaluations`
One row per provider per job → exactly two per job.

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| job_id | uuid | FK NOT NULL, **UNIQUE (job_id, provider)** |
| submission_id | uuid | FK NOT NULL (for simple queries) |
| provider | ai_provider | NOT NULL — set by the adapter, never by model output |
| model_id | text | NOT NULL (from configuration) |
| prompt_version / rubric_id / input_package_hash | | copied from the job, NOT NULL |
| status | evaluation_status | NOT NULL DEFAULT `pending` |
| raw_response | jsonb | provider response as received (internal only) |
| reported_total | numeric(6,2) | total written by the model (not trusted) |
| calculated_total | numeric(6,2) | sum of validated criterion scores; NULL unless `valid` |
| strengths / weaknesses / recommendations / limitations | jsonb | arrays of strings |
| validation_errors | jsonb | list of `{code, field, message}` |
| error_code / error_message | text | for `failed` (e.g. `PROVIDER_TIMEOUT`) |
| retry_count | int | NOT NULL DEFAULT 0 |
| input_tokens / output_tokens | int | when the provider returns them |
| latency_ms | int | |
| started_at / completed_at | timestamptz | |

CHECK: `status = 'valid'` ⇒ `calculated_total IS NOT NULL`.

### 5.12 `criterion_scores`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| evaluation_id | uuid | FK NOT NULL, **UNIQUE (evaluation_id, criterion_id)** → no duplicates |
| criterion_id | uuid | FK → rubric_criteria NOT NULL |
| score | numeric(6,2) | NOT NULL, CHECK `score >= 0 AND score <= max_score` |
| max_score | numeric(6,2) | NOT NULL (copied from the criterion) |
| feedback | text | NOT NULL |

Rows are written only for outputs that passed schema validation; the raw output is always kept in `evaluations.raw_response`.

### 5.13 `evidence_references`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| criterion_score_id | uuid | FK NOT NULL |
| claimed_source_file | text | NOT NULL — the file name the model wrote |
| file_id | uuid | FK → submission_files, NULL if the name matched no file |
| location_number | int | page / slide / paragraph number the model gave |
| excerpt | text | NOT NULL |
| is_verified | boolean | NOT NULL |
| match_ratio | numeric(5,2) | similarity 0–100 found by the checker |
| matched_segment_id | uuid | FK → document_segments, NULL if not found |

### 5.14 `verification_results`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| job_id | uuid | FK NOT NULL, **UNIQUE** (one verification per job) |
| submission_id | uuid | FK NOT NULL |
| evaluation_a_id / evaluation_b_id | uuid | FK → evaluations |
| total_a / total_b | numeric(6,2) | NULL when that evaluation is not valid |
| difference | numeric(6,2) | NULL when either total is NULL |
| threshold | numeric(6,2) | NOT NULL — the threshold value used (5.00), stored for traceability |
| decision | verification_decision | NOT NULL |
| reasons | jsonb | NOT NULL, list of reason codes (see LLD §8) |
| criterion_differences | jsonb | `[{criterion_key, score_a, score_b, difference, flagged}]` |
| engine_version | text | NOT NULL |

CHECK: `decision = 'auto_finalize_eligible'` ⇒ `total_a IS NOT NULL AND total_b IS NOT NULL AND difference <= threshold`. *(The database itself refuses an impossible "eligible" row.)*

### 5.15 `manual_reviews` and `manual_review_scores`

`manual_reviews`: id PK; submission_id FK NOT NULL; verification_result_id FK **UNIQUE**; status review_status DEFAULT `pending`; reviewer_id FK (set on finalization from the token); final_score numeric(7,3); justification text CHECK `length(trim(justification)) >= 30` when finalized; finalized_at timestamptz. Partial unique index: one `pending` review per submission.

`manual_review_scores`: id PK; manual_review_id FK; criterion_id FK; score numeric(6,2) CHECK ≥ 0. UNIQUE (manual_review_id, criterion_id). Range against max checked in the service (and trigger).

### 5.16 `final_results`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| submission_id | uuid | FK NOT NULL, **UNIQUE** → only one final result ever |
| source | final_source | NOT NULL |
| final_score | numeric(7,3) | NOT NULL, CHECK 0–100 |
| aggregation_method | text | e.g. `mean_of_two_v1` or `human_review` |
| verification_result_id | uuid | FK NOT NULL |
| manual_review_id | uuid | FK, NOT NULL when source = `manual`, NULL when `auto` |
| finalized_by | uuid | FK → users; NULL for automatic (actor recorded as `system` in the audit log) |
| finalized_at | timestamptz | NOT NULL |

Trigger: UPDATE and DELETE are rejected (OD-24).

### 5.17 `audit_logs`

| Column | Type | Constraints |
|---|---|---|
| id | uuid | PK |
| sequence_no | bigint | identity, UNIQUE — gives a strict order for the hash chain |
| actor_id | uuid | FK → users, NULL for system actions |
| actor_type | text | CHECK in (`user`,`system`) |
| action | text | NOT NULL, e.g. `RUBRIC_APPROVED`, `EVALUATION_COMPLETED`, `VERIFICATION_DECIDED`, `RESULT_FINALIZED` |
| entity_type / entity_id | text / uuid | NOT NULL |
| hackathon_id | uuid | for filtering |
| details | jsonb | non-secret context (never API keys or full documents) |
| prev_hash | text | `record_hash` of the previous row |
| record_hash | text | SHA-256(prev_hash + canonical JSON of this row) |

Trigger rejects UPDATE and DELETE. The application's database role has INSERT and SELECT only. Indexes: `(entity_type, entity_id)`, `(hackathon_id, created_at)`.

## 6. Idempotency and double-finalization protection

| Risk | Protection |
|---|---|
| "Start evaluation" clicked twice | `evaluation_jobs.idempotency_key` UNIQUE + partial unique index (one active job per submission) |
| Same provider recorded twice for one job | UNIQUE (job_id, provider) |
| Verification runs twice | UNIQUE (verification_results.job_id) |
| Two reviewers finalize at once | Row lock on the submission + status compare-and-set + UNIQUE (final_results.submission_id) |
| Final score edited later | Trigger blocks UPDATE/DELETE on `final_results` |

## 7. Row Level Security (summary)

RLS is **enabled on every table**. The FastAPI backend connects with a privileged role and enforces permissions in code (see `LLD.md` §12). RLS policies are a second safety layer in case anything ever queries Supabase directly with a user token:

| Table group | Student | Organizer | Evaluator | Admin |
|---|---|---|---|---|
| hackathons | read `open`/`closed`/`completed` | read/write own | read assigned | read all |
| rubrics, criteria | read approved for visible hackathons | read/write own hackathons | read assigned | read |
| teams, members, submissions, files, segments | own team only | own hackathons | assigned hackathons | read |
| evaluations, scores, evidence, verification | none | own hackathons | assigned hackathons | read |
| manual_reviews | none | own hackathons (read) | assigned hackathons | read |
| final_results | own team **after release** | own hackathons | assigned | read |
| audit_logs | none | own hackathons (read) | none | read |

No user role has UPDATE/DELETE on evaluations, verification_results, final_results or audit_logs.

## 8. Migrations (Phase 2 slice 2.1, written 2026-12-15)

Folder `supabase/migrations/`. Applied in name order by `python -m app.database.migrate` (from `backend/`), which records each file and a SHA-256 of its content in `schema_migrations` and refuses a file that was changed after it ran.

| File | Contents |
|---|---|
| `0001_extensions_and_enums.sql` | all enum types; trigger functions `refuse_change()` and `set_updated_at()`. No extension needed: `gen_random_uuid()` is built into PostgreSQL 13+ |
| `0002_core_tables.sql` | users, prototype_credentials, hackathons, evaluators, teams, members; team-hackathon trigger |
| `0003_rubrics.sql` | rubrics, criteria, immutability triggers, "criteria add up to the total" check on approval |
| `0004_submissions.sql` | submissions, files, segments |
| `0005_evaluations.sql` | jobs, evaluations, criterion scores, evidence; frozen and append-only triggers |
| `0006_verification_and_review.sql` | verification results, manual reviews, scores, final results; append-only and frozen triggers, human score ≤ maximum |
| `0007_audit.sql` | audit log, append-only triggers (the hash is calculated in Python, see section 9) |
| `0008_rls_policies.sql` | RLS on every table, **no policies yet**; privileges of Supabase's `anon` and `authenticated` roles revoked |
| `0009_registration_and_submission_fields.sql` | Slices 2.3 and 2.5: `hackathons.registration_deadline` (nullable, CHECK ≤ `submission_deadline`); `submissions.problem_statement`, `proposed_solution` (text), `tech_stack` (varchar 500), all nullable; `submission_files.category` (`presentation`, `documentation`, `supporting`; default `supporting`) |

Differences from the earlier plan:
- Numeric CHECK constraints compare `NUMERIC` directly (no casts); the SQLite models still cast because SQLite stores these numbers as text.
- Append-only tables also refuse `TRUNCATE`, which skips row triggers.
- `audit_logs.sequence_no` is `bigint` without identity: the backend assigns it under an advisory lock so the hash chain has no gaps.
- No `seed.sql`: `python -m app.seed --demo` works on PostgreSQL too.
- The read policies of section 7 need `users.id = auth.uid()` and come with Supabase Auth (slice 2.2). Until then RLS denies every direct access; the backend owns the tables and is not affected.

---

## 9. Differences in the prototype (SQLite)

| Topic | Prototype |
|---|---|
| Scores | `NUMERIC` would become a floating point number in SQLite. The column type `ExactDecimal` therefore stores text such as `82.50` there, and `NUMERIC` on PostgreSQL. It refuses floats and never rounds. |
| New columns | `evaluation_jobs.input_truncated`, `evaluation_jobs.injection_findings`, `manual_reviews.idempotency_key`, `document_segments.position`, `evidence_references.position` |
| Nullable links | `manual_reviews.verification_result_id`, and `final_results.verification_result_id` for manual results. A submission without readable text that is sent to a human (OD-12) has no verification. |
| New table `prototype_credentials` | Password hashes of the demo accounts (scrypt). Supabase Auth replaces this table. |
| Triggers | SQLite triggers refuse changes to finished evaluations, scores, evidence, verification results, human reviews, final results, approved rubrics and the audit log. |
| Row Level Security | Does not exist in SQLite. All checks of section 7 are done in the backend. |
| Audit hash | Calculated in Python, not in a database trigger. The chain shows changed or missing rows, but not rows removed at the very end. Production should also store the latest hash outside the database. |
