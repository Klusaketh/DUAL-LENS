# Dual Lens

**Two independent perspectives. One evidence-based evaluation.**

Dual Lens is an AI-assisted platform for evaluating hackathon submissions. Two different AI providers (OpenAI and Anthropic Claude) each score a submission **independently** against the same approved rubric. A deterministic verification engine checks both results:

- both valid **and** totals within **5 marks** (5 included) → finalized automatically (proposed: mean of the two)
- anything else (difference above 5, invalid, missing or failed output) → a human evaluator decides and must justify the decision

Every model result, verification decision and human action is kept in an audit trail. Dual Lens supports human judgement; it does not replace it, and two agreeing AI models are not proof that a score is correct.

## Team — Deep Spark

| S.No. | Student ID | Name                       |
| ----- | ---------- | -------------------------- |
| 1     | 2300031522 | P Saketha Sreevatsa        |
| 2     | 2300032575 | Mulla Javeed               |
| 3     | 2300031341 | K Bonishira Akshaya        |
| 4     | 2300032353 | M Lohitha                  |
| 5     | 2300040035 | Naishadh Vytla             |
| 6     | 2300031006 | Pathuri Lakshmi Pradeepthi |

Individual role allocation: **to be confirmed by the team.**

## Project status

A **working prototype** runs on one laptop: backend, frontend, demo data and 281 passing backend tests ([results](docs/TEST_RESULTS.md)). It uses SQLite, a simple login and, by default, scripted AI answers (mock mode). Supabase, deployment and evaluations with real AI models are still to do. [docs/PROTOTYPE_NOTES.md](docs/PROTOTYPE_NOTES.md) lists every simplification and its upgrade.

## Run the prototype (Windows PowerShell)

You need Python 3.11 or newer and Node.js 20.9 or newer. No AI key is needed.

**1. Install (only once)**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm.cmd install
```

**2. Create fresh demo data** (deletes the local database and uploads; stop the backend first)

```powershell
cd backend
.\.venv\Scripts\python -m app.seed --reset --demo
```

**3. Start the backend** (first terminal, in `backend`)

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

**4. Start the frontend** (second terminal, in `frontend`)

```powershell
npm.cmd run dev
```

Open <http://localhost:3100>. The interactive API documentation is at <http://localhost:8000/docs>.

On macOS or Linux, use `.venv/bin/python` and `npm`.

### Demo in 5 minutes

Use the sign-in details printed by the local demo setup. Open each role in a separate browser tab.

1. **Organizer:** open "Smart Solutions Challenge", click **Start evaluation**. Three projects are finalized automatically (82/85, 80/85 with a difference of exactly 5, 90/90). Three go to a human (78/85, a timeout of B, an invalid answer of A).
2. **Evaluator:** open a review, compare A and B side by side, enter scores and a justification, finalize. Do this for all three.
3. **Organizer:** click **Release results to students** and download the CSV file.
4. **Student:** open the project and see the released result.
5. **Admin:** click **Check the chain** to prove that the audit log is unchanged.

To show the student side from the start, use the open hackathon "Campus Innovation Sprint".

### Run the tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest
```

The tests use a temporary database and never call a paid API.

### PostgreSQL (Phase 2, optional for now)

The prototype still uses SQLite by default. The PostgreSQL schema lives in `supabase/migrations/` (8 plain SQL files: tables, triggers, Row Level Security).

1. Install PostgreSQL 17 locally (for example `winget install PostgreSQL.PostgreSQL.17`) and add `C:\Program Files\PostgreSQL\17\bin` to `PATH`.
2. Keep the password out of the project: put it in `%APPDATA%\postgresql\pgpass.conf` as `localhost:5432:*:postgres:<password>`.
3. Run the tests on PostgreSQL. Every test gets a fresh, migrated database that is dropped afterwards. Only a server on this computer is accepted:

```powershell
cd backend
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres@localhost:5432/postgres"
.\.venv\Scripts\python -m pytest
```

4. To run the app itself on PostgreSQL, create an empty database, set `DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/<name>` in `backend/.env`, then run `python -m app.database.migrate` and `python -m app.seed --demo`.

`tests/test_postgres_schema.py` runs only on PostgreSQL. It checks that the schema matches the models, that every table has RLS, and that the triggers refuse forbidden changes.

### Real AI mode (costs money)

1. Copy `backend/.env.example` to `backend/.env`. Git ignores this file. Never share it.
2. In `.env`, set:

```text
AI_MODE=real
OPENAI_API_KEY=...        OPENAI_MODEL_ID=...
ANTHROPIC_API_KEY=...     ANTHROPIC_MODEL_ID=...
JWT_SECRET=...            (at least 32 random characters)
CORS_ORIGINS=http://localhost:3100
```

Write each setting on its own line. The models must support structured output (JSON schema). 3. Restart the backend. The yellow mock banner disappears. 4. Start with one or two of your own submissions and check the results. Each evaluation makes one request to each provider, plus up to 2 retries after a timeout or a provider error.

## Technology

| Layer                  | Prototype                                         | Planned                              |
| ---------------------- | ------------------------------------------------- | ------------------------------------ |
| Frontend               | Next.js, React, TypeScript, Tailwind CSS          | same, on Vercel                      |
| Backend                | Python, FastAPI, Pydantic, SQLAlchemy             | same, on Render                      |
| Database, login, files | SQLite, own JWT login, local private folder       | Supabase (PostgreSQL, Auth, Storage) |
| AI evaluators          | OpenAI (A) and Anthropic Claude (B), or mock mode | same                                 |
| Documents              | PyMuPDF, python-docx, python-pptx                 | same                                 |

## Documentation

| Document                                                                         | Contents                                                                                                 |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| [docs/PROJECT_RULES.md](docs/PROJECT_RULES.md)                                   | The ten rules that must never break, the mandatory tests and how each phase is done                      |
| [docs/AUDIT_AND_IMPLEMENTATION_PLAN.md](docs/AUDIT_AND_IMPLEMENTATION_PLAN.md)   | Audit of the prototype against the master prompt, and the plan for phases 2–9                            |
| [docs/ASSUMPTIONS_AND_OPEN_DECISIONS.md](docs/ASSUMPTIONS_AND_OPEN_DECISIONS.md) | Assumptions, the 25 approved design decisions and the open decisions OD-26 … OD-40                      |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)                                     | Functional and non-functional requirements, user stories, acceptance criteria, exclusions                |
| [docs/HLD.md](docs/HLD.md)                                                       | High-level design with context, component, data-flow, workflow, deployment and use-case diagrams         |
| [docs/LLD.md](docs/LLD.md)                                                       | Initial low-level design: modules, algorithms, state machine, class and sequence diagrams, planned tests |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)                               | Tables, constraints, ER diagram, RLS summary, planned migrations                                         |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md)                           | REST endpoints, roles, schemas, errors, examples                                                         |
| [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md)                       | Architecture decision records (TD-01 … TD-20)                                                            |
| [docs/PROTOTYPE_NOTES.md](docs/PROTOTYPE_NOTES.md)                               | How the prototype works, what is simplified, how to upgrade                                              |
| [docs/UX_IMPLEMENTATION.md](docs/UX_IMPLEMENTATION.md)                           | UX upgrade: audit, status of the 20 UX patterns, phase plan, open decisions D-1 … D-5                    |
| [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)                                     | Real test output, and what was not tested                                                                |
| [docs/CHANGELOG.md](docs/CHANGELOG.md)                                           | Change history                                                                                           |

Later phases will add: SECURITY_DESIGN, AI_EVALUATION_METHODOLOGY, TEST_PLAN, DEPLOYMENT_GUIDE, USER_GUIDE, RISKS_AND_LIMITATIONS.

## Repository structure

```
DUAL LENS/
├── backend/
│   ├── app/
│   │   ├── ai/          the two AI evaluators, prompts, mock mode
│   │   ├── api/v1/      HTTP endpoints
│   │   ├── services/    document processing, validation, verification, review, audit
│   │   ├── models/      database tables
│   │   ├── security/    login, roles, ownership checks
│   │   └── seed.py      demo data
│   └── tests/
├── frontend/
│   ├── app/             pages
│   ├── dashboard/  evaluations/  reviews/  submissions/    parts of the pages
│   └── components/  lib/  types/
├── supabase/migrations/ SQL migrations for PostgreSQL / Supabase (0001 … 0008)
└── docs/
```

## Local product preview

Use Settings for workspaces and judge invitations. In an organizer event, close submissions before capturing links in Evaluation. Capture public repositories before starting evaluation. Review slides and source excerpts in Human reviews. Released results include a print option and one appeal per team.

See [Product preview](docs/PRODUCT_PREVIEW.md) for setup, limits and remaining launch work.
