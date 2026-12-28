# Security summary

**Purpose.** How Dual Lens protects student data, scores and accounts, in a form that everybody may read. Team Deep Spark, version 2.1,
2026-12-28.

It describes what the program does and how that is tested. It is not a certificate. Dual Lens has not been checked by an
external security tester, and no real hackathon has used it yet.

```mermaid
flowchart LR
    U[Upload] --> R[Rules, virus check, reading process without keys]
    R --> C[Secrets and names are removed]
    C --> T[One frozen text for both evaluators]
    T --> A[Evaluator A] & B[Evaluator B]
    A & B --> V[Fixed Python rules decide]
    V -->|"valid, at most 5 marks apart"| F[Final result]
    V -->|everything else| J[A judge decides]
    J --> F
    F --> L[Audit log, only additions]
```

## 1. Private information before the evaluation

Everything a team wrote is cleaned before the evaluation package is frozen. Both evaluators receive exactly the same package.

| Removed | Replaced by |
|---|---|
| Private keys, API keys, passwords, login tokens, passwords inside database addresses | `[PRIVATE_KEY_REMOVED]`, `[API_KEY_REMOVED]`, `[PASSWORD_REMOVED]`, `[LOGIN_TOKEN_REMOVED]` |
| Names, e-mail addresses and IDs of the team | `[MEMBER_1]` … |
| Team, institution and GitHub account of the team | `[TEAM]`, `[INSTITUTION]`, `[TEAM_ACCOUNT]` |
| Other e-mail addresses and phone numbers | `[EMAIL]`, `[PHONE]` |

- The rules see a file as a whole, so a key that runs over several pages or paragraphs is found.
- A second check looks at the finished package. If it finds a known kind of secret, or if cleaning fails, **nothing is sent** and a
  judge decides (reason `SANITIZATION_FAILED`).
- The text says what is a claim of the team and what our program saw in the files. Nothing is ever executed, so it never says that
  something works.
- Judges read the same cleaned text. Only numbers by kind are stored ("2 passwords"), never a removed value.
- The original document does not change. The organizer sees that it contains a secret and can tell the team to replace it.

**Limits.** No set of rules finds every secret. Not recognized: a password in the middle of a sentence without the word "password",
a password with spaces in quotation marks, text inside pictures, and names of people who are not in the team.

## 2. The 5-mark rule and the results

- The limit of 5 marks is a constant in the code and a check in the database. No setting, request or admin page can change it, and a
  program with another value does not start. All arithmetic uses exact decimal numbers.
- A final result is stored once. The database compares it with the decision it comes from: the mean of two valid totals, or the sum of
  the judge's scores. It cannot be changed or deleted.
- Submitted projects, their documents, approved rubrics, evaluations, decisions and released results are protected by the database
  itself, in SQLite and in PostgreSQL.
- An official decision and its entry in the audit log are saved together or not at all.
- **The similarity check never changes a score, a status or a decision.** It is a hint for people.

## 3. Accounts and logins

- Every request is checked on the server: the signature and the time of the token, an open login, an active account, the role, and the
  person's connection to the object. [ACCESS_CONTROL_MATRIX.md](ACCESS_CONTROL_MATRIX.md) lists all endpoints.
- Logging out ends the login on the server, on one device or on all. A copied token is then useless. An admin can block an account, and
  all its logins end immediately.
- The demo login is limited per account and per computer, always gives the same answer for a wrong login, and does not start on a public
  server. A public server uses Supabase Auth.
- Public registration creates only students. A judge needs an invitation, an organizer the approval of an admin.
- A second login step with an authenticator app is ready. It stays switched off until the team decides for whom.

## 4. Uploads and requests

- Name, type and content of a file must fit together. A separate process without any key reads it, with limits for size, pages, time and
  memory. Nothing from a project is ever executed, installed or unpacked to the disk. A virus check with ClamAV can be switched on.
  Files from before that are held until they are checked.
- The limits also hold when several files arrive at the same moment.
- Every kind of request has limits for its size, its duration and the number per minute.
- The website runs only its own scripts, and no other website can show it in a frame.
- [FILE_PROCESSING_SECURITY.md](FILE_PROCESSING_SECURITY.md) has the details. ZIP files with source code are refused until the team approves them.

## 5. Audit log and monitoring

- The audit log can only be added to. Every entry contains the hash of the one before it, so changed or missing entries are found. A
  checkpoint that is kept outside also shows whether the newest entries were removed.
- Recorded: official actions, logins, failed logins, logouts, blocked accounts, role changes, refused access and uploads, reached limits, and
  downloads and exports by organizers, judges and admins. Every entry has an outcome and the ID of the request.
- Passwords, tokens and keys are removed from entries, from the server log and from error messages. A line of the server log has the role
  of a person, never a name.
- The security page shows admins what needs attention: only numbers, no names and no content. ([picture](screenshots/v20-security.jpg))
- `python -m app.backup` makes copies and tests them by restoring them.

## 6. Database

| Login | Used by | May not |
|---|---|---|
| Owner | the person who installs a new version, from the own computer | – |
| `dual_lens_app` | the API | change the schema, change or delete results, write an evaluation or an automatic result |
| `dual_lens_worker` | the evaluation worker | read logins or invitations, change projects, rubrics or roles, write in the name of a judge |

Row Level Security is on for every table. The public roles of Supabase have no rights. A hosted server refuses to start with the owner's
login, with an old schema or without encryption. Queries and locks have time limits. See [DATABASE_SECURITY.md](DATABASE_SECURITY.md).

## 7. How it is tested

[TEST_RESULTS.md](TEST_RESULTS.md) has the numbers, [SECURITY_TEST_PLAN.md](SECURITY_TEST_PLAN.md) shows the test for every required case. The
tests use invented people and secrets, fake providers and their own databases, on SQLite and on PostgreSQL with the limited logins. They
call every endpoint as eight different kinds of people, and they check exactly what would be sent to the evaluators. A test that tries to
reach another computer fails.

**Not tested yet:** the real services of Supabase, Render, Vercel, GitHub Actions, ClamAV and both evaluation providers.

## 8. More

| Question | Document |
|---|---|
| What do we protect, against whom, and how does it fit together? | [SECURITY_DESIGN.md](SECURITY_DESIGN.md) |
| How are the evaluators protected against tricks? | [AI_SECURITY.md](AI_SECURITY.md) |
| What happens with personal data? | [PRIVACY.md](PRIVACY.md) |
| What is still open, and which risks stay? | [RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md) |
