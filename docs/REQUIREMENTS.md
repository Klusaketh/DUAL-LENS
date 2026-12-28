# Dual Lens — Requirements

| Item | Value |
|---|---|
| Project | Dual Lens — AI-assisted hackathon submission evaluation and verification |
| Team | Deep Spark |
| Document version | 0.1 (Phase 1 draft) |
| Date | 2026-12-04 |
| Status | Used for the prototype. The team confirms it before production |
| Related | `ASSUMPTIONS_AND_OPEN_DECISIONS.md`, `HLD.md`, `LLD.md` |

Priority key: **M** = Must (MVP), **S** = Should (MVP if time allows), **F** = Future (not in MVP).
"OD-xx" refers to an open decision in `ASSUMPTIONS_AND_OPEN_DECISIONS.md`. Requirements that depend on an open decision show the **recommended** option and are marked *(OD-xx approved for prototype)*.

---

## 1. Purpose

Dual Lens helps hackathon organizers evaluate submissions faster and more consistently. Two different AI providers each score every submission **independently** against the same approved rubric. A **deterministic** verification engine (normal Python code, not an AI) checks both results. If both are valid and their totals differ by **5 marks or less**, the result can be finalized automatically. Otherwise a human evaluator decides. Every step is recorded.

Dual Lens is **decision support**. It does not claim that AI scores are objectively correct or that two providers remove bias.

## 2. Users and roles

| Role | Can do | Cannot do |
|---|---|---|
| Student / Team member | Register, join/create a team, view hackathons, problem statements and approved rubrics, submit project info and files, see submission status, see released results | See prompts, raw model outputs, other teams' data, reviewer notes, unreleased results |
| Organizer | Create hackathons, write problem statements, create and approve rubrics, assign evaluators, start evaluation, monitor progress, view reports, release results | Finalize manual reviews, change AI outputs or finalized scores |
| Human Evaluator | See assigned manual reviews, both AI results, evidence, validation errors and reasons; enter final score with justification | See hackathons they are not assigned to, edit AI results, change a finalized score |
| Administrator | Manage users and roles, view system health, view audit records, manage provider configuration | Finalize scores *(OD-22 approved for prototype)* |

Permissions are enforced in the **backend API** and the **database (RLS)**, not only by hiding buttons in the frontend.

---

## 3. Functional requirements

### 3.1 Authentication and accounts (AUTH)

| ID | Requirement | Priority |
|---|---|---|
| FR-AUTH-01 | Users can register and log in with email and password through Supabase Auth. | M |
| FR-AUTH-02 | The backend verifies the Supabase access token (JWT) on every protected request. | M |
| FR-AUTH-03 | A user's role is read from the `users` table on the server, never from data the client can edit. | M |
| FR-AUTH-04 | New sign-ups get the `student` role. Only an administrator can grant the organizer or admin role. The evaluator role comes from an administrator or from an accepted judge invitation (OD-42). | M |
| FR-AUTH-05 | Protected frontend routes redirect to login when there is no valid session. | M |
| FR-AUTH-06 | Users can log out, and can view and edit their own name. | M |
| FR-AUTH-07 | Deactivated users cannot call any protected API. | S |

### 3.2 Hackathon management (HACK)

| ID | Requirement | Priority |
|---|---|---|
| FR-HACK-01 | An organizer can create a hackathon with title, description, problem statement and submission deadline. | M |
| FR-HACK-02 | An organizer can edit a hackathon until evaluation starts. Changes are audited. | M |
| FR-HACK-03 | An organizer can attach one **approved** rubric version to the hackathon. | M |
| FR-HACK-04 | An organizer can assign evaluator users to the hackathon. | M |
| FR-HACK-05 | An organizer can view registered teams and their submissions. | M |
| FR-HACK-06 | Students can list open hackathons and view the problem statement and approved rubric. | M |
| FR-HACK-07 | An organizer can release results to students; before release, students see only status. | M |

### 3.3 Teams (TEAM)

| ID | Requirement | Priority |
|---|---|---|
| FR-TEAM-01 | A student can create a team for a hackathon and becomes its leader. | M |
| FR-TEAM-02 | The leader can add registered students to the team by email. | M |
| FR-TEAM-03 | A student can be in at most one team per hackathon (database constraint). | M |

### 3.4 Submissions (SUB)

| ID | Requirement | Priority |
|---|---|---|
| FR-SUB-01 | A team can create one submission per hackathon with project title, description, GitHub URL, demo URL and additional information. | M |
| FR-SUB-02 | A team can upload PDF, DOCX and PPTX files (limits per OD-18: 15 MB per file, 5 files). | M |
| FR-SUB-03 | File type is checked by **file content (magic bytes + successful parse)**, not by extension. | M |
| FR-SUB-04 | Filenames are sanitised; files are stored in a **private** bucket under a generated path. | M |
| FR-SUB-05 | Each file's SHA-256 hash is stored. | M |
| FR-SUB-06 | A team can edit and resubmit until the deadline, and only while evaluation has not started *(OD-17 approved for prototype)*. | M |
| FR-SUB-07 | Uploaded code is never executed; URLs are stored but not fetched *(OD-20)*. | M |
| FR-SUB-08 | When evaluation starts, the submission is locked to the hackathon's approved rubric version. | M |
| FR-SUB-09 | ZIP upload with archive-bomb protection. | F |

### 3.5 Document processing (DOC)

| ID | Requirement | Priority |
|---|---|---|
| FR-DOC-01 | Extract text from PDF (PyMuPDF) with page numbers. | M |
| FR-DOC-02 | Extract text from DOCX (python-docx) with paragraph numbers. | M |
| FR-DOC-03 | Extract text from PPTX (python-pptx) with slide numbers, including speaker notes. | M |
| FR-DOC-04 | Store extracted text as segments (file, page/slide/paragraph, text) so evidence can be checked later. | M |
| FR-DOC-05 | Set an extraction status per file: `extracted`, `empty`, `needs_ocr`, `failed`, `unsupported`, with an error message. Content is never silently dropped. | M |
| FR-DOC-06 | Detect PDFs that are probably scanned images (no text layer). | M |
| FR-DOC-07 | A submission with no usable text is never sent to the AI evaluators *(OD-12)*. | M |
| FR-DOC-08 | OCR for scanned documents. | F |

### 3.6 Rubrics (RUB)

| ID | Requirement | Priority |
|---|---|---|
| FR-RUB-01 | An organizer can create a draft rubric with criteria: identifier, name, description, maximum score, evaluation guidance, optional scoring bands. | M |
| FR-RUB-02 | Criterion identifiers are unique within a rubric. | M |
| FR-RUB-03 | Each criterion's maximum score acts as its weight (no separate weight field in the MVP). | M |
| FR-RUB-04 | A rubric can be approved only if the criterion maximums add up to the rubric total, and the total is 100 *(A-01)*. | M |
| FR-RUB-05 | Approved rubrics are **immutable**. Editing creates a new draft version (version number + 1). | M |
| FR-RUB-06 | Each approved rubric stores a content hash so the exact version sent to the models can be proven. | M |
| FR-RUB-07 | Both AI evaluators always receive exactly the same approved rubric version. | M |

### 3.7 Dual AI evaluation (EVAL)

| ID | Requirement | Priority |
|---|---|---|
| FR-EVAL-01 | The organizer starts evaluation for a hackathon or a single submission *(OD-15)*. | M |
| FR-EVAL-02 | The system builds one **immutable evaluation input package** per job: problem statement, extracted submission content, approved rubric, scoring instructions, output schema, prompt version. Its hash is stored. | M |
| FR-EVAL-03 | The package is sent **separately** to Evaluator A (OpenAI) and Evaluator B (Anthropic Claude). | M |
| FR-EVAL-04 | Neither evaluator ever receives the other's output, score or feedback. One model is never asked to review or correct the other. | M |
| FR-EVAL-05 | Each evaluation is stored as its own record with provider, model ID, prompt version, rubric version, input hash, raw response, timestamps and token usage (where available). | M |
| FR-EVAL-06 | Model IDs are configured with environment variables *(OD-04)*. | M |
| FR-EVAL-07 | Each model must return the agreed structured response: per-criterion score, evidence (file, page/slide, excerpt), feedback; plus strengths, weaknesses, recommendations and limitations. | M |
| FR-EVAL-08 | Transient provider errors (timeout, 429, 5xx) are retried up to 2 times with backoff; then the evaluation is `failed` *(OD-11)*. | M |
| FR-EVAL-09 | Submission content is treated as untrusted data in prompts (fixed system instructions, delimiters, structured output). | M |
| FR-EVAL-10 | Starting evaluation twice for the same submission does not create duplicate jobs (idempotency key + database constraint). | M |
| FR-EVAL-11 | Inputs longer than the model budget are truncated identically for both models and the evaluation records a `TRUNCATED_INPUT` limitation *(OD-13)*. | S |

### 3.8 Validation and verification (VER)

| ID | Requirement | Priority |
|---|---|---|
| FR-VER-01 | Each model output is validated with a strict Pydantic schema. Invalid JSON or wrong structure → `validation_failed`. | M |
| FR-VER-02 | The provider in the record is set by the adapter that made the call; a provider name written by the model is ignored. | M |
| FR-VER-03 | Every rubric criterion must appear exactly once. Missing, duplicate or unknown criteria → `validation_failed`. | M |
| FR-VER-04 | Every criterion score must satisfy `0 ≤ score ≤ criterion max` and be a multiple of 0.5 *(OD-06)*. | M |
| FR-VER-05 | The backend recalculates the total from criterion scores. A model-reported total that differs → `validation_failed` *(OD-07)*. | M |
| FR-VER-06 | The output must reference the correct rubric version. | M |
| FR-VER-07 | Each criterion must have at least one evidence item, and every excerpt must match extracted text from the cited file (similarity ≥ 90%). Otherwise → `validation_failed` *(OD-08)*. | M |
| FR-VER-08 | Every validation failure is recorded with a reason code. | M |
| FR-VER-09 | The verification engine is deterministic Python. No LLM is used to decide finalization. | M |
| FR-VER-10 | `difference = abs(total_A − total_B)` is computed with exact decimal arithmetic. | M |
| FR-VER-11 | **Rule:** if both evaluations are valid AND complete AND `difference ≤ 5` (inclusive) → `auto_finalize_eligible`; otherwise → `manual_review_required`. | M |
| FR-VER-12 | Missing, failed, invalid or incomplete model outputs are **never** auto-finalized. | M |
| FR-VER-13 | Criterion-level differences are stored; any criterion differing by more than 25% of its maximum is flagged for visibility only *(OD-09)*. Flags do not change the 5-mark rule. | M |
| FR-VER-14 | Suspected prompt-injection text adds a manual-review reason *(OD-10 approved for prototype)*. | S |
| FR-VER-15 | The verification result (decision + reasons) is stored **separately** from the final score. | M |
| FR-VER-16 | Auto-finalized final score = (total_A + total_B) / 2, stored without rounding *(OD-05 approved for prototype)*. | M |
| FR-VER-17 | Submission status changes only through allowed transitions (see LLD §15). Double finalization is impossible (one final result per submission, enforced in the database). | M |

Required verification examples:

| Evaluator A | Evaluator B | Difference | Decision |
|---:|---:|---:|---|
| 82 | 85 | 3 | Auto-finalization eligible (final 83.5) |
| 80 | 85 | 5 | Auto-finalization eligible (final 82.5) — **inclusive threshold** |
| 78 | 85 | 7 | Manual review |
| 90 | 90 | 0 | Auto-finalization eligible (final 90) |
| 0 | 85 | 85 | Manual review |
| Invalid | 85 | N/A | Manual review |
| 80 | Missing | N/A | Manual review |

### 3.9 Human review (REV)

| ID | Requirement | Priority |
|---|---|---|
| FR-REV-01 | Submissions needing manual review appear in a queue for evaluators assigned to that hackathon. | M |
| FR-REV-02 | The review screen shows: submission info, problem statement, approved rubric, both full AI results, total and criterion differences, evidence (with verified / not verified), validation errors and reasons for review. | M |
| FR-REV-03 | The evaluator enters a score for **every criterion** and a justification (minimum 30 characters). The final score is the sum of the criterion scores *(OD-25 approved for prototype)*. | M |
| FR-REV-04 | The backend validates human scores against the rubric (range, 0.5 steps, all criteria). | M |
| FR-REV-05 | Reviewer identity and timestamp come from the server (token + clock), not from the form. | M |
| FR-REV-06 | Human decisions never overwrite AI results; all three (A, B, human) are preserved. | M |
| FR-REV-07 | The human score becomes the final result; the submission becomes `manually_finalized`. | M |
| FR-REV-08 | An evaluator who is a member of a team in that hackathon cannot review it *(OD-23)*. | S |

### 3.10 Audit (AUD)

| ID | Requirement | Priority |
|---|---|---|
| FR-AUD-01 | Every important action creates an audit record: login-protected changes, hackathon/rubric changes, uploads, extraction results, job start, each model call result, validation results, verification decision, finalization, result release, role changes. | M |
| FR-AUD-02 | Audit records are append-only: the application cannot update or delete them (database trigger + permissions). | M |
| FR-AUD-03 | Each record stores the previous record's hash (hash chain) so tampering can be detected. | S |
| FR-AUD-04 | Administrators can view and filter audit records; organizers can view records for their hackathons. | M |

### 3.11 Reporting (REP)

| ID | Requirement | Priority |
|---|---|---|
| FR-REP-01 | Submission report: project and team info, rubric version, A and B criterion scores, criterion comparison, difference, verification decision and reasons, final score, human justification (internal only), timestamps. | M |
| FR-REP-02 | Hackathon summary: total submissions, completed, pending, auto-finalized, manual-review, manually finalized, failed. | M |
| FR-REP-03 | Student-facing results hide internal data (prompts, raw outputs, evidence checks, reviewer justification) *(OD-16)*. | M |
| FR-REP-04 | CSV export of hackathon results. | S |
| FR-REP-05 | PDF report export. | F |

### 3.12 Administration (ADM)

| ID | Requirement | Priority |
|---|---|---|
| FR-ADM-01 | Admin can list users and change roles (audited). | M |
| FR-ADM-02 | Admin can see system health: API up, database reachable, provider configuration present (keys never displayed). | S |
| FR-ADM-03 | Admin can view provider configuration (model IDs, timeouts) — secrets stay in environment variables. | S |

---

## 4. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | Provider API keys and the Supabase service key exist only on the backend, in environment variables. Never in frontend code, Git, logs or API responses. |
| NFR-02 | Security | All data access goes through backend permission checks; Supabase RLS is enabled on every table as a second layer. |
| NFR-03 | Security | Uploaded files are untrusted: content-type checks, size limits, sanitised names, private storage, no execution. |
| NFR-04 | Security | Error messages shown to users are generic; details go to server logs and the audit trail. |
| NFR-05 | Security | Rate limiting on login-adjacent and evaluation-trigger endpoints. |
| NFR-06 | Privacy | Students only ever see their own team's data. Member names, emails and IDs are not sent to AI providers *(OD-21)*. |
| NFR-07 | Reliability | No path in the code can produce a final score from a missing, failed or invalid evaluation (enforced by tests TC-VER-*). |
| NFR-08 | Reliability | Evaluation job state is stored in the database so a server restart does not lose track of jobs; retries are idempotent. |
| NFR-09 | Correctness | Scores use exact decimals (`NUMERIC` in PostgreSQL, `Decimal` in Python). No floating-point comparisons for the threshold. |
| NFR-10 | Traceability | Every final score can be traced to: both evaluations, input package hash, rubric version, prompt version, verification result and (if any) the human review. |
| NFR-11 | Performance | One submission's two evaluations run in parallel; target under 90 seconds end-to-end under normal provider load (to be measured, not assumed). |
| NFR-12 | Maintainability | Provider code (`backend/app/ai/`) is separate from verification and scoring code (`backend/app/services/`). Type hints everywhere. |
| NFR-13 | Testability | Automated tests use mocked provider responses; no paid API calls are needed to run the test suite. |
| NFR-14 | Usability | Responsive UI; the review screen shows A and B side by side with differences highlighted. |
| NFR-15 | Honesty | The UI and reports label AI scores as AI-generated and state that agreement between models does not prove correctness. |
| NFR-16 | Portability | Local development runs with Docker Compose; configuration through `.env` (example file with placeholders only). |

---

## 5. User stories and acceptance criteria

| ID | User story | Acceptance criteria |
|---|---|---|
| US-01 | As an **organizer**, I want to create a hackathon so teams can submit. | Hackathon saved with title, description, problem statement, deadline; appears in the student list when open; creation audited. |
| US-02 | As an **organizer**, I want to define and approve a rubric so both AIs and humans use the same criteria. | Approval fails unless maximums sum to 100 and IDs are unique; approved rubric cannot be edited; editing creates version N+1. |
| US-03 | As a **student**, I want to submit my project documents. | PDF/DOCX/PPTX accepted, other types rejected by content; oversized files rejected; I see extraction status per file. |
| US-04 | As an **organizer**, I want to start evaluation so submissions get scored. | Each eligible submission gets one job with two separate evaluations; pressing the button twice does not create duplicate jobs. |
| US-05 | As an **organizer**, I want agreeing valid results finalized automatically. | Valid A=80, B=85 → `auto_finalized`, final 82.5. Valid A=82, B=85 → final 83.5. |
| US-06 | As an **organizer**, I want disputed or broken results sent to a human. | A=78, B=85 → `manual_review_required` (reason `SCORE_DIFFERENCE_EXCEEDS_THRESHOLD`); a timeout, invalid JSON, missing criterion, out-of-range score, wrong total or unverifiable evidence → `manual_review_required` with the specific reason. |
| US-07 | As an **evaluator**, I want to compare both AI results side by side. | Screen shows both totals, all criterion scores, difference per criterion, evidence with verified/unverified marks and all validation errors. |
| US-08 | As an **evaluator**, I want to record the final decision with a justification. | Submission blocked if any criterion is missing/out of range or justification < 30 chars; on success status = `manually_finalized`, AI results unchanged, review audited. |
| US-09 | As a **student**, I want to see my result once released. | Before release: only status. After release: final score, criterion scores, strengths and recommendations; no raw outputs or reviewer notes. |
| US-10 | As an **admin**, I want to inspect the audit trail. | Can filter by hackathon, submission, action and date; hash-chain check reports OK or the first broken record. |
| US-11 | As a **student**, I must not see other teams' work. | Requests for another team's submission return 404 (not 403, to avoid revealing existence); verified by security tests. |

## 6. MVP acceptance (from spec Part 22)

The MVP is complete only when all 18 conditions in spec Part 22 are demonstrated, including: difference of exactly 5 auto-finalizes when everything else is valid; difference > 5 goes to manual review; missing or invalid outputs always go to manual review; human justification is required; unauthorized users cannot read restricted submissions or alter results; and tests demonstrate both decision paths. Evidence for each condition will be recorded in `TEST_RESULTS.md` once tests are **actually run**.

## 7. Exclusions (not in the MVP)

Advanced GitHub code analysis; running submitted code (even in a sandbox); video/audio/image understanding; RAG and embeddings; OCR; Redis/Celery *(OD-01 approved for prototype)*; Supabase Realtime *(OD-02 approved for prototype)*; PDF report export; large multi-hackathon scale; more than two AI providers; fine-tuning; ZIP uploads; malware scanning *(OD-19)*; amending finalized scores *(OD-24)*.

Since then: malware scanning with ClamAV can be switched on (OD-63). ZIP uploads are built, but switched off until the team approves them (OD-72). Up to 20 files of a public GitHub repository are read, but no code is executed.

## 8. Team

| S.No. | Student ID | Name |
|---|---|---|
| 1 | 2300031522 | P Saketha Sreevatsa |
| 2 | 2300032575 | Mulla Javeed |
| 3 | 2300031341 | K Bonishira Akshaya |
| 4 | 2300032353 | M Lohitha |
| 5 | 2300040035 | Naishadh Vytla |
| 6 | 2300031006 | Pathuri Lakshmi Pradeepthi |

Project roles: see `README.md`.
