# Dual Lens — Assumptions and Open Decisions (Phase 0)

| Item | Value |
|---|---|
| Project | Dual Lens |
| Team | Deep Spark (6 members — see README.md) |
| Document version | 0.4 |
| Date | 2026-12-05 |
| Status | **OD-01 to OD-25: approved for the prototype (2026-12-05). OD-26, OD-27 and OD-41 to OD-43: decided (2026-12-05). OD-28 to OD-40: recommendations accepted (raised by the master prompt audit, 2026-12-05)** |

This document records (1) what we found when we inspected the repository, (2) the assumptions we are working with, and (3) the design decisions. Each decision has a recommendation. All recommendations are approved for the prototype.

---

## 1. Repository inspection (Phase 0)

| Check | Result |
|---|---|
| Existing repository in the working folder? | **No.** The working folder was not a Git repository and contained no project files. |
| Existing code, framework or database files? | None found. |
| What was created | A new `dual-lens/` folder with the suggested structure (Part 20 of the spec), empty folders marked with `.gitkeep`, and the Phase 1 documents in `docs/`. |
| Existing work deleted or overwritten? | No. |

**Action for the team:** if you already have a GitHub repository for Dual Lens, share it. These files will then be merged into it instead of starting a new one.

---

## 2. Inputs used

1. The *Dual Lens — Complete Project Specification, HLD, LLD and MVP Development Instructions* (the "spec").
2. The hackathon problem statement *Hackathon Submission Evaluation Tool* (5-mark threshold, dual LLM, human review, audit).
3. Two architecture images from the team:
   - A tech stack table: Next.js + Tailwind, FastAPI, Supabase PostgreSQL / Auth / Storage, OpenAI, Anthropic Claude, **Redis + Celery**, Vercel + Render.
   - A Supabase diagram: Next.js → FastAPI → Supabase (PostgreSQL, Auth, Storage, **Realtime**).

Where the images and the spec disagree, the difference is listed as an open decision (OD-01, OD-02). It is not resolved silently.

---

## 3. Assumptions

| ID | Assumption | Why it matters |
|---|---|---|
| A-01 | The rubric total is always **100 marks**, so the 5-mark threshold is applied on a 0–100 scale. | The problem statement says the threshold is "measured on a common scoring scale". If an organizer makes a rubric with another total, the backend will reject it in the MVP (see FR-RUB-04). |
| A-02 | Submissions are evaluated from **extracted text only** (PDF, DOCX, PPTX). Images, video, code execution and repository analysis are not used in the MVP. | AI evaluators cannot judge things they cannot see. This is a known limitation of the scores. |
| A-03 | The GitHub and demo URLs are **stored and shown to humans**, but are not fetched or analysed by the AI in the MVP. | Prevents unsafe fetching and keeps the MVP in scope (spec Part 16). |
| A-04 | Evaluator A = **OpenAI API**, Evaluator B = **Anthropic Claude API** (fixed by the spec). | Two providers reduce the chance of identical mistakes. They do **not** guarantee unbiased or correct scores. |
| A-05 | Each provider is called with its official structured-output mechanism and the lowest available randomness (temperature 0 where supported). | Makes results easier to validate and more repeatable. Repeatability is still not guaranteed. |
| A-06 | Each student belongs to at most **one team per hackathon**, and each team makes **one submission per hackathon**. | Keeps the data model and permissions simple. |
| A-07 | The MVP is used by a single institution at a time with a modest number of submissions (tens to a few hundred). | Justifies not adding Redis/Celery and large-scale infrastructure on day one (spec Part 9, "Background processing"). |
| A-08 | All times are stored in UTC (`timestamptz`) and shown in the user's local time zone (IST for our team). | Avoids deadline confusion. |
| A-09 | The team has (or will create) API keys for OpenAI and Anthropic and a Supabase project. No keys are created or invented by us. | Required for Phase 4 and beyond. |
| A-10 | Human scores are the final authority for submissions that go to manual review. AI scores are decision support. | Spec Part 2.3 and Part 8. |

---

## 4. Design decisions

Status key: **Approved for prototype** = on 2026-12-05 the recommendation was approved for the prototype. The team can still change it before the production version.

### 4.1 Conflicts between the team images and the spec

| ID | Decision | Options | Recommendation | Reason | Status |
|---|---|---|---|---|---|
| OD-01 | Background job processing | (a) FastAPI `BackgroundTasks` + an `evaluation_jobs` table in PostgreSQL. (b) Redis + Celery from day one (shown in the tech-stack image). | **(a) for the MVP**, with code written so Celery can be added later. | Spec Part 9 says "Do not add infrastructure that the MVP does not need" and lists Redis/Celery as a future enhancement (Part 16). The job table keeps job state safe even if the server restarts. | **Approved for prototype** |
| OD-02 | Live evaluation status on the frontend | (a) Frontend polls the status API every few seconds. (b) Supabase Realtime (shown in the Supabase image). | **(a) polling for the MVP.** | Realtime would need the frontend to subscribe to database tables directly, which needs extra Row Level Security work and can leak data if a policy is wrong. Polling goes through our backend permission checks. Realtime can be added later. | **Approved for prototype** |

### 4.2 Data and backend foundation

| ID | Decision | Options | Recommendation | Status |
|---|---|---|---|---|
| OD-03 | How the database schema is migrated | (a) Plain SQL files in `supabase/migrations/` as the single source of truth; SQLAlchemy only reads/writes data. (b) SQLAlchemy models + Alembic migrations. | **(a).** RLS policies, triggers and `auth.users` links are Supabase-specific SQL; Alembic handles these poorly. Using one migration tool avoids two sources of truth. *(The spec mentions Alembic "where SQLAlchemy is used", so this needs explicit approval.)* | **Approved for prototype** |
| OD-14 | Role model | (a) One global role per user (student / organizer / evaluator / admin) + evaluators assigned to specific hackathons. (b) Different roles per hackathon. | **(a)** for the MVP. | **Approved for prototype** |
| OD-22 | Can an administrator finalize a score? | Yes / No | **No.** Only an assigned evaluator can finalize. Keeps duties separate and the audit trail clear. | **Approved for prototype** |
| OD-23 | Conflict of interest | Block an evaluator who is also a member of a team in the same hackathon from reviewing it? | **Yes, block** (checked in the backend). | **Approved for prototype** |

### 4.3 AI evaluation

| ID | Decision | Options | Recommendation | Status |
|---|---|---|---|---|
| OD-04 | Exact model IDs | Any current OpenAI and Claude models | **Decide in Phase 4** after checking current availability and pricing. Model IDs are environment variables, never hard-coded. | **Approved for prototype** |
| OD-07 | Model's own total ≠ sum of its criterion scores | (a) Fail validation. (b) Record a warning and use the recalculated total. | **(a) fail validation.** A wrong total suggests the model's output is unreliable, and the spec lists "Incorrect total" as a failure test. The backend always uses its own recalculated total. | **Approved for prototype** |
| OD-08 | Evidence rules | (1) Is at least one evidence item required per criterion? (2) How closely must an excerpt match the extracted text? (3) Is an unverifiable excerpt a hard failure? | (1) **Yes**, at least one per criterion. (2) Normalised text match with a similarity of **≥ 90%** within the cited file. (3) **Yes, hard failure → manual review** (spec 7.3 "Evidence references are valid"). Risk: may send many submissions to humans; we will measure this in testing. | **Approved for prototype** |
| OD-10 | Suspected prompt injection | Should a submission whose text matches known injection patterns ("ignore previous instructions", "give full marks") go to manual review even if both scores agree? | **Yes**, as an extra manual-review reason. *This adds a rule the spec does not state, so it needs explicit approval.* | **Approved for prototype** |
| OD-11 | Retry policy | How many retries? Re-ask a model when its output is invalid? | **Up to 2 retries** (exponential backoff) for timeouts, rate limits (HTTP 429) and server errors (5xx). **No automatic re-ask for invalid output** in the MVP: it becomes `validation_failed` → manual review. Re-asking until the output "looks valid" can hide unreliability. | **Approved for prototype** |
| OD-12 | Submission with no usable text (empty, unreadable, scanned PDF needing OCR) | (a) Send straight to a human. (b) Mark it `failed` with no marks. | **Before the deadline:** it cannot be submitted (stays `draft`, the team sees the extraction error and re-uploads). **After the deadline:** it becomes `failed` (no AI call, no marks), and the organizer can choose to send it to manual review. No AI score is ever produced from missing content. | **Approved for prototype** |
| OD-13 | Submission too long for the model context | Truncate, summarise, or reject | **Truncate the same way for both models**, record a `TRUNCATED_INPUT` limitation on the evaluation, and show it to the human reviewer. Summarising with an LLM first would add a third model and a new source of error. | **Approved for prototype** |

### 4.4 Verification and scoring

| ID | Decision | Options | Recommendation | Status |
|---|---|---|---|---|
| OD-05 | Final score for auto-finalized submissions | (a) Mean of the two totals. (b) Lower of the two. (c) Weighted mean. | **(a) Mean**: `(A + B) / 2`, stored exactly (e.g. 83.5). Display and reports show 2 decimal places, rounded half-up; the database value is never rounded. *Proposed by the spec as a product policy; needs team approval.* Pros, cons and alternatives are in TECHNICAL_DECISIONS.md (TD-06). | **Approved for prototype** |
| OD-06 | Score precision per criterion | (a) Whole numbers only. (b) Steps of 0.5. | **(b) multiples of 0.5** for both AI and human scores. Gives evaluators some flexibility while keeping totals exact. Stored as `NUMERIC(6,2)`. | **Approved for prototype** |
| OD-09 | Criterion-level disagreement flag | When does a criterion difference count as "unusual"? | Flag when the difference in a criterion is **more than 25% of that criterion's maximum** (e.g. > 5 of 20). **Visibility only**: it does not change the 5-mark rule (spec 7.4). | **Approved for prototype** |
| OD-24 | Correcting a finalized result | Allow edits? | **No edits in the MVP.** A finalized result is locked. A future "amendment" feature would add a new record and keep the old one. | **Approved for prototype** |
| OD-25 | Human reviewer input | (a) A score for every criterion; final = their sum. (b) Only a total score. | **(a)**. The spec says criterion scores "where required by the approved rubric"; requiring them always keeps reports consistent and lets us compare humans with each AI per criterion. | **Approved for prototype** |

### 4.5 Workflow and product

| ID | Decision | Options | Recommendation | Status |
|---|---|---|---|---|
| OD-15 | Who starts the evaluation | (a) The organizer clicks "Start evaluation" after the deadline. (b) It starts automatically on submission. | **(a)**: easier to control costs and to make sure the rubric is final. | **Approved for prototype** |
| OD-16 | What students see after results are released | Final score only; or + criterion scores; or + AI feedback | **Final score, final criterion scores, and strengths / recommendations**, only after the organizer clicks "Release results". Raw model outputs, prompts, evidence-check details and reviewer justifications stay internal. | **Approved for prototype** |
| OD-17 | Resubmission | Allow until the deadline? | **Yes**, until the deadline and only while the submission has not started evaluation. | **Approved for prototype** |
| OD-18 | Upload limits | Size and count | **15 MB per file, at most 5 files per submission**, PDF / DOCX / PPTX only. | **Approved for prototype** |
| OD-19 | Malware scanning | Add ClamAV in the MVP? | **Not in the MVP.** Files are never executed and are stored privately; this is recorded as a known risk. | **Approved for prototype** |
| OD-20 | GitHub / demo URLs | Fetch for AI or store only | **Store only** (see A-03). | Approved for prototype, **replaced by OD-28** |
| OD-21 | Personal data sent to AI providers | What leaves our system | Send only the problem statement, rubric, project title/description and extracted document text. **Do not send** member names, emails or student IDs from our database. Names written *inside* uploaded documents cannot be reliably removed; this is a documented limitation. | **Approved for prototype** |

### 4.6 Decisions raised by the master prompt (2026-12-05)

The *Complete Product Implementation Master Prompt* asks for features that change approved decisions or a rule in `PROJECT_RULES.md`. They are **open**: nothing is built on them until the team answers. Background and the phase plan: `AUDIT_AND_IMPLEMENTATION_PLAN.md`.

| ID | Decision | Options | Recommendation | Needed before | Status |
|---|---|---|---|---|---|
| OD-26 | Registration, password reset and sessions | (a) Supabase Auth: sign-up, e-mail confirmation, password-reset e-mails, refresh tokens; the backend checks Supabase tokens (TD-13). Needs a Supabase project. (b) Add our own registration and reset tokens to the prototype login. This work is thrown away when Supabase comes. | **(a).** Anyone can register, but **only as a student**. Organizer, judge and admin roles are given by an admin, as today. | Phase 2 | **Decided 2026-12-05: (a).** Public registration creates students only; admin is never self-assignable. The team changed the role part of the recommendation: organizers and judges get their roles as described in OD-41 and OD-42. |
| OD-27 | When to move from SQLite to PostgreSQL (Supabase) | (a) In Phase 2, before new tables: SQL migrations for the current tables, PostgreSQL triggers and RLS, the whole test suite run on PostgreSQL. (b) Keep SQLite until Phase 9 and write all migrations at the end. | **(a).** Phases 3–7 add about 8 tables; with (b) each table is written twice and triggers and RLS are tested only at the very end. No PostgreSQL is installed locally, so tests need a Supabase project or a local PostgreSQL installation. | Phase 2 | **Decided 2026-12-05: (a).** |
| OD-28 | Read GitHub repositories and check demo links (changes OD-20 and A-03) | (a) Keep "store only". (b) Read **public** repositories through the GitHub REST API at one fixed commit: file list and text files with allowed extensions, with size and count limits; no cloning, no execution. Demo and repository links get one reachability check (HTTP status) with SSRF protection: https only, public IP addresses only, every redirect checked, short timeout. (c) (b) plus a headless browser that opens the demo. | **(b).** (c) runs student JavaScript in our infrastructure and still does not prove that features work. A link that answers is reported as "reachable", never as "working". Repository content is untrusted data, like documents (rule 10). | Phase 3 | **Recommended option accepted** |
| OD-29 | Which text the models receive (RAG) (changes OD-13) | (a) Everything up to the size limit; the rest is cut (today). (b) Always only the chunks selected per criterion. (c) Everything when it fits; above the limit, chunks selected per criterion instead of cutting the end. Selection method: (i) keyword search (BM25): no extra provider, same result every time; (ii) embeddings: one more paid provider receives student text, needs pgvector; (iii) both. | **(c) with (i).** Add (ii) only if measurements show keyword search misses evidence. In every option, selection runs once, **before** the package is frozen, and both models get the same chunks (rule 1). Risk of (b): a model cannot score what it never saw. | Phase 3 | **Recommended option accepted** |
| OD-30 | Blind evaluation (changes OD-21) | Text sent to the AI: (a) as today; (b) names, e-mails and student IDs of team members and the team name are found in the extracted text and replaced with placeholders such as `[MEMBER_1]` and `[TEAM]`, plus institution names from a list the organizer enters per hackathon. Judges see: (1) team names; (2) only an anonymous code such as `DL-07`, while organizers and admins can open the identity. | **(b) and (2).** Only names we know can be replaced; other names written in slides stay (documented limit). Quotes are checked against the redacted text, so evidence checks still work. | Phase 3 | **Recommended option accepted** |
| OD-31 | A criterion without evidence (changes OD-08 part 1 and prompt rule 5) | (a) Today: the model quotes the closest text; no quote makes the evaluation invalid, so a human decides. (b) The model may mark a criterion `insufficient_evidence` and describe what is missing; the score must then be 0 and the evaluation stays valid. (c) Like (b), but `insufficient_evidence` from either model sends the submission to a human. | **(c).** No score without support, and "missing or incomplete → human" stays true. Risk: more human reviews; measured in Phase 4. | Phase 4 | **Recommended option accepted** |
| OD-32 | Finding feature claims in slides and documents | (a) A separate AI step (one configurable provider) lists the claims before evaluation. It never sees scores, and its output is checked like evaluator output: every claim must quote the document. (b) No AI: slide headings and bullet points are matched against a keyword list. | **(a)**, shown in the UI as "AI-extracted". Matching claims to code is deterministic search in the repository snapshot. Each claim shows: claimed, code evidence found, demo observed by a judge, status, "human confirmation required". Claims never change scores. | Phase 5 | **Recommended option accepted** |
| OD-33 | Do red flags change the verification decision? | (a) Display only. (b) A short fixed list forces human review, like OD-10: repository link given but unreachable or private; a claim contradicted by the code. All other flags (no demo link, missing presentation, similarity) are display only. (c) Every red flag forces human review. | **(b).** (c) would send almost every submission to a human; (a) allows auto-finalization when the code could not be checked at all. A red flag is never an accusation. | Phase 5 | **Recommended option accepted** |
| OD-34 | Third AI model (§16) | (a) Not built. (b) Advisory only: when A and B differ by more than 5 (or a criterion is flagged), a third provider evaluates the same frozen package independently. The judge sees it as a third opinion. It never finalizes and never changes the decision. (c) The third model breaks the tie and can finalize automatically. | **(b)**, if the team accepts the extra cost. (c) makes the third model the final authority, which the master prompt forbids. The provider must be a third company; the team chooses it. *Team note 2026-12-05: Groq and Google Gemini are the candidates, to be compared in Phase 7. Evaluator A stays OpenAI and Evaluator B stays Anthropic Claude; neither candidate is integrated before Phase 7.* | Phase 7 | **Recommended option accepted** |
| OD-35 | Running student code (§21). **Conflicts with `PROJECT_RULES.md` rule 10: "Uploaded code is never executed."** | (a) Keep rule 10; do not build. (b) Change rule 10 and build later as a separate sandbox service: isolated VMs, no network, no secrets, CPU, memory and time limits, never on the application server, opt-in per hackathon, results for display only. | **(a)** for this project. A safe sandbox is a project of its own, and a failed build often means a missing dependency, not a bad project. If the team chooses (b), rule 10 in `PROJECT_RULES.md` must be changed first. | Phase 7 | **Recommended option accepted** |
| OD-36 | Cost estimates and model choice (extends OD-04) | Prices: (a) an admin-maintained price table (per model, per million input and output tokens, with a "valid from" date), every cost labelled "estimate"; (b) prices written in the code. Model choice: (1) environment variables only (today); (2) an admin picks the model IDs per hackathon from an allowed list; the choice is locked when evaluation starts and stored on every evaluation. | **(a) and (2).** Locking stops two submissions of one hackathon from being scored by different models. API keys stay in backend environment variables (rule 9). We never claim a cheaper model is as accurate without human reference data. | Phase 6–7 | **Recommended option accepted** |
| OD-37 | Similarity checking (§17) | Method: text similarity (TF-IDF) for descriptions and documents, token fingerprints for code. Scope: (a) the same hackathon; (b) also past hackathons. Who sees it: organizers and admins, or also judges. | **(a), organizers and admins only.** Reports are labelled "for investigation, not proof". Common boilerplate (framework starter files, licence texts) is excluded. | Phase 7 | **Recommended option accepted** |
| OD-38 | Consistency testing (§20) | Repeated paid evaluations of the same package: who may start them, how many repeats, which budget. | **Admin only**; the estimated cost is shown before starting; at most 5 repeats per submission; results are stored apart and never change official records. | Phase 7 | **Recommended option accepted** |
| OD-39 | Bias monitoring (§24) | What is compared, and across which groups | Compare AI scores with human scores (manual-review results are the reference data) per model, criterion and hackathon. **No demographic or other sensitive data is collected.** Groups only from non-sensitive facts we already have (submission length, file types, track). We never claim bias is removed. | Phase 7 | **Recommended option accepted** |
| OD-40 | Student feedback (§22) (changes OD-16) | (a) As today: strengths and recommendations from valid AI evaluations after release. (b) Built by code from verified data only: final criterion scores, strengths, weaknesses and recommendations of valid evaluations, missing-evidence notes (OD-31), and optional feedback written by the judge. No new AI call. (c) A new AI call writes the feedback. | **(b).** (c) adds new, unchecked text after the result is final. Reviewer justifications and raw model outputs stay internal, as in OD-16. | Phase 6 | **Recommended option accepted** |

### 4.7 Decisions for registration and roles (2026-12-05)

Raised by the team's request for a complete registration and login system (Phase 2). Answered by the team on 2026-12-05.

| ID | Decision | Options | Answer | Needed before | Status |
|---|---|---|---|---|---|
| OD-41 | How someone becomes an organizer | (a) Admin invitation only. (b) Request at sign-up, then admin approval. (c) Both. | **(b).** The sign-up form offers "request organizer access". The account is a **student** account until an admin approves the request; the role then changes to organizer. Approval and refusal are audited. | Phase 2 | **Decided 2026-12-05** |
| OD-42 | Who invites judges (`evaluator` role, see I-01) | (a) Admins, and organizers for their own hackathons only. (b) Admins only. | **(a).** An admin can invite a judge to any hackathon. An organizer can invite judges only to hackathons they own, and the new judge is assigned there automatically. An organizer can never grant any other role. | Phase 2 | **Decided 2026-12-05** |
| OD-43 | Profile fields at student sign-up | Full name, e-mail and password always; optional extras | **Student / roll number, institution, department and year of study** are required for students. The roll number is unique within one institution. | Phase 2 | **Decided 2026-12-05** |

**Phase 2 details (approved by the team, 2026-12-05):**

- An organizer request needs full name, institution and a short reason, but no roll number, department or year (organizers are usually staff). Until an admin approves, the account is a student account.
- An organizer can invite only an e-mail that has no account yet, or one that already belongs to a judge (then the judge is just assigned). An e-mail that belongs to a student, organizer or admin is refused; only an admin can change an existing account's role.
- The first admin is created with a command run on the server (for example `python -m app.create_admin <email>`), never through the website. The command makes an existing, confirmed account an admin and writes an audit entry.
- The 9 demo accounts are created again in Supabase Auth as confirmed accounts, **each with its own random password**, printed once by the seed command and never stored in code. The old shared demo password is not used in Supabase, because there is only one Supabase project and real students use it too. One command deletes all demo accounts before real use. All current data is seeded demo data, so it is seeded again into PostgreSQL instead of being copied.

### 4.8 Choices of version 1.1: **please confirm** (2026-12-26)

The program already works like the column "Built". OD-60 and the institution in OD-64 were decided by the team lead on 2026-12-26. Everything else is not final until the team agrees. The numbers OD-44 to OD-57 are used in a separate draft that is not in this repository.

| ID | Question | Built | Other options |
|---|---|---|---|
| OD-58 | Colour of evaluator B | Orchid `#B03A9B`. Violet `#7765B8` was too close to the blue of evaluator A (12.3, needed 15) | Keep violet and always add a letter |
| OD-59 | Who agrees to the privacy notice? | The person who hands in, for the whole team, every time | Every member in the own account |
| OD-60 | How long are documents kept? | **Decided: 180 days** after the release. They are deleted when the retention command runs | – |
| OD-61 | When can an account be deleted? | After the release of all own hackathons. The row stays without name and e-mail | At any time, with a team that then has a nameless member |
| OD-62 | May an invited student account become a judge? | Yes, if it belongs to no team (follows OD-42) | Only new accounts |
| OD-63 | Virus check | Optional, off by default | Required on a public server |
| OD-64 | Text of the privacy notice | A draft. **Decided:** the institution is Calibo | **Needed before real students:** a contact address, and a check by somebody who knows the law |
| OD-65 | Where is the Calibo logo shown? | Public website, presentation, login page and workspace. Certificates remain unbranded. | Website branding approved by the Academy, confirmed by the team lead on 2026-12-28. |

### 4.9 Choices of version 1.2: **please confirm** (2026-12-27)

| ID | Question | Built | Other options |
|---|---|---|---|
| OD-66 | What do the evaluators not see? (extends OD-30) | Secrets, every e-mail address and phone number, single name parts from 4 letters, and the GitHub account of the team | Only the names and addresses of the team, as before |
| OD-67 | Which judges does an organizer see? | Only judges who were assigned or invited by this organizer before. Everybody else joins by invitation | All judges of the platform, as before |
| OD-68 | When can an admin change a role? | Not while the person takes part in a hackathon whose results are not released | At any time, as before |
| OD-69 | What does a team leader read when somebody cannot be added? | One answer for every reason, so nobody can find out who has an account | The exact reason, as before |
| OD-70 | How long does a demo login last? | 8 hours, as before. Logging out now ends it on the server | **Recommended:** 60 minutes (`ACCESS_TOKEN_MINUTES=60`) |
| OD-71 | Second login factor on a public server | **Built in version 2.0, switched off** (`SECOND_FACTOR_ROLES` is empty) | **Recommended:** required for admins and organizers, advised for judges, free for students |

### 4.10 Choices of version 2.0: **please confirm** (2026-12-27)

Everything here is built. "Switched off" means that nobody can use it before the team says yes.

| ID | Question | Built | Other options |
|---|---|---|---|
| OD-72 | ZIP files with source code | **Switched off** (`ZIP_UPLOADS_ENABLED=false`). The rules are in `FILE_PROCESSING_SECURITY.md`, section 4 | Allow it with these rules, or never |
| OD-73 | Documents with macros | Refused, with an explanation | Accept them and ignore the macros |
| OD-74 | Very long documents | At most 1,000 pages or slides and 3,000,000 characters | Other numbers |
| OD-75 | Limits of the reading process | 30 seconds and 512 MB for one document, two at the same time | Other numbers, for example on a larger server |
| OD-76 | Limits for requests | JSON 1 MB, 300 requests per minute and person, 40 uploads per hour, 30 comparisons per minute | Other numbers |
| OD-77 | A removed file | Really deleted at once. Only its name, size and fingerprint stay | Keep it until the retention time, as before |
| OD-78 | A provider answers with another model than the configured one | Counts as an error, a judge decides (`MODEL_MISMATCH`) | Accept it and only write it down |
| OD-79 | An evaluation that hangs | Stopped after about 11 minutes, a judge decides | A longer time |
| OD-80 | Instructions for the evaluators | Version 2: one structured text, and three new rules (structure, placeholders, files that were not read). The scoring rules did not change | Keep version 1 |
| OD-81 | Which 20 files of a repository are read? | README, main files, **one of every kind**, then the largest of each folder | Without "one of every kind", as before |
| OD-82 | Size limit of the evidence | 200,000 characters for the whole text, at least 60 % for evidence | 200,000 only for the evidence, as before |
| OD-83 | Who can download `submission.md`? | Owner, assigned judge, admin | Also the team, after the release |
| OD-84 | An instruction hidden in the name of a file | A judge decides, like for an instruction in a document | Ignore names |
| OD-85 | Similarity: levels | High from 80 % same words, 40 % word for word or 50 % code. Medium from 50 %, 10 % and 20 % | Other numbers after the first event |
| OD-86 | Does a high similarity need a judge? | **No.** It is only shown to the organizer and admins | A judge must look at it. **This would change the approved rules** |
| OD-87 | Compare with other hackathons, GitHub or the internet? | No, only inside one hackathon | Each one needs an own approval |
| OD-88 | Notes about similar projects | Only the owner writes them. They are deleted together with the documents | Keep them longer |
| OD-89 | Automatic pull requests for new package versions (Dependabot) | Once a week, small changes together in one pull request. A person decides about each one | Once a month, or switch it off |
| OD-90 | Privacy notice | New sentences about the comparison and about notes. Teams accept the new version | Other words after the check by somebody who knows the law |

### 4.11 Choices of version 2.1: **please confirm** (2026-12-28)

OD-92 to OD-95 are proposals. Nothing of them runs or deletes anything before the team decides.

| ID | Question | Built | Other options |
|---|---|---|---|
| OD-91 | A document that was never checked for viruses, while the check is switched on | It is checked before its evaluation and before somebody opens it. **Something found:** a judge decides, and nobody can open the document. **No answer:** the evaluation does not start | The project gets no marks, or the team may hand in again |
| OD-92 | Who gets a message when something is broken? | Nobody. `python -m app.alerts` is ready for a scheduler, but no scheduler runs it | **Proposal:** every 10 minutes during an event, and a mail to two named people |
| OD-93 | When does the security page warn? | 20 failed logins in a day, an evaluation that waits for 15 minutes, an evaluator with 3 failed and no valid answer in 7 days, a tested copy older than 7 days, a deletion run older than 2 days, less than 500 MB of free space | Other numbers after the first event |
| OD-94 | How much storage may the platform use? | 5 files of 15 MB for each project, so at most 75 MB. Nobody counts a whole hackathon | **Proposal:** plan 75 MB for each team (60 teams: 4.5 GB), and look at the storage service once a week during an event |
| OD-95 | How long do we keep the times of old logins? | Forever, without the address of the computer | **Proposal:** 180 days, like the documents. The audit log stays |

---
## 5. What happens next

1. The prototype uses all 25 recommendations (see `PROTOTYPE_NOTES.md` for what is simplified).
2. Before the production version, the team confirms or changes each decision.
3. Changed decisions are recorded here and in `TECHNICAL_DECISIONS.md`.
4. OD-26 to OD-40 are answered phase by phase: each must be answered before the phase named in its row starts. Answers are recorded here and as new TD entries in `TECHNICAL_DECISIONS.md`.

## 6. Pending input from the team

- Answers to sections 4.8, 4.9 and 4.10.
- Exact OpenAI and Claude model IDs for real mode (OD-04: the IDs are settings, none is hard-coded).
- For Phase 2 (OD-26, OD-27 and OD-41 to OD-43 are answered):
  - A Supabase project. The team puts its URL, keys and database connection string into `backend/.env` and `frontend/.env.local` themselves; keys are never pasted into a chat or committed.
  - A custom SMTP e-mail provider set up in that Supabase project. Without it, Supabase sends e-mails only to members of the project's own team, at most 2 per hour, so a real new student would never receive the confirmation e-mail.

## Product roadmap decision

The owner accepted the recommended options for OD-28 through OD-40 and D-1 through D-5 for development. The newer account decisions OD-26 and OD-41 through OD-43 govern hosted registration. Keep demo login local. Student code is never executed. No paid runs or production rollout have been performed.
