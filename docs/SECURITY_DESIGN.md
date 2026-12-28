# Security design

**Purpose.** What Dual Lens protects, against whom, and with which part of the program. It is written for people who change the code.
[SECURITY_SUMMARY.md](SECURITY_SUMMARY.md) is the short version for everybody.

It is a design, not a certificate. No external security tester has checked the program, and no real hackathon has used it.

## 1. What is worth protecting

| Good | Damage |
|---|---|
| Scores and decisions | An unfair result, and nobody can prove what is right |
| Projects before the release | Another team copies the idea |
| Names, e-mail addresses, roll numbers | A privacy incident for the college |
| Keys of the providers and the database | Costs, and access to everything |
| The audit log | Without it, no decision can be explained |

## 2. Who could cause it

| Who | What they might try |
|---|---|
| A student | Read other projects or early results, influence the evaluators with hidden instructions, upload a harmful file |
| A judge or organizer | Decide in the own hackathon, look at things without a reason, change a result afterwards |
| A stranger on the internet | Guess passwords, flood the server, inject a script, use a stolen login |
| An outside service | Answer wrongly, too late or not at all |
| We ourselves | A mistake in the code, a wrong setting, a lost laptop |

## 3. The borders

```mermaid
flowchart LR
    subgraph Browser
        W[Website]
    end
    subgraph Server
        API[API: checks every request]
        R[Reading process: no key, no network]
        K[Worker: evaluations only]
    end
    subgraph Services
        DB[(PostgreSQL, two limited logins)]
        ST[(Private storage)]
        AI[Two AI providers]
        GH[GitHub, read only]
    end
    W -- login in a header, HTTPS --> API
    API -- file through a pipe --> R
    API --> DB & ST & GH
    K --> DB & ST
    K -- one text without secrets and names --> AI
```

Everything that crosses a border is checked again on the other side: requests, files, answers of the AI, texts of a repository, and settings when
the server starts.

## 4. Protection by topic

| Topic | How | Read more |
|---|---|---|
| **Login** | Signed token plus an open login in the database, so logging out works at once. 30 tries per minute and computer, 10 per account. Supabase Auth on a public server | `backend/app/security/sessions.py`, `auth.py` |
| **Second login step** | Code from an authenticator app. Built, switched off until the team decides (`SECOND_FACTOR_ROLES`) | [DEPLOYMENT.md](DEPLOYMENT.md), step 2.5 |
| **Permissions** | Role and connection to the object, checked for every request. 404 for objects of others | [ACCESS_CONTROL_MATRIX.md](ACCESS_CONTROL_MATRIX.md) |
| **Requests** | Limits for size, time and number. Unknown fields are refused. Only the own website may ask from a browser | `backend/app/security/request_limits.py`, `rate_limit.py` |
| **Website** | A new secret number (nonce) for the scripts of every page: a foreign script does not run, and nothing is sent to another server. No cookies, so a forged form of another site has no login | `frontend/lib/csp.ts`, `frontend/proxy.ts` |
| **Files** | Fixed kinds, a separate reading process, private storage | [FILE_PROCESSING_SECURITY.md](FILE_PROCESSING_SECURITY.md) |
| **Evaluation** | Same frozen text for both, no secrets, strict checks, a judge in every doubtful case | [AI_SECURITY.md](AI_SECURITY.md) |
| **Results** | Exact decimal numbers, fixed 5-mark rule, one final result that nobody can change | [DATABASE_SECURITY.md](DATABASE_SECURITY.md) |
| **Records** | Audit log with a chain of hashes. No password, token or key in any log | [DATABASE_SECURITY.md](DATABASE_SECURITY.md), section 3 |
| **Operation** | Security page for admins, `/ready`, worker with a sign of life, tested backups | [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md) |
| **Packages** | Every version is fixed with its SHA-256. GitHub looks for known problems every Monday | `backend/requirements.txt`, `.github/workflows/checks.yml` |
| **Similar projects** | Only inside one hackathon, only for organizers and admins, never part of a score | [PLAGIARISM_DETECTION.md](PLAGIARISM_DETECTION.md) |

## 5. Principles

1. **In doubt, a person decides.** A failure never becomes a score.
2. **Two locks for important things.** The program and the database both refuse a changed result.
3. **A part gets only what it needs.** The reading process has no key, the worker no accounts, the website no secret.
4. **Known tools instead of own inventions.** Token, password hash, access policies and TLS come from PyJWT, `hashlib.scrypt`, PostgreSQL and the hosting service.
5. **A hosted server refuses to start** with demo settings, a too powerful database login or a missing setting.
6. **Nothing disappears silently.** Refused uploads, files that were not read, broken jobs and limits always have a reason that somebody can see.

## 6. What an admin sees

**Security** (`/admin/security`): failed logins, refused access, refused uploads and reached limits of the last day and week, evaluations with problems,
database, storage, worker, the last tested backup, and what is switched off. Only numbers, no names and no content. Points that need attention stand
on top. What the program cannot know is shown as unknown, for example wrong passwords at a hosted login. The page is a view. For messages,
`python -m app.alerts` writes the same points into the server log and ends with an error when something is broken. A scheduler has to
start it, and nobody gets an e-mail before the team decides who (OD-92).

## 7. Acceptance criteria and evidence

[SECURITY_TEST_PLAN.md](SECURITY_TEST_PLAN.md) names a test for every required case, and [TEST_RESULTS.md](TEST_RESULTS.md) has the results.

## 8. Remaining limitations and pending decisions

[RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md) has the complete list.
