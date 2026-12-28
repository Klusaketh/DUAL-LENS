# Database security

**Purpose.** The database holds the results. They must stay right even when the program has an error, when somebody steals the login of
the server, or when a person works directly in the database. [DATABASE_DESIGN.md](DATABASE_DESIGN.md) describes every table;
this page explains only the protection.

## 1. Four layers

```mermaid
flowchart TD
    A[1. The program checks the person for every request] --> B[2. The program has a limited login]
    B --> C[3. Row Level Security: no other login sees a row]
    C --> D[4. Rules inside the database refuse a wrong change, also from the owner]
```

| Layer | What it stops |
|---|---|
| **1. Permissions in the program** | A student who asks for another team's project ([ACCESS_CONTROL_MATRIX.md](ACCESS_CONTROL_MATRIX.md)) |
| **2. Two limited logins** | A stolen login of the API can neither change the schema nor write an evaluation, an automatic result or an audit entry of the past. The worker cannot act for a person |
| **3. Row Level Security on every table** | The public API of Supabase gets nothing, today and for every later table |
| **4. Triggers and checks** | Changed totals, a second final result, a limit other than 5, a changed document, a deleted audit entry |

| Login | Used by | May write | May never |
|---|---|---|---|
| Owner | the person who installs a new version, from the own computer | everything that the rules allow | – |
| `dual_lens_app` | the API | accounts, hackathons, projects, judge decisions, audit entries | evaluations, automatic results, changes of finished rows |
| `dual_lens_worker` | the evaluation worker | evaluations, verifications, automatic results | accounts, projects, rubrics, notes, decisions of a judge |

A hosted server **refuses to start** with the owner's login, with an old schema or without encryption.

## 2. Rules that hold for everybody, also for the owner

| Object | Rule |
|---|---|
| Audit log, final results, scores, quotes, verifications | Rows can be added, never changed or deleted |
| Final result | One per project. It must be the mean of the two valid totals, or the sum of the scores of the judge |
| Limit of 5 marks | A check in the table. Another value is refused |
| Approved rubric | Fixed. A change needs a new version |
| Submitted project, its documents and their text | Fixed. The text can only be emptied after the release or when the team removed the file from its draft |
| **`submission.md` and the list of files** (2.0) | Written together with the job. Only emptied once, after the release |
| Evaluation job | Its input never changes, a finished job stays finished |
| Released results | Released once |

The same rules exist twice: for PostgreSQL in `supabase/migrations/`, for SQLite in `backend/app/database/triggers.py`. The tests run on both.

## 3. Audit log

Every entry holds the hash of the one before it. A changed or missing entry breaks the chain (`GET /audit-logs/verify`). An admin can note a checkpoint
outside of the server. Then even the removal of the newest entries is found. An official decision and its entry are saved in the same
transaction: without the entry there is no decision.

## 4. Connection, limits and outages

- Encrypted connection. With `DATABASE_CA_FILE` the server also checks that it really talks to our database.
- A query may take 30 seconds, a lock 10 seconds, an idle transaction 60 seconds. Then the database ends it.
- When the database does not answer, every request gets a clear 503 and nothing is decided. `GET /ready` says so.
- Error messages and logs never contain the values of a query.

## 5. A new table: what to do

1. Model in `backend/app/models/`, migration in `supabase/migrations/` (never change an old file).
2. `ENABLE ROW LEVEL SECURITY`, a `GRANT` and a policy for each of the two logins that need it.
3. The same rules in `triggers.py` for SQLite.
4. A line in the list `EXPECTED` of `backend/tests/test_database_roles.py`. **Without it the tests fail**, so nobody can forget it.
5. `SCHEMA_VERSION` in `backend/app/database/session.py`, and `DATABASE_DESIGN.md`.

## 6. Acceptance criteria and evidence

| Criterion | Test |
|---|---|
| Every table gives exactly the agreed rights | `test_every_table_gives_exactly_the_agreed_rights` (PostgreSQL) |
| Neither program can remove a protection | `test_neither_program_can_remove_a_protection` (PostgreSQL) |
| Nothing changes after the evaluation | `test_nothing_changes_after_the_evaluation` |
| Results and the audit log refuse changes | `test_tc_sec_04_the_database_refuses_to_change_results`, `test_audit_log_is_append_only` (PostgreSQL) |
| Results match their decision | `test_a_judge_result_must_be_the_sum_of_the_judges_scores` |
| Without an audit entry there is no release | `test_no_release_without_its_audit_entry` |
| Restored data keep all rules | `test_a_restored_server_goes_on_where_the_copy_was_made` |

## 7. Remaining limitations

- Not tested with a real Supabase project, only with a local PostgreSQL 17.
- The owner of the database can switch rules off on purpose. The audit chain and a checkpoint show later that something was changed.
- SQLite is only for the demo. It has no logins and no Row Level Security.
- The database is not encrypted by us. Supabase encrypts its disks. Our own copies need an encrypted place
  ([BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md)).

**Pending decisions:** none for the rules. The values for backups are open (BCK-02).
