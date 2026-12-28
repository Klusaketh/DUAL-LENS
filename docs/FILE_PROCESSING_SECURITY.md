# File processing security

**Purpose.** Documents come from people we do not know, and the libraries that open them are large. A bad file must not stop the
server, read a secret, run a program or fill the disk.

**Before version 2.0** the API itself opened every document. A document that made the library hang or crash would have stopped
all other people too.

## 1. The way of an upload

```mermaid
flowchart LR
    U[Upload] --> S{At most 15 MB?}
    S --> N{Name, browser type and first bytes fit?}
    N --> V{Virus check, if switched on}
    V --> R[Reading in a separate process]
    R --> D[(Private storage and database)]
    S & N & V & R -- no --> X[Refused: nothing is stored, one audit entry with the reason]
```

The cheap checks come first. A file that fails one step never reaches the next one.

**Several uploads at once** (2.1): the last check of the limit locks the project for a moment, so files that arrive together are counted
one after the other.

| Step | Rule | File |
|---|---|---|
| Request | JSON up to 1 MB, an upload up to the file limit + 1 MB, 30 or 180 seconds to arrive | `backend/app/security/request_limits.py` |
| Size | 15 MB (OD-18), read only up to this limit | `backend/app/files/intake.py` |
| Kind | PDF, DOCX, PPTX. The name, a clearly different type of the browser, or wrong first bytes refuse the file. An unknown type name is fine, because every office program has its own | `backend/app/files/policy.py` |
| Virus check | ClamAV when `MALWARE_SCAN=clamav`. No answer of the scanner means: refused | `backend/app/services/malware_scanner.py` |
| Inside | Macros, a wrong kind of office file, a password, more than 1,000 pages or 3,000,000 characters refuse the file or leave it without text | `backend/app/files/reader.py` |
| Storage | A generated name in a private place, written completely or not at all | `backend/app/services/file_storage.py` |
| Later | A file that was uploaded while the virus check was off is **held** when it is switched on: it is checked before its evaluation and before somebody opens it. Something found: no evaluator gets the project, nobody can open the file, a judge decides (`FILE_HELD`). No answer: nothing starts, try again | `backend/app/files/release.py` |
| Download | The fingerprint (SHA-256) is checked again, and the browser saves the file instead of opening it | `backend/app/api/v1/submissions.py` |

## 2. The separate reading process

| Protection | How |
|---|---|
| No secrets | It gets the file through a pipe and only harmless names of the environment: no key, no database address |
| Time | 30 seconds, then the process is stopped |
| Memory | 512 MB (Linux and macOS) |
| No side effects | No new file (size limit 0), and a second lock that refuses network, other programs and any change of a file |
| Only two at once | Others wait up to 20 seconds, then the answer is "try again" |
| A crash stays there | The API answers with a clear message and goes on |

On Windows only the time limit, the empty environment and the second lock work, because Windows has no such memory limit for
Python. The hosted server runs on Linux.

**This is no perfect sandbox.** Somebody who finds a serious error in the PDF library could still use the rights of the system
user inside this process. A container without network would be the next step.

## 3. Archives: the rules for every ZIP container

DOCX and PPTX are ZIP archives too, so these rules protect today's uploads as well.

| Danger | Rule |
|---|---|
| Archive bomb | Limits for the number of entries, for one entry, for everything together and for the ratio. The size in the list is never trusted: reading stops at the limit |
| The endless archive (many entries with the same bytes) | Refused |
| Paths that leave the folder (`../`, `/etc`, `C:\`) | The whole archive is refused |
| Links, the same path twice | The entry is rejected |
| Programs with a harmless name | Quarantined and never opened |
| Password, damaged archive | Refused |
| Archive inside the archive | Never opened |

Nothing is ever unpacked to the disk. **Every entry gets a status and a reason**, see [SUBMISSION_PROCESSING.md](SUBMISSION_PROCESSING.md).

## 4. Project archives (ZIP upload): proposal for the team

`ZIP_UPLOADS_ENABLED=false`. Everything below is built and tested, but nobody can use it until the team says yes.

| Question | Proposal |
|---|---|
| Size | 15 MB like every other file, one of the 5 files of a project |
| Inside | At most 5,000 entries, 2 MB each, 60 MB together, 16 folders deep |
| What is read | The kinds of [SUBMISSION_PROCESSING.md](SUBMISSION_PROCESSING.md), section 2. At most 3,000,000 characters |
| What is never read | Installed packages, programs, pictures, trained models, files with secrets, archives |
| Unsafe archive | Refused completely. It never reaches the evaluation |
| Document | At least one readable PDF, DOCX or PPTX is still needed |
| Virus check | Switch on ClamAV first |

**To approve it:** the team confirms this table, runs one test with the real virus scanner, and then sets `ZIP_UPLOADS_ENABLED=true`. The website
offers ZIP by itself after that.

## 5. Deleting

- A file that a team removes from its draft is really deleted, together with its text. Its row and the audit entry stay.
- After the retention time the documents, their text, the copy of the repository, the content of archives and the text of the
  evaluators are deleted (`python -m app.retention --apply`).
- The database refuses to bring a removed file back.

## 6. Acceptance criteria and evidence

| Criterion | Test |
|---|---|
| Wrong kinds are refused | `test_refused_names_and_types` |
| The reading process knows no secret and can only read | `test_the_reading_process_knows_no_secret`, `test_the_reading_process_can_only_read` |
| A slow or large document is stopped, and the API goes on | `test_a_document_that_needs_too_much_time_or_memory_is_refused`, `test_the_api_answers_while_a_slow_document_is_read` |
| Unsafe archives are refused as a whole | `test_one_unsafe_path_refuses_the_whole_archive`, `test_archive_bombs_are_refused` |
| Archives are refused until they are approved | `test_archives_are_refused_until_the_team_approves_them` |
| A refused, broken off or failed upload leaves nothing | `test_a_refused_upload_leaves_only_an_audit_entry`, `test_an_upload_that_breaks_off_leaves_nothing`, `test_a_full_disk_leaves_no_row_and_no_file` |
| A removed file is really deleted | `test_a_removed_file_is_really_deleted`, `test_a_removed_archive_leaves_no_text` |
| A changed document is never handed out | `test_a_changed_or_missing_document_is_never_handed_out` |
| The limit of 5 files also holds for uploads at the same moment | `test_files_that_arrive_at_the_same_moment_respect_the_limit` |
| No document without a required virus check reaches an evaluator or a person | `test_an_old_file_is_checked_before_its_evaluation`, `test_without_an_answer_of_the_scanner_no_evaluation_starts`, `test_a_held_file_reaches_no_evaluator_and_nobody_can_open_it` |

## 7. Remaining limitations

- **The virus check was tested only with a fake scanner.** That proves what the program does with an answer, not that a virus is found. Before a
  real event, one test with ClamAV and the harmless EICAR file is needed.
- The result of a later check is not stored, so a held file is checked again each time.
- `pillow`, a part of the PowerPoint library, has a known problem without a fix (`CVE-2026-137940`). It would need a prepared picture, and the
  program never opens pictures. [RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md) follows it.
- Text in pictures is not read.

## 8. Pending decisions of the team

ZIP uploads (section 4), refusing documents with macros, the limits of 1,000 pages and 3,000,000 characters, 30 seconds and 512 MB for the
reading process, what happens to a project with a held file (OD-91), and the licence of the PDF library (PyMuPDF, AGPL).
