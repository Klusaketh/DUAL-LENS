# Dual Lens

**Calibo AI Academy · Dual Lens 2.1**

[Open the interactive demo](https://dual-lens-academy.vercel.app/). Explore six fictional submissions without an account. The demo uses no backend and sends no project data to evaluators.

To build this page locally, run `npm ci` and `npm run build:demo` in `frontend`. Start `python -m http.server 3101 --bind 127.0.0.1 --directory dist-demo` and visit [localhost](http://127.0.0.1:3101/).

For all four roles, follow the prototype instructions below. Read the [database handoff](docs/DEPLOYMENT_GUIDE.md) before upgrading an existing database. This update adds two migrations.

**Two independent perspectives. One evidence-based evaluation.**

Dual Lens is an AI-assisted platform for evaluating hackathon submissions. Two independent providers (Evaluator A and Evaluator B) each score a submission **independently** against the same approved rubric. A deterministic verification engine checks both results:

- both valid, totals within **5 marks** (5 included) and no other referral condition → finalized at the mean of the two
- anything else (difference above 5, invalid, missing or failed output) → a human evaluator decides and must justify the decision

Every model result, verification decision and human action is kept in an audit trail. Dual Lens supports human judgement; it does not replace it, and two agreeing AI models are not proof that a score is correct.

Before the evaluation the program removes secrets and names, and puts all readable files of a project into one well-ordered text. Both evaluators read exactly this text, and a judge can open it. Organizers can also see which projects of a hackathon look alike. That is a hint for people and never changes a score.

![The home page: two lenses that show how close both evaluators are](docs/screenshots/v11-home.jpg)

| One clear next step for the organizer | Do both evaluators agree? |
|---|---|
| ![Hackathon page](docs/screenshots/v11-hackathon.jpg) | ![Agreement map](docs/screenshots/v11-insights.jpg) |

| What did both evaluators read? | Do two projects look alike? |
|---|---|
| ![List of all files of a project](docs/screenshots/v20-evidence.jpg) | ![Two projects side by side](docs/screenshots/v20-pair.jpg) |

## Team — Deep Spark

| S.No. | Student ID | Name                       | Project role                     |
| ----- | ---------- | -------------------------- | -------------------------------- |
| 1     | 2300031522 | P Saketha Sreevatsa        | Team lead, database, deployment  |
| 2     | 2300032575 | Mulla Javeed               | Backend                          |
| 3     | 2300031341 | K Bonishira Akshaya        | Frontend                         |
| 4     | 2300032353 | M Lohitha                  | Verification engine              |
| 5     | 2300040035 | Naishadh Vytla             | AI integration                   |
| 6     | 2300031006 | Pathuri Lakshmi Pradeepthi | Integration and testing          |

## Project status

The whole way from a new hackathon to printed certificates runs on one laptop, with scripted AI answers (mock mode).
The newest test numbers are in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md), the changes in [docs/CHANGELOG.md](docs/CHANGELOG.md).

**Not tested yet:** live evaluator models, a real Supabase project, real e-mails, and a public server.
[docs/RISKS_AND_LIMITATIONS.md](docs/RISKS_AND_LIMITATIONS.md) has the complete list, [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) the steps, and [docs/PRIVACY.md](docs/PRIVACY.md) what is needed before real students use it.

## Run the prototype (Windows PowerShell)

You need Python 3.11 or newer and Node.js 20.9 or newer. No AI key is needed.

**1. Install (only once)**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm.cmd ci
cd ..
```

**2. Create the demo data** in a fresh local folder. Use the temporary launcher above if you already have local data.

```powershell
cd backend
.\.venv\Scripts\python -m app.seed --demo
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

1. **Organizer:** open "Smart Solutions Challenge", click **Start evaluation**. Three projects are finalized by the rule (82/85, 80/85 with a difference of exactly 5, 90/90). Three go to a judge (78/85, a timeout of B, an invalid answer of A). **Insights** shows how close both evaluators are, and **Compare projects** finds two projects that share code.
2. **Judge:** open a project, compare A and B, look at "What both evaluators received", enter scores and a reason, confirm, type `FINAL` and save the decision. Do this for all three.
3. **Organizer:** click **Release results**, type `RELEASE` to confirm and download the CSV file.
4. **Student:** open the project, see the result and get the certificate.
5. **Admin:** click **Check the chain** to prove that the audit log is unchanged. The **Security** page shows refused logins and whether everything works.

To show the student side from the start, use the open hackathon "Campus Innovation Sprint". A project with a public GitHub link also shows how the code is read. The moon in the top bar turns on the dark theme.

### Run the tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest
```

The tests use a temporary database and never call a paid API. For the website, in `frontend`:

```powershell
npm.cmd run typecheck
npm.cmd test
```

The browser tests start the complete program by themselves. Ports 8000 and 3100 must be free:

```powershell
npx.cmd playwright install chromium
npm.cmd run build
npm.cmd run test:browser
```

If one fails, the log of the API is in `frontend/e2e/.state/api.log`. [docs/SECURITY_TEST_PLAN.md](docs/SECURITY_TEST_PLAN.md) shows what is tested.

### Copies of the data

`.\.venv\Scripts\python -m app.backup create` (in `backend`) saves the database and all documents and tests the copy. Keep it encrypted, it holds personal data. See [docs/BACKUP_AND_RECOVERY.md](docs/BACKUP_AND_RECOVERY.md).

`.\.venv\Scripts\python -m app.alerts` shows what needs attention, the same points as the Security page.

### PostgreSQL (optional on a laptop, required on a server)

The laptop demo uses SQLite. The PostgreSQL schema lives in `supabase/migrations/` as plain SQL files: tables, triggers and Row Level Security.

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

Write each setting on its own line. The models must support structured output (JSON schema).

3. Restart the backend. The mock notice disappears.
4. Start with one or two of your own submissions and check the results. Each evaluation makes one request to each provider, plus up to 2 retries after a timeout or a provider error.

## Technology

| Layer                  | Prototype                                         | Planned                              |
| ---------------------- | ------------------------------------------------- | ------------------------------------ |
| Frontend               | Next.js, React, TypeScript, Tailwind CSS          | same, on Vercel                      |
| Backend                | Python, FastAPI, Pydantic, SQLAlchemy             | same, on Render                      |
| Database, login, files | SQLite, own JWT login, local private folder       | Supabase (PostgreSQL, Auth, Storage), code ready, not tested live |
| AI evaluators          | OpenAI (A) and Anthropic Claude (B), or mock mode | same                                 |
| Documents              | PyMuPDF, python-docx, python-pptx                 | same                                 |

## Documentation

| Document                                                                         | Contents                                                                                                 |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| [docs/PROJECT_RULES.md](docs/PROJECT_RULES.md)                                   | The ten rules that must never break, the mandatory tests and how each phase is done                      |
| [docs/AUDIT_AND_IMPLEMENTATION_PLAN.md](docs/AUDIT_AND_IMPLEMENTATION_PLAN.md)   | Audit of the prototype against the master prompt, and the plan for phases 2–9                            |
| [docs/ASSUMPTIONS_AND_OPEN_DECISIONS.md](docs/ASSUMPTIONS_AND_OPEN_DECISIONS.md) | Assumptions, approved decisions, and in sections 4.8 to 4.10 the choices that still need a yes             |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)                                     | Functional and non-functional requirements, user stories, acceptance criteria, exclusions                |
| [docs/HLD.md](docs/HLD.md)                                                       | High-level design with context, component, data-flow, workflow, deployment and use-case diagrams         |
| [docs/LLD.md](docs/LLD.md)                                                       | Initial low-level design: modules, algorithms, state machine, class and sequence diagrams, planned tests |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)                               | Tables, constraints, ER diagram, RLS summary, planned migrations                                         |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md)                           | REST endpoints, roles, schemas, errors, examples                                                         |
| [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md)                       | Architecture decision records                                                                            |
| [docs/PROTOTYPE_NOTES.md](docs/PROTOTYPE_NOTES.md)                               | How the prototype works, what is simplified, how to upgrade                                              |
| [docs/UX_IMPLEMENTATION.md](docs/UX_IMPLEMENTATION.md)                           | UX upgrade: audit, status of the 20 UX patterns, phase plan, open decisions D-1 … D-5                    |
| [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)                                     | Real test output, and what was not tested                                                                |
| [docs/CHANGELOG.md](docs/CHANGELOG.md)                                           | Change history                                                                                           |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Steps from the laptop to a public server |
| [docs/PRIVACY.md](docs/PRIVACY.md) | What happens with personal data, and what is needed before real students |
| [docs/SUBMISSION_PROCESSING.md](docs/SUBMISSION_PROCESSING.md) | From uploaded files to `submission.md`, the text that both evaluators read |
| [docs/PLAGIARISM_DETECTION.md](docs/PLAGIARISM_DETECTION.md) | How similar projects are found, what the numbers mean, and why they are never a proof |
| [docs/SECURITY_SUMMARY.md](docs/SECURITY_SUMMARY.md) | **Start here for security:** how data, scores and accounts are protected, and what is still open |
| [docs/SECURITY_DESIGN.md](docs/SECURITY_DESIGN.md) | What we protect, against whom, and the design behind it |
| [docs/ACCESS_CONTROL_MATRIX.md](docs/ACCESS_CONTROL_MATRIX.md) | Who may use which endpoint. A test compares it with the program |
| [docs/DATABASE_SECURITY.md](docs/DATABASE_SECURITY.md), [docs/FILE_PROCESSING_SECURITY.md](docs/FILE_PROCESSING_SECURITY.md), [docs/AI_SECURITY.md](docs/AI_SECURITY.md) | Rules inside the database, uploads and archives, the two evaluators |
| [docs/SECURITY_TEST_PLAN.md](docs/SECURITY_TEST_PLAN.md) | Every required case and the test that covers it |
| [docs/BACKUP_AND_RECOVERY.md](docs/BACKUP_AND_RECOVERY.md) | Copies, putting one back, and what to do after a failure |
| [docs/RISKS_AND_LIMITATIONS.md](docs/RISKS_AND_LIMITATIONS.md) | What was never tested, which risks stay, what the team has to decide |

## Repository structure

```
DUAL LENS/
├── backend/
│   ├── app/
│   │   ├── ai/          the two AI evaluators, prompts, mock mode
│   │   ├── api/v1/      HTTP endpoints
│   │   ├── files/       the way of an uploaded file: rules, virus check, reading process
│   │   ├── pipeline/    submission.md, the text for both evaluators
│   │   ├── similarity/  similar projects
│   │   ├── services/    cleaning, validation, verification, review, audit
│   │   ├── models/      database tables
│   │   ├── security/    login, roles, ownership checks, limits
│   │   ├── backup/      copies of all data
│   │   └── seed.py      demo data
│   └── tests/
├── frontend/
│   ├── app/             pages
│   ├── dashboard/  evaluations/  reviews/  similarity/  submissions/    parts of the pages
│   ├── components/  lib/  types/
│   └── e2e/             browser tests of the complete program
├── supabase/migrations/ SQL migrations for PostgreSQL / Supabase
├── .github/             checks for every push, updates of packages
├── render.yaml          the API server on Render, see docs/DEPLOYMENT.md
└── docs/
```

## Settings

`backend/.env.example` explains every setting. Without a `.env` file the demo runs with safe defaults.
Limits of the newest features: [docs/PRODUCT_PREVIEW.md](docs/PRODUCT_PREVIEW.md).
