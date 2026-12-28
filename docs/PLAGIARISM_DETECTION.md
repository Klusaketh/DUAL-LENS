# Similar projects: the similarity check

**Purpose.** An organizer wants to know whether two teams of a hackathon handed in the same work. The check compares all projects
of one hackathon with each other and shows the places that are equal. **A person** looks at them, talks to the teams and decides.

> A high number is a reason to look, never a proof. The check never changes a score, a status or a decision, and it never blocks
> a team. No AI is used, and no text leaves the server.

**Before version 2.0** there were two versions: one in `main` (ten pairs, two numbers, no places) and one in the branch
`upgrade/ai-insights` (levels, equal passages, words of the problem statement ignored). This version joins the good parts of both and
adds what was missing: places on both sides, code with other names, the starter project, coverage, limits and a note.

## 1. What is compared

```mermaid
flowchart LR
    P[All handed-in projects of one hackathon] --> T[Documents, slides, README]
    P --> C[Source code]
    P --> F[Files]
    T --> T1[Same words]
    T --> T2[Word for word]
    C --> C1[Same code]
    C --> C2[Same structure, other names]
    F --> F1[Equal byte by byte]
    N[Starter project, common parts, tools] -. not counted .-> T2 & C1 & C2 & F1
    T1 & T2 & C1 & C2 & F1 --> R[Level: low, medium, high]
    R --> O[The organizer looks at both sides and writes a note]
```

| Comparison | How | What the number means |
|---|---|---|
| **Same words** | TF-IDF and cosine. A word counts more when few projects use it. Words of the problem statement, the rubric and the README of the starter project do not count | Texts about the same topic reach 10 to 40 % without any copying |
| **Word for word** | Runs of at least 8 words that stand in both texts | The part of the shorter text that is also in the other one |
| **Same code** | Every run of 20 tokens gets a number, a fixed rule keeps some of them (winnowing). Comments, imports, spaces, numbers and texts in quotes do not count | The part of the code of one project that is also in the other one. 35 equal tokens in a row are always found |
| **Same structure** | The same with runs of 40 tokens and all names replaced by one sign. Very simple code (lists of data, rows of HTML) is left out | Finds copies in which only the names were changed. 59 tokens in a row are always found |
| **Equal files** | SHA-256 of uploads, Git hash of files on GitHub, also of pictures and files that are not read | Exactly the same content |

The higher one of the two code comparisons counts. Documents, slides (PPTX or marked as presentation) and README are compared
separately, each only with the same kind.

- **Only cleaned text is compared (2.1).** Passwords and keys are removed from every file first, also from the starter project.
- **Unknown is not zero (2.1).** When one of the two projects has nothing of a kind, the page and the CSV file say "not compared". 0 % means
  that both sides were compared and nothing was equal. A pair with nothing at all to compare is no "low" pair: the page counts it separately.

## 2. What does not count

| Left out | Why |
|---|---|
| **The starter project:** the organizer gives its public GitHub link, the server reads it once and keeps the copy. Its code, its files, and the words and passages of its README do not count | All teams were allowed to use it |
| Passages, code and files that are in at least three projects **and** in more than half of them | A form of the college or a common template. The page shows how much was left out |
| The problem statement and the rubric | Every team repeats them |
| Installed packages, generated files, copies of public libraries, licences | They say nothing about the team |
| Files that a tool writes (`vite.config.js`, `manage.py`, `favicon.ico`, the README of Create React App, Vite, Next.js, Angular or Flutter) | The same in every project with this tool |

## 3. Levels

| Level | Documents, slides, README | Code |
|---|---|---|
| High | same words from 80 %, or word for word from 40 % (at least 37 words) | from 50 % |
| Medium | same words from 50 %, or word for word from 10 % (at least 22 words) | from 20 %, or at least 40 equal numbers (about 30 lines or more) |
| Low | everything below | everything below |

An equal uploaded document is always "high". The levels only sort the list.

**How the numbers for code were chosen.** Real student projects were not available, so 106 open source packages were compared with
each other (67 in Python, 39 in JavaScript, at most 20 files each). Of 2,952 pairs, 2,946 were "low". The other six are really
related: two pairs of copies with small changes, one package that contains a copy of the other, two pairs from the same project, and two
clients made by the same generator. Then every longer name in 76 packages was changed: 75 of the 76 copies were still found.
**This is no promise of accuracy.** Student projects are shorter and use the same tutorials more often.

## 4. The pages

- **Similar projects** (`/reports/similarity/{hackathon}`, from the tab "Insights" or from "Reports"): the pairs that are worth a look, on
  request all others, what was compared, what was left out, the starter project and the limits. CSV export.
- **Side by side:** the equal passages with file and page, the equal code with file and lines, equal files, and the note.
  Passwords and keys are hidden.

| Who | May |
|---|---|
| Organizer of the hackathon | read everything, set the starter project, write notes |
| Admin | read everything |
| Judges, students, other organizers | nothing. Judges decide without this information |

**The note** has a status (not looked at, no concern, follow up) and a text. The audit log stores who changed the status and when, but not the
text. Opening a side-by-side view and every export are recorded too.

![Similar projects of the demo hackathon](screenshots/v20-similar.jpg)

![Two projects side by side, with the note of the organizer](screenshots/v20-pair.jpg)

## 5. Implementation

| File | Task |
|---|---|
| `backend/app/similarity/fingerprints.py` | Numbers for runs, winnowing, longest equal runs |
| `backend/app/similarity/code.py`, `words.py` | Source code as tokens, documents as words |
| `backend/app/similarity/projects.py`, `event.py` | What is compared of each project, what is common |
| `backend/app/similarity/report.py`, `pair.py` | Overview, levels, CSV; two projects side by side |
| `backend/app/similarity/records.py` | Starter project and notes, with audit entries |
| `frontend/similarity/` | The two pages. The two lenses move together as the similarity grows |
| Tables `starter_projects`, `similarity_reviews` | Migration `20261227220000_evidence_and_similarity.sql` |

**Speed.** Only on request, one comparison at a time. Measured on a laptop-class server with about 200 KB of code per project, which is
much more than usual: 40 projects 5 seconds, 180 projects 22 seconds, without more than 350 MB of memory. Version 2.0 needed 5 and 14
seconds on the same computer, because it did not clean the texts first. More than 200 projects are refused.

## 6. Acceptance criteria and evidence

| Criterion | Test |
|---|---|
| Copies are found, also with other names. Independent code with the same framework is not | `test_copies_are_found_and_independent_code_is_not` |
| A long enough equal run is always found | `test_a_long_enough_equal_run_is_always_found` |
| The overview names coverage and limits and gives the same answer every time | `test_the_report_puts_the_copy_first_and_names_its_limits` |
| Both places are right, and no secret is shown | `test_the_side_by_side_view_shows_the_places_and_no_secret` |
| Common text, text of the organizer and files of a tool do not count | `test_text_of_the_organizer_common_text_and_tool_files_do_not_count` |
| The starter project does not count, also its README with a password in it | `test_the_starter_project_does_not_count`, `test_everything_is_compared_without_secrets` |
| Unknown is not the same as 0 % | `test_what_could_not_be_compared_is_unknown_and_not_zero`, `similarity.test.ts` |
| A note changes no project, no evaluation and no result | `test_a_note_about_a_pair_is_kept_and_changes_nothing_else` |
| Only handed-in projects of the same hackathon are compared | `test_only_handed_in_projects_of_the_same_hackathon_are_compared` |
| Only the right people can use it | `test_the_api_answers_as_the_matrix_says` |

## 7. Remaining limitations

- **It is no plagiarism check against the internet.** Nothing outside of this hackathon is compared.
- Only the files that were read are compared: at most 20 of a repository. The page shows the numbers.
- Text that was written again in other words, translated text and pictures are not recognized.
- A short script without loops and conditions looks alike in every project. With other names, a copy of it can stay unnoticed.
- Teams with the same tutorial can reach a high level without any wrongdoing. The demo contains such a pair on purpose.
- At most 30,000 words and 60,000 tokens of code are compared for each project. The page says when a project is longer.

## 8. Pending decisions of the team

| Question | Today |
|---|---|
| Should a high level send a project to a judge? | **No.** The rules for a judge are unchanged |
| Compare with older hackathons, public repositories or other documents? | No. Every one of these needs an own approval and a sentence in the privacy notice |
| Who talks to the teams, and what happens then? | Not part of the program. The organizers need a written rule |
| May students see that their projects are compared? | The privacy notice says it since version 2.0 (please confirm the text) |
