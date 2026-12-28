# Risks and limitations

**Purpose.** One honest list: what could go wrong, what was never tried, and what only the team can decide. It contains no details that
would help an attacker. Version 2.1.0, 2026-12-28.

**How to use it.** Before every release: read section 1 and 2 and remove what is solved. A new accepted risk needs a reason and a date.

## 1. Known problems in packages

GitHub looks for known problems in all packages for every push and every Monday (`.github/workflows/checks.yml`, job `packages`).
One is accepted, because no fixed version exists:

| Package | Problem | Why it is accepted | What to do |
|---|---|---|---|
| `pillow` 13.0.0 (needed by the PowerPoint library) | `CVE-2026-137940`, in a calculation function for pictures | Neither Dual Lens nor `python-pptx` calls this function. Documents are read in a separate process without keys | Update as soon as a fixed version exists, and remove the exception from `checks.yml` |

`PyMuPDF` reads PDF files and has the licence AGPL. A public server may need to publish its source code or a paid licence. **The team has to clarify this.**

## 2. Never tested with the real thing

| What | Tested instead | Before a real event |
|---|---|---|
| Both AI models | Scripted answers, and the real libraries with fake servers | `DEPLOYMENT.md`, step 5: two or three own projects, with a monthly limit |
| Whether the scores are fair | – | A judge scores every project of the first hackathon too, then compare |
| Supabase: login, database, storage, second login step | A local PostgreSQL 17 and a fake login service | A test project, one account of each role |
| Virus scanner ClamAV | A fake scanner | One upload of the harmless EICAR test file |
| Render, Vercel, address of the visitors behind their proxies | The same settings on one computer | `DEPLOYMENT.md`, step 2.4 |
| Backups with a hosted project | Copy and restore with SQLite and a local PostgreSQL | Once, with documents and accounts |
| GitHub Actions of the new version | The same commands by hand | Look at the first run after the push |
| Many people at the same time | 200 projects in one comparison, 60 evaluations started at once, two documents read at once | A load test, if more than about 100 people hand in within an hour |
| An independent security test | Own tests ([SECURITY_TEST_PLAN.md](SECURITY_TEST_PLAN.md)) | Recommended before personal data of real students are stored |

## 3. Risks that stay

| Risk | What reduces it | What is left |
|---|---|---|
| Both models agree and are wrong | Judges can read the evidence, students can appeal | Agreement is no proof. Spot checks by people are needed |
| A project influences a model with hidden instructions | Scan, fenced blocks, strict checks, two models, a judge when in doubt | A new trick can work |
| A secret or a name is not recognized | Two different checks, the original stays private | No set of rules finds everything |
| A harmful document uses an error of the PDF library | Separate process without keys, limits for time and memory | It is no container. The process still has the rights of the system user |
| Somebody gets the password of an admin | Limited tries, log, one click ends all logins, second login step is ready | Without the second step the password alone is enough |
| Two teams copied from each other, and nobody sees it | Similarity check | It compares only this hackathon and only the files that were read |
| Two innocent teams look like copies | The page says "never a proof", shows the places, and changes no score | The organizers must talk to the teams first |
| Loss of the database | Tested copies, restore instructions | Copies are made by hand. Everything since the last copy is lost |
| The server stands still during the deadline | `/ready`, security page, clear messages, `python -m app.alerts` for a scheduler | Nobody gets an e-mail until the team sets it up (OD-92). Somebody has to look |
| One person has all passwords of the services | – | Two people need access before an event |

## 4. Limits of the program

- Pictures, scanned pages and videos are not read (no OCR). Links to a demo are only checked for an answer.
- At most 20 files of a repository, 15 MB per file, 5 files per project, 1,000 pages, 200,000 characters for the evaluators.
- The program does not run the code of a project, so nobody checks whether it works.
- One hackathon with up to 200 projects can be compared. Evaluations run a few at a time (`EVALUATION_CONCURRENCY`).
- The times of old logins are never deleted (table `user_sessions`, without the address of the computer). Proposal: OD-95.
- The website is only in English.

## 5. Decisions of the team

| Topic | Where |
|---|---|
| Choices of version 1.2, 2.0 and 2.1 that need a yes or no (OD-66 to OD-95) | [ASSUMPTIONS_AND_OPEN_DECISIONS.md](ASSUMPTIONS_AND_OPEN_DECISIONS.md), sections 4.9 to 4.11 |
| Second login step: for whom? | OD-71 |
| How much data may be lost, how long may the platform be down, who makes the copies? | [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md), section 5 |
| Privacy notice: contact address, a check by somebody who knows the law | [PRIVACY.md](PRIVACY.md) |
| Website branding approved on 2026-12-28. Certificates remain unbranded | OD-65 |
| Rules on GitHub: nobody can push directly to `main` | Settings of the repository, only the owner can do it |

## 6. Evidence

The numbers of all tests are in [TEST_RESULTS.md](TEST_RESULTS.md). A test that was skipped is counted as skipped there.
