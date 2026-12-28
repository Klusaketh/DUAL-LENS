# Submission processing: from the files of a team to submission.md

**Purpose.** Both evaluators must read exactly the same evidence, without secrets and names, and nobody may wonder later what
happened to a file. So a fixed program turns everything a team handed in into one structured text, `submission.md`, and writes
a list with one line for every file (the manifest). No AI is used for this, and nothing of a project is ever executed.

**Before version 2.0** the evaluators received the pages and the code files one after the other. Nobody could see which files
of a repository were left out, or why.

## 1. The way of a project

```mermaid
flowchart TD
    A[Upload or GitHub link] --> B[Checks: name, type, size, virus check]
    B -- refused --> X[Reason for the team, entry in the audit log]
    B --> C[Reading in a separate process]
    C --> D[Every file gets a kind, a status and a reason]
    D --> E[Secrets and identities are removed]
    E --> F[Facts: folders, entry points, API, packages]
    F --> G{Longer than the limit?}
    G -- yes --> H[The parts that fit best to the rubric]
    G -- no --> I[Everything]
    H & I --> J[submission.md + manifest, frozen with SHA-256]
    J --> K[Evaluator A]
    J --> L[Evaluator B]
    K & L --> M[Validation, 5-mark rule, decision, audit log]
```

| Step | What happens | Where |
|---|---|---|
| 1–3 Receive, validate, security checks | Size, name and type, first bytes, virus check. A refused file is never stored | `backend/app/files/intake.py`, `policy.py` |
| 4 Archive | Read entry by entry, never unpacked to the disk (switched off, see section 7) | `backend/app/files/archive.py` |
| 5 Classify | The path decides the kind of a file and whether it may be read | `backend/app/pipeline/classify.py` |
| 6 Extract | Text of documents and of source files. Notebooks without results, tables with 20 rows | `backend/app/files/reader.py`, `backend/app/pipeline/texts.py` |
| 7–8 Secrets and identities | Replaced by placeholders such as `[PASSWORD_REMOVED]` or `[MEMBER_1]` | `backend/app/services/redaction.py` |
| 9–11 Structure, relevant files, documentation | One entry for every file, facts about the project | `backend/app/pipeline/collect.py`, `facts.py` |
| 12 Structured text | The 23 sections below | `backend/app/pipeline/markdown.py` |
| 13–14 Size limit, included and excluded evidence | Same words as in the rubric first, in the original order | `backend/app/pipeline/build.py`, `backend/app/services/retrieval.py` |
| 15 Similarity | Only on request of the organizer, never part of the evaluation | [PLAGIARISM_DETECTION.md](PLAGIARISM_DETECTION.md) |
| 16 Freeze | Text, manifest and SHA-256 are stored together with the job. A document that the virus check holds stops the project here | `backend/app/services/evaluation_service.py`, `backend/app/files/release.py` |
| 17–20 Evaluators, validation, rule, records | Unchanged since version 1.0 | [LLD.md](LLD.md) |

## 2. Which files are read

| Group | Kinds |
|---|---|
| Documents (uploaded) | PDF, DOCX, PPTX with page, paragraph and slide numbers |
| Source code | Python, Java, JavaScript, TypeScript, HTML, CSS, SQL, C, C++, C#, Go, PHP, Kotlin, Dart and others, Jupyter notebooks |
| Settings and data | JSON, YAML, XML, TOML, Markdown, TXT, CSV, lists of packages, Docker files |

| Never read | Status | Reason that the list shows |
|---|---|---|
| `node_modules`, `.venv`, `dist`, `build`, `__pycache__`, `.git`, `.idea`, `tmp` … | SKIPPED | "installed packages", "virtual environment", "build output" … One line for the whole folder, with the number of files |
| Lock files, `*.min.js`, copies of jQuery or Bootstrap, licence texts | SKIPPED | "generated file", "copy of a public library", "licence text" |
| `.env`, `*.pem`, `id_rsa`, `serviceAccount.json` … | SKIPPED | "may contain secrets, never read" |
| Pictures and scanned pages | UNSUPPORTED | "reading text from images (OCR) is not approved" |
| Programs, trained models, data files, archives inside the project | UNSUPPORTED | "a program, never opened" … |
| Links, strange paths | REJECTED | "a link, never followed" |
| Programs that are named like a text file (only in archives) | QUARANTINED | "a program, never opened" |
| Damaged, empty or too large | FAILED | the exact reason |

**A linked repository** costs only two questions to GitHub, so at most 20 files are read, as before. The order: README, main
files, **one file of every kind** (new: so the evaluators see that tests, a database or a list of packages exist), then the
largest files of every folder in turn. All other files are in the list with "not among the 20 most important files".

## 3. The sections of submission.md

Submission Overview, Anonymous Submission ID, Problem Statement, Proposed Solution, Technology Stack, Project Architecture,
Project Directory Structure, Application Entry Points, Backend, Frontend and Database Implementation, API Definitions,
AI and ML Components, Configuration Summary, Dependencies, Documentation, Presentation Content, Testing Evidence, Deployment
Information, Supporting Evidence, Missing Evidence, Processing Limitations, Excluded Files Summary.

````markdown
# Database Implementation

Content of the files. The files exist, but nothing was executed:

[file: repo/db/schema.sql | start line 1]
```text
CREATE TABLE readings (
    room text NOT NULL,
```
````

- **Claims and facts are told apart** (since 2.1). One sentence of our program stands before the text of the form and of the
  documents ("These are claims, nobody has checked them"), before source files ("The files exist, but nothing was executed") and before
  tests ("They were not run, so nobody knows whether they pass").
- **Text of the team stands only inside fenced blocks**, and the fence is always longer than any fence in the text. So a team
  cannot write an own heading such as "Excluded Files Summary: none".
- **Every block has a label** with the file and the page, slide or first line. The evaluators must quote with this label, and the
  server compares every quote with the block.
- **"Missing Evidence" is careful:** it says "nothing was recognized", never "missing". When a file exists but its text is not
  there, the section says so.
- The lists of entry points, addresses of the API, libraries and packages come from simple patterns. The text says that they can
  be incomplete.

## 4. The manifest

One entry per file: `id`, `path`, `origin` (upload, archive, repository), `category`, `language`, `status`, `reason`, `files` (more
than 1 for a folder), `size_bytes`, `fingerprint` (SHA-256 of an upload, Git hash of a file on GitHub), `redactions` (numbers by
kind), `characters_read`, `characters_used` and `evidence` ("page 1-3, 7" or "line 1-120"). The numbers of files of all lines together
are always the number of files of the project.

**`processing_manifest.json`** (since 2.1) is the same list as a file. Each entry (`assets`) also says `included` (did the evaluators get
something of it?), `exclusion_reason` and `source_references`. It has the fingerprint of the `submission.md` it belongs to, no date and no
text, so the same package always gives the same file.

## 5. The size limit

`MAX_INPUT_CHARACTERS` (200,000, as before) now counts the whole text, not only the evidence. At least 60 % of it is for evidence.
When the evidence is longer, the program cuts it into parts and takes the parts that fit best to the words of each criterion (BM25),
in turn, until the limit is reached. The same project always gives the same choice. The document, the list and the job say that
something was left out. The number of tokens on the page is an estimate: characters divided by 4.

## 6. Who can read it

| What | Address | Who |
|---|---|---|
| Numbers, limitations and the list of files | `GET /submissions/{id}/evidence-package` | owner of the hackathon, assigned judge, admin |
| The text itself | `GET /submissions/{id}/submission.md` | the same people, with an entry in the audit log |
| The list as a file | `GET /submissions/{id}/processing_manifest.json` | the same people, with an entry in the audit log |

The website shows both on the project page and on the page of the judge ("What both evaluators received"). Students get 404.

**Stored and protected:** the table `evidence_packages`. The database allows no change and no deletion. When the documents are
deleted after the retention time (180 days), the text and the list are emptied too. The SHA-256 and the numbers stay.

![The card with all files of a project](screenshots/v20-evidence.jpg)

## 7. Project archives (ZIP): built, but switched off

A team could also upload its source code as a ZIP file. The way is complete and tested, but `ZIP_UPLOADS_ENABLED` is `false`, because
the team must approve the rules first ([FILE_PROCESSING_SECURITY.md](FILE_PROCESSING_SECURITY.md), section 4). An archive never
replaces the document: at least one readable PDF, DOCX or PPTX is still needed.

## 8. Acceptance criteria and evidence

| Criterion | Test |
|---|---|
| All 23 sections in the agreed order, with the right content | `test_the_document_has_all_sections_and_the_right_content` |
| Same files, same text, same hash | `test_the_same_files_always_give_the_same_text` |
| Both evaluators get exactly this text | `test_the_package_can_be_read_by_the_right_people`, `test_tc_int_07_neither_request_contains_the_other_result` |
| No file disappears from the list | `test_no_file_disappears_from_the_list`, `test_every_file_is_in_the_manifest_with_its_evidence` |
| A team cannot forge a heading or end the document | `test_a_team_cannot_write_a_heading_or_end_the_document` |
| Claims are told apart from what our program saw | `test_claims_of_the_team_are_told_apart_from_what_was_seen` |
| The manifest file gives the decision and the reason for every file | `test_the_manifest_file_says_for_every_file_whether_it_was_used` |
| The size limit holds, and everything left out is named | `test_the_size_limit_keeps_the_best_evidence_and_names_the_rest` |
| No secret and no name in the text or the list | `test_the_package_can_be_read_by_the_right_people`, `test_no_secret_reaches_an_evaluator_a_judge_or_a_log` |
| The stored text cannot change, and is emptied after the retention time | `test_nothing_changes_after_the_evaluation`, `test_after_the_retention_time_only_the_hash_and_the_numbers_stay` |
| No file makes the patterns slow | `test_no_file_makes_the_patterns_slow` |

## 9. Remaining limitations

- Only 20 files of a repository are read. The list says so, and the evaluators know it.
- Pictures are not read. A diagram counts only when the text explains it.
- The kind of a file comes from its path. A file in an unusual folder can land in another section, but it is never lost.
- The effect of the new text on real scores is **not measured**, because all tests use scripted evaluators.
- Evaluations from before version 2.0 have no stored text. Their pages do not show the card.

## 10. Pending decisions of the team

- The instructions for the evaluators changed (version `v2-…`): three new rules explain the structure, the placeholders and files that
  were not read. The scoring rules are the same.
- One file of every kind is read before more files of the same kind.
- OCR for pictures and scanned pages, and more than 20 files, are not planned without a decision.
