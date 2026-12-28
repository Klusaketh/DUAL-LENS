# Dual Lens — High-Level Design (HLD)

## 1. Document control

| Item | Value |
|---|---|
| Project | Dual Lens |
| Team | Deep Spark |
| Document | High-Level Design |
| Version | 0.4 (version 2.0 of the program) |
| Date | 2026-12-27 |
| Status | Checked against the code of version 2.0. The team confirms it before production |

### Team

| S.No. | Student ID | Name |
|---|---|---|
| 1 | 2300031522 | P Saketha Sreevatsa |
| 2 | 2300032575 | Mulla Javeed |
| 3 | 2300031341 | K Bonishira Akshaya |
| 4 | 2300032353 | M Lohitha |
| 5 | 2300040035 | Naishadh Vytla |
| 6 | 2300031006 | Pathuri Lakshmi Pradeepthi |

Project roles: see `README.md`.

### Version history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-04 | First draft for Phase 1 review |
| 0.4 | 2026-12-27 | Version 2.0: reading process, evidence pipeline, similarity check, monitoring, backups (sections 5, 9, 11, 13–19) |

---

## 2. Executive summary

Dual Lens is a web platform that helps judge hackathon submissions. A team uploads its project documents. The platform extracts the text and sends **the same package** to two different AI providers (OpenAI and Anthropic Claude) in **two separate requests**. Each AI returns a structured score per rubric criterion, with quotes from the documents as evidence.

A **verification engine** (plain Python, no AI) then checks both answers. If both are valid and their totals are within **5 marks** of each other (5 itself is allowed), the platform finalizes the score automatically. In every other case (too far apart, broken output, missing answer) a human evaluator reviews it and must write a justification. Every step is logged so anyone can trace how a final score was produced.

> **In simple words:** two independent AI "examiners" mark the same answer sheet without seeing each other's marks. A strict, rule-following clerk (the verification engine) checks their work. If both papers are filled in correctly and the marks are close, the clerk records the average. If not, a human teacher decides and writes down why.

## 3. Problem statement

Manual judging of many hackathon submissions is slow, and different judges read the same rubric differently, which leads to inconsistent scores. Dual Lens reduces manual effort while keeping humans in control of disputed cases and keeping a complete record of every decision.

## 4. Objectives

1. Accept submissions and organizer-defined, versioned rubrics.
2. Evaluate each submission with two independent LLM providers.
3. Produce structured, evidence-backed evaluations.
4. Validate outputs and compare scores deterministically.
5. Auto-finalize eligible results; route the rest to humans.
6. Keep an audit trail and produce reports.

## 5. Scope and exclusions

**In scope (MVP):** authentication and roles, hackathons, teams, rubrics with versioning, PDF/DOCX/PPTX upload and text extraction, two AI provider adapters, schema validation, deterministic verification with the inclusive 5-mark rule, automatic finalization, manual review with justification, audit logs, basic dashboards, comparison screen, tests, documentation.

**Added since the MVP:** up to 20 files of a public GitHub repository, one structured text for both evaluators, a similarity check inside one hackathon, appeals, certificates, a security page and backups.

**Excluded:** code execution, video and images, OCR, Redis/Celery, Realtime, more providers, a third evaluator, fine-tuning, and every comparison with other hackathons or the internet. See `REQUIREMENTS.md` §7.

## 6. Stakeholders and user roles

| Stakeholder | Interest |
|---|---|
| Students / teams | Fair, explained evaluation; privacy of their work |
| Organizers | Faster, consistent judging; control over rubric and release |
| Human evaluators | Clear evidence and reasons when they must decide |
| Administrators | Secure, healthy, auditable system |
| Faculty / reviewers of this project | Correct enforcement of the threshold rule and traceability |

Roles and permissions are in `REQUIREMENTS.md` §2.

## 7. Functional requirements (summary)

Full list in `REQUIREMENTS.md` §3. Key groups: AUTH, HACK, TEAM, SUB, DOC, RUB, EVAL, VER, REV, AUD, REP, ADM.

## 8. Non-functional requirements (summary)

Full list in `REQUIREMENTS.md` §4. The most important: secrets only on the backend; permissions in backend + RLS; exact decimal arithmetic; no auto-finalization from bad data; full traceability; mocked tests.

---

## 9. System architecture

Dual Lens uses a **three-tier architecture** with a separate AI-provider layer:

1. **Presentation tier:** Next.js frontend (in the browser).
2. **Application tier:** FastAPI backend: all business rules, permissions, AI calls and verification.
3. **Data tier:** Supabase: PostgreSQL database, Auth, private Storage.
4. **External AI providers:** OpenAI API and Anthropic API, called only by the backend.

The frontend uses Supabase **only for login** (to get a token). All data reads and writes go through the FastAPI backend, which checks the token and the user's role on every request. This means there is one place where permission rules live.

### 9.1 High-level component architecture

```mermaid
flowchart TB
    subgraph Browser["Browser: Next.js + Tailwind"]
        UI_S["Student pages"]
        UI_O["Organizer pages"]
        UI_E["Evaluator review pages"]
        UI_A["Admin pages"]
    end

    subgraph Backend["FastAPI backend"]
        API["REST API v1 + auth and role checks"]
        SUBSVC["Submission and rubric services"]
        DOCP["File rules, virus check, reading process"]
        CLEAN["Redaction: secrets and identities"]
        PIPE["Evidence pipeline: submission.md"]
        ORCH["Evaluation orchestrator - separate worker"]
        subgraph AI["AI adapters: separate, no shared state"]
            OA["OpenAI evaluator - Evaluator A"]
            CL["Claude evaluator - Evaluator B"]
        end
        VAL["Output validator"]
        VER["Verification engine - deterministic"]
        SCORE["Scoring engine"]
        REV["Manual review service"]
        AUD["Audit service"]
        REP["Reporting service"]
        SIM["Similarity check - only shown to people"]
    end

    subgraph Supabase["Supabase"]
        AUTH["Auth"]
        DB[("PostgreSQL + RLS")]
        ST[("Private storage bucket")]
    end

    OPENAI["OpenAI API"]
    ANTH["Anthropic API"]
    GITHUB["GitHub API - public repositories"]

    Browser -->|"login"| AUTH
    Browser -->|"HTTPS + JWT"| API
    API --> SUBSVC
    API --> REV
    API --> REP
    SUBSVC --> DOCP
    SUBSVC --> ST
    API --> SIM
    SUBSVC --> GITHUB
    DB --> CLEAN
    CLEAN --> PIPE
    PIPE --> ORCH
    ORCH --> OA
    ORCH --> CL
    OA --> OPENAI
    CL --> ANTH
    ORCH --> VAL
    VAL --> VER
    VER --> SCORE
    SUBSVC --> DB
    ORCH --> DB
    VER --> DB
    REV --> DB
    AUD --> DB
    API -.->|"is this token valid?"| AUTH
```

*Dotted line: the backend asks Supabase Auth whether the login token is valid. It reuses the answer for at most 60 seconds, but asks its own database for every request.*

## 10. Technology stack and justification

| Layer | Technology | Why we chose it | Status |
|---|---|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS | Popular, typed, fast to build dashboards; deploys easily on Vercel | From spec |
| Backend | Python, FastAPI, Pydantic | Python has the best document and AI libraries; FastAPI gives automatic API docs; Pydantic enforces strict schemas (vital for validating AI output) | From spec |
| Data access | SQLAlchemy 2.0 | Clear, typed database code; works with PostgreSQL transactions | From spec |
| Migrations | Plain SQL in `supabase/migrations/` | Needed for RLS policies and triggers | **OD-03 approved for prototype** (spec mentions Alembic) |
| Database | Supabase PostgreSQL | Relational data, foreign keys, constraints, transactions, RLS | From spec |
| Auth | Supabase Auth (JWT) | Ready-made secure login; backend verifies tokens | From spec |
| File storage | Supabase Storage, private bucket | Files never public; backend controls access | From spec |
| AI provider A | OpenAI API | Strong models with structured JSON output | From spec |
| AI provider B | Anthropic Claude API | Different company and training → less likely to make the *same* mistake | From spec |
| Documents | PyMuPDF, python-docx, python-pptx | Mature libraries with page/paragraph/slide access | From spec |
| Background work | Job table, and a separate worker process on a server (`python -m app.worker`). On a laptop the API does the work itself | Enough for one event at a time | **OD-01 approved for prototype** (image shows Redis + Celery) |
| Status updates | Polling | Goes through backend permission checks | **OD-02 approved for prototype** (image shows Realtime) |
| Testing | pytest with mocked providers, Node test runner, Playwright in a real browser | Free, repeatable tests | In use |
| Deployment | Vercel (frontend), Render (backend), Supabase, Docker for local | From spec | From spec |

**Important honesty note:** using two providers *reduces* the chance that one model's quirk decides a score. It does **not** guarantee fairness: both models can share the same bias (for example, preferring long, confident writing).

## 11. Major component responsibilities

| Component | Responsibility | Must never |
|---|---|---|
| Next.js frontend | Screens, forms, client-side validation for convenience, polling status | Hold API keys; be the only place a permission is checked |
| API layer (`backend/app/api`) | Routes, request/response schemas, JWT verification, role checks, consistent errors | Contain scoring logic |
| Submission & rubric services | Hackathons, teams, submissions, rubric versions and approval | Allow editing an approved rubric |
| Redaction service | Remove secrets, names and addresses before the input package is frozen; count what was removed | Store a removed value; let an uncleaned text reach a provider |
| File rules and reading process | Check kind, size and content, look for viruses, extract text with page/slide/paragraph references in a separate process without keys | Execute anything; silently drop content |
| Evidence pipeline | Put every readable file into one of 23 sections of `submission.md`, and write one line for every file with its status | Use an AI; leave out a file without saying it |
| Similarity check | Compare the projects of one hackathon on request, and show the equal places | Change a score, start a review or call a project "copied" |
| Evaluation orchestrator | Build one immutable input package; launch two independent evaluations; record each separately; retries; job state | Pass one evaluator's output to the other |
| OpenAI / Claude adapters | Turn the package into a provider request; parse the response; report token usage and errors | Share mutable objects; decide finalization |
| Output validator | Strict Pydantic validation, criterion completeness, ranges, recalculated totals, evidence check | Trust the model's provider name or total |
| Verification engine | Apply the rule: both valid + difference ≤ 5 → eligible; else manual review; record reasons and criterion flags | Use an LLM; use floating point |
| Scoring engine | Compute final score from the approved policy (mean, OD-05 approved for prototype) | Round stored values |
| Manual review service | Queue, assignment checks, human score validation, finalization | Overwrite AI results |
| Audit service | Append-only, hash-chained records of important actions | Allow update/delete |
| Reporting service | Submission and hackathon reports; student-safe views | Expose prompts, raw outputs or reviewer notes to students |

## 12. System context diagram

```mermaid
flowchart LR
    STUDENT(["Student / Team"])
    ORG(["Organizer"])
    EVAL(["Human Evaluator"])
    ADMIN(["Administrator"])

    DL["Dual Lens platform"]

    OPENAI["OpenAI API - Evaluator A"]
    ANTH["Anthropic API - Evaluator B"]
    SUPA["Supabase: Auth, PostgreSQL, Storage"]

    STUDENT -->|"submissions, documents"| DL
    DL -->|"status, released results"| STUDENT
    ORG -->|"hackathons, rubrics, start evaluation, release"| DL
    DL -->|"progress, reports"| ORG
    EVAL -->|"final score + justification"| DL
    DL -->|"review queue, both AI results, evidence"| EVAL
    ADMIN -->|"roles, configuration"| DL
    DL -->|"audit records, health"| ADMIN

    DL -->|"package, request 1"| OPENAI
    OPENAI -->|"structured evaluation A"| DL
    DL -->|"same package, request 2"| ANTH
    ANTH -->|"structured evaluation B"| DL
    DL <-->|"auth, data, files"| SUPA
```

## 13. High-level data flow diagram

```mermaid
flowchart LR
    S(["Student"]) -->|"1 upload files"| P1["Validate and store file"]
    P1 -->|"file + SHA-256"| D1[("Private storage")]
    P1 --> P2["Extract text in a separate process, with page / slide refs"]
    P2 -->|"segments"| D2[("submission_files + document_segments")]
    O(["Organizer"]) -->|"2 approve rubric"| D3[("rubrics + rubric_criteria")]
    O -->|"3 start evaluation"| P3["Remove secrets and identities, build submission.md, freeze it"]
    P3 -->|"text, hash, list of files"| D9[("evidence_packages")]
    D2 --> P3
    D3 --> P3
    P3 -->|"package copy"| P4A["Evaluator A call"]
    P3 -->|"package copy"| P4B["Evaluator B call"]
    P4A -->|"raw + parsed A"| D4[("evaluations, criterion_scores, evidence_references")]
    P4B -->|"raw + parsed B"| D4
    D4 --> P5["Validate both outputs"]
    D2 -->|"source text for evidence check"| P5
    P5 --> P6["Verification engine"]
    P6 -->|"decision + reasons"| D5[("verification_results")]
    P6 -->|"eligible"| P7["Scoring: mean of A and B"]
    P6 -->|"not eligible"| P8["Manual review"]
    E(["Evaluator"]) -->|"criterion scores + justification"| P8
    P7 --> D6[("final_results")]
    P8 --> D7[("manual_reviews")]
    P8 --> D6
    P1 & P3 & P5 & P6 & P7 & P8 -.->|"events"| D8[("audit_logs")]
```

Note: evaluator A's and B's results only meet **after** both are stored, inside the validator and verification engine. They never flow into the other evaluator's request.

## 14. Evaluation workflow

```mermaid
flowchart TD
    START["Organizer starts evaluation"] --> CHK{"Submission has usable text and an approved rubric?"}
    CHK -->|"no"| NOTEXT["No AI call - status per OD-12"]
    CHK -->|"yes"| PKG["Clean the text, build submission.md, store it with its hash"]
    PKG --> SAFE{"Cleaned for sure, and unchanged?"}
    SAFE -->|"no: no AI call"| MR
    SAFE -->|"yes"| CALLA["Call Evaluator A - OpenAI"]
    SAFE -->|"yes"| CALLB["Call Evaluator B - Claude"]
    CALLA --> RA{"Response received after up to 2 retries?"}
    CALLB --> RB{"Response received after up to 2 retries?"}
    RA -->|"no"| FA["Evaluation A = failed"]
    RB -->|"no"| FB["Evaluation B = failed"]
    RA -->|"yes"| VA{"A passes schema, criteria, range, total, evidence checks?"}
    RB -->|"yes"| VB{"B passes schema, criteria, range, total, evidence checks?"}
    VA -->|"no"| XA["A = validation_failed"]
    VB -->|"no"| XB["B = validation_failed"]
    VA -->|"yes"| OKA["A = valid"]
    VB -->|"yes"| OKB["B = valid"]
    FA & XA & OKA & FB & XB & OKB --> WAIT["Both evaluations finished - awaiting_verification"]
    WAIT --> BOTH{"Both valid?"}
    BOTH -->|"no"| MR["manual_review_required"]
    BOTH -->|"yes"| DIFF{"abs of A total minus B total is 5 or less?"}
    DIFF -->|"no, more than 5"| MR
    DIFF -->|"yes, 0 to 5 inclusive"| AUTO["auto_finalized - final = mean of A and B"]
    MR --> HUMAN["Evaluator enters criterion scores + justification"]
    HUMAN --> MANUAL["manually_finalized - final = human score"]
```

## 15. Deployment architecture

```mermaid
flowchart LR
    USER(["User browser"]) -->|"HTTPS"| VERCEL["Vercel: Next.js frontend"]
    USER -->|"HTTPS login"| SAUTH["Supabase Auth"]
    VERCEL -->|"HTTPS REST + JWT"| RENDER["Render: FastAPI backend - Docker image"]
    RENDER -->|"TLS SQL, one limited login each for API and worker"| SDB[("Supabase PostgreSQL")]
    RENDER -->|"service role"| SST[("Supabase Storage - private bucket")]
    RENDER -->|"is this token valid?"| SAUTH
    RENDER -->|"HTTPS, API key"| OAI["OpenAI API"]
    RENDER -->|"HTTPS, API key"| ANT["Anthropic API"]
    subgraph SECRETS["Backend environment variables only"]
        K1["OPENAI_API_KEY"]
        K2["ANTHROPIC_API_KEY"]
        K3["SUPABASE_SERVICE_ROLE_KEY"]
        K4["DATABASE_URL, WORKER_DATABASE_URL"]
    end
    SECRETS -.-> RENDER
```

Local development: `docker-compose.yml` runs the backend; the frontend runs with `npm run dev`; without other settings the database is a local SQLite file. The hosted setup was only tested with fake services and a local PostgreSQL, never with real accounts (`DEPLOYMENT.md`).

## 15a. Use case diagram

Mermaid has no native UML use-case diagram, so actors are shown as rounded nodes and use cases as stadium shapes.

```mermaid
flowchart LR
    ST(["Student"])
    OR(["Organizer"])
    EV(["Evaluator"])
    AD(["Admin"])
    AIA(["OpenAI - Evaluator A"])
    AIB(["Claude - Evaluator B"])

    subgraph SYS["Dual Lens"]
        UC1(["Register / log in"])
        UC2(["Create team"])
        UC3(["Submit project and files"])
        UC4(["View status and released result"])
        UC5(["Create hackathon"])
        UC6(["Create and approve rubric"])
        UC7(["Assign evaluators"])
        UC8(["Start evaluation"])
        UC9(["View reports"])
        UC10(["Release results"])
        UC11(["Review flagged submission"])
        UC12(["Finalize with justification"])
        UC13(["Manage users and roles"])
        UC14(["View audit trail"])
        UC15(["Score submission independently"])
    end

    ST --- UC1
    ST --- UC2
    ST --- UC3
    ST --- UC4
    OR --- UC1
    OR --- UC5
    OR --- UC6
    OR --- UC7
    OR --- UC8
    OR --- UC9
    OR --- UC10
    EV --- UC11
    EV --- UC12
    AD --- UC13
    AD --- UC14
    UC8 -.->|"includes"| UC15
    UC15 --- AIA
    UC15 --- AIB
```

## 16. Security architecture

| Layer | Control |
|---|---|
| Identity | Supabase Auth; for each request the backend checks that the token is valid (it asks Supabase, answers are reused for at most 60 seconds) and that the login was not ended on the server |
| Authorization | Role + ownership checks in FastAPI dependencies; two limited database logins and RLS on every table as defense in depth; students get 404 for others' data. [ACCESS_CONTROL_MATRIX.md](ACCESS_CONTROL_MATRIX.md) is compared with the program by a test |
| Secrets | Only in backend environment variables; `.env.example` holds placeholders; secrets inside a submission are removed before the evaluation, and every log line is cleaned |
| Requests | Limits for size, time and number of requests; security headers and a content security policy on the website |
| Uploads | Name, type and content must fit together; reading in a separate process without keys; limits for size, pages, time and memory; optional virus check; private bucket; no execution. [FILE_PROCESSING_SECURITY.md](FILE_PROCESSING_SECURITY.md) |
| AI input | Fixed system prompt; rubric and rules separated from untrusted submission text inside clear delimiters; structured output; strict validation |
| AI output | Treated as untrusted data; provider set by adapter; totals recalculated; evidence matched against extracted text |
| Integrity | Approved rubrics immutable; final results one per submission and equal to their decision; audit log append-only + hash chain, written in the same transaction as the change |
| Transport | HTTPS everywhere; TLS to database, with the certificate of the service when `DATABASE_CA_FILE` is set |
| Watching | Log of every request without personal data, `/ready`, a security page for admins, tested backups |

Prompt-injection defenses **reduce** risk; they cannot eliminate it. [SECURITY_SUMMARY.md](SECURITY_SUMMARY.md) gives the overview, [SECURITY_DESIGN.md](SECURITY_DESIGN.md) the design, and [RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md) what is still open.

## 17. Scalability approach

- Evaluations are rows in a job table. One worker process takes them (OD-01). Volume target: tens to hundreds of submissions.
- Code keeps "what to run" (orchestrator) separate from "how it is run" (worker), so Celery + Redis can replace the worker without changing the evaluation logic.
- The similarity check compares up to 200 projects in about 25 seconds, one comparison at a time.
- Provider concurrency is limited by a configurable limit to stay within rate limits.
- The limits for requests are counted in the memory of one API process. With several API instances each one counts for itself.

## 18. External integrations

| System | Used for | Failure handling |
|---|---|---|
| OpenAI API | Evaluator A | Timeout, 2 retries with backoff, then `failed` → manual review |
| Anthropic API | Evaluator B | Same as above, independently |
| Supabase Auth | Login, JWT | Login unavailable → users cannot sign in; no data change possible |
| Supabase PostgreSQL | All records | Transactions; failed writes roll back; no partial finalization |
| Supabase Storage | Private files | Upload failure reported to user; no record created without a stored file |
| GitHub API | Public files of a project, at most 20 | The project goes on without them, and the list of files says why |
| ClamAV (optional) | Virus check | Not reachable → the upload is refused with 503 |

## 19. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Both models agree but are wrong | High | Human-reviewed benchmark (MAE, criterion error); spot checks; honest labelling |
| Model invents evidence | High | Evidence matched against extracted text; failure → manual review |
| Prompt injection in submissions | High | Separation of instructions and data; structured output; validation; optional flag (OD-10) |
| Provider outage / rate limit | Medium | Retries; failed → manual review (never auto); organizer can re-run later |
| Floating-point error at the threshold | Medium | `Decimal` / `NUMERIC`; tests at exactly 5.0 |
| Double finalization from retries | Medium | Unique constraint on final result; status compare-and-set; idempotency keys |
| Data leak between teams | High | Backend ownership checks + RLS + security tests |
| A submission contains passwords or API keys | High | Removed before the package is frozen; nothing is sent when cleaning fails; the organizer sees a notice |
| Cost overrun | Low–Medium | Organizer-triggered runs; token limits; usage recorded per evaluation |
| Long submissions cut off | Medium | Identical truncation + visible limitation (OD-13) |
| Extraction failure | Medium | Explicit statuses; no AI call without usable text (OD-12) |
| A harmful document crashes or blocks the server | Medium | Separate reading process with limits; the API goes on |
| Copied projects stay unnoticed, or a team is suspected wrongly | Medium | Similar places are shown to the organizer; never a score change, never an automatic decision |
| Loss of data | High | `python -m app.backup`, tested by restoring; who does it and how often is open (BCK-02) |

## 20. Assumptions and limitations

See `ASSUMPTIONS_AND_OPEN_DECISIONS.md` for A-01 … A-10 and all decisions OD-01 … OD-90. Key limitations: text-only evaluation; AI scores can be biased or wrong even when two providers agree; repeated runs of the same model may give slightly different scores; the names of the team are removed before the evaluation, but other names inside a document can reach the providers.
