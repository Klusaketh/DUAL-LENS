# Backup and recovery

**Purpose.** What to do so that no result is lost, and how to get back to work after a failure.

**Current behaviour.** `python -m app.backup` makes a complete copy of the database and of all documents, restores it into a
temporary place and checks it. Only a copy that was really restored counts. The security page shows the last one.

**Never tested with real accounts.** The commands were tested with SQLite and with a local PostgreSQL 17, not yet with a
Supabase project.

## 1. What belongs to a backup

| Part | Where it is | In the copy? |
|---|---|---|
| All tables: accounts, projects, evaluations, decisions, results, audit log | SQLite file or PostgreSQL | Yes |
| Uploaded documents | `backend/data/uploads` or the private bucket `submissions` | Yes, with a fingerprint (SHA-256) for each one |
| Documents that a team removed or that were deleted after 180 days | Nowhere any more | No |
| Program and migrations | Git | No, Git has them |
| Keys and passwords of the server | Settings of the hosting services | No. Keep a list of the **names** and of where to get new ones |
| Login accounts of the hosted server | Supabase Auth | **No**, see section 6 |

```mermaid
flowchart LR
    A[Database] --> C[create]
    B[Documents] --> C
    C --> D[(One ZIP file with a list of fingerprints)]
    D --> E[verify: restore into an empty temporary place]
    E --> F{Same rows, audit chain intact, documents unchanged?}
    F -- yes --> G[Audit entry, shown on the security page]
    F -- no --> H[Error, the copy does not count]
```

## 2. Make a copy

On a laptop with the demo database (backend folder):

```powershell
.\.venv\Scripts\python -m app.backup create
```

The copy is saved in `backend/backups/` and tested at once. The program may keep running meanwhile.

For the hosted server, from the laptop of the person who is responsible:

```powershell
$env:MIGRATION_DATABASE_URL = Read-Host "Connection string of the owner"
$env:BACKUP_TEST_DATABASE_URL = Read-Host "Address of an EMPTY local PostgreSQL database"
$env:AUTH_MODE = "supabase"; $env:STORAGE_MODE = "supabase"
$env:SUPABASE_URL = "https://<project>.supabase.co"
$env:SUPABASE_SERVICE_KEY = Read-Host "Secret key"
.\.venv\Scripts\python -m app.backup create D:\DualLensBackups
Remove-Item Env:MIGRATION_DATABASE_URL, Env:SUPABASE_SERVICE_KEY, Env:BACKUP_TEST_DATABASE_URL
```

The command prints how long the restore with all checks took, and the security page shows this time and the number of missing documents
(2.1). It is the measured part of the downtime in section 5: people still have to notice the failure and change the settings.

All tables are read in one transaction, so they belong to the same moment. Without `BACKUP_TEST_DATABASE_URL` the copy is
made, but it does not count as tested. The test database is emptied afterwards, because it holds personal data.

## 3. Rules for the copies

| Rule | Reason |
|---|---|
| Keep them **encrypted**: an encrypted drive (BitLocker), or 7-Zip with AES-256 and a password that is stored somewhere else | One file holds the personal data of all participants. The tool does not encrypt by itself |
| Two places, one of them not the computer of the server | A stolen or broken laptop must not take both |
| Only two named people of the team have access | Everybody else has no reason to read them |
| Never into Git, a chat, an e-mail or a shared folder | `.gitignore` refuses the folder `backend/backups/`, but not every place |
| Delete copies after 30 days | Deleted accounts and documents live on in old copies. `create` names the copies that are too old |

## 4. Put a copy back

`restore` never overwrites anything. It needs an empty database and an empty document folder.

1. Stop the program.
2. **Move** the old database and the folder `uploads` away. Do not delete them. For PostgreSQL, create a new, empty
   database or a new Supabase project with a private bucket `submissions`.
3. Set the same settings as for `create`, but with the address of the new database.
4. `python -m app.backup restore <file>`
5. PostgreSQL: `python -m app.database.roles`, because the new database needs new passwords for the server.
6. Start the program. Check on the security page: database and storage work. On the audit page: "Check the chain".
7. All old logins have ended. This is on purpose: a login that was closed after the copy would be open again otherwise.
8. Repeat the deletion of accounts that people deleted after the copy was made. They are in the audit log of the old
   database (`ACCOUNT_DELETED`), if it can still be read.

A copy of an older version works too: the migrations that were added since then run afterwards.

## 5. How often, how long: decision of the team (BCK-02)

| Question | Proposal | What it means |
|---|---|---|
| How much work may be lost at most (RPO)? | 24 hours. **During an event:** one copy right after the submission deadline and one before the results are released | Between two copies, everything is lost in the worst case |
| How long may the platform be down (RTO)? | 4 hours | Somebody of the team must be reachable during an event |
| How long do we keep copies? | 30 days | Must fit the privacy notice |
| Who does it? | Two named people | One alone can be ill |

**Pending decision:** the team has not confirmed these values yet.

## 6. What can go wrong

| Failure | What the program does | What you do |
|---|---|---|
| Database does not answer | Every request gets a clear 503, nothing is decided. `/api/v1/ready` says `not_ready` | Wait, or look at the status page of Supabase |
| Storage does not answer, disk full | The upload is refused with 503. No row and no half file stays | Free some space, the team uploads again |
| Upload breaks off | Nothing is stored | The team uploads again |
| Worker stops or hangs | Waiting evaluations stay in the queue. A running one goes to a judge at the next start | Security page, then start the worker again |
| Evaluator does not answer | Two more tries, then a judge decides | Security page shows the reason |
| Audit log cannot be written | The official decision is not saved either | Look at the server log |
| New version does not work | – | `DEPLOYMENT.md`, step 7: restore the copy **and** install the older program |
| Supabase project is lost | The copy has all data, but not the login accounts | New project, restore, and copy the accounts with the way that [Supabase describes](https://supabase.com/docs/guides/troubleshooting/migrating-auth-users-between-projects). It needs an own dump of the schema `auth`. **Not tried yet**, see section 8 |

## 7. Evidence

| Check | Where |
|---|---|
| A copy is made, restored, compared and shown | `test_a_copy_is_made_tested_and_shown` |
| A restored server works, with the same results, documents and database rules | `test_a_restored_server_goes_on_where_the_copy_was_made` |
| Nothing is ever overwritten, and a failed restore can run again | `test_a_restore_never_overwrites_anything`, `test_a_restore_that_failed_in_the_middle_can_run_again` |
| Damaged, changed, unfinished and manipulated copies are refused | `test_a_changed_or_incomplete_copy_is_refused` |
| A changed audit log is noticed | `test_a_changed_audit_log_in_the_copy_is_noticed` |
| A copy of an older version works | `test_a_copy_of_an_older_version_gets_the_new_tables` (PostgreSQL) |

Relevant files: `backend/app/backup/`, `backend/tests/test_backup.py`.

## 8. Limits

- The copies are not made automatically. Nobody is reminded except on the security page.
- Not tested with a real Supabase project. Supabase itself makes no automatic copies on the free plan, and its copies on the
  paid plans do not contain the documents ([source](https://supabase.com/docs/guides/platform/backups)).
- The accounts of Supabase Auth are not part of the copy. Before a real event, try once to move them to a second project.
- Very large events were not measured. The demo with 6 documents takes about one second.
