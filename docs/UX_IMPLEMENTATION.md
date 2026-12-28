# Dual Lens — UX Upgrade: Audit, Checklist and Phase Plan

| Item | Value |
|---|---|
| Date | 2026-12-05 |
| Scope | The 20 SaaS UX patterns requested for the existing application (no separate demo) |
| Status | **Phase 1 done.** Phases 2–4 wait for team approval and for decisions D-1 to D-5 |

A pattern counts as done only when it works in the running application and was checked. A visible button alone does not count.

---

## 1. Audit of the existing application (before Phase 1)

**What was already good**

- Skeleton bars, empty states with a next step, status badges with a dot **and** a word (never colour alone), A/B letter marks for the two evaluators.
- Native `<dialog>` for dialogs, a popover menu, tabs with arrow keys, a skip link, reduced-motion support.
- Confirmation dialogs for "Approve rubric" and "Release results". The human decision needs 30 characters of justification and a confirmation box.
- Backend protection: an `Idempotency-Key` on "Start evaluation" (hackathon and single project) and on "Finalize", a rate limiter on evaluation (60/min) and login (10/min per email), role and ownership checks on every endpoint.
- The verification rules of Part 2 are implemented and tested (281 backend tests), including "wrong rubric version" (`RUBRIC_VERSION_MISMATCH` in the output check, `INPUT_MISMATCH` in the engine).

**Problems found**

| # | Problem | Effect |
|---|---|---|
| P-1 | After one failed request, live updates stopped for good | During an evaluation, a short network problem froze the page on "Evaluating…" |
| P-2 | An ended login redirected at once to `/login` | Everything typed on the page (for example a justification) was lost |
| P-3 | An older answer could overwrite a newer one | Typing fast in the user search could show results for an old search text |
| P-4 | A page whose data failed showed only a red line, no retry, no way back | Dead ends, for example for a wrong submission address |
| P-5 | No 404 page and no error page | Unknown addresses showed the framework's default page; a crash showed a blank page |
| P-6 | Menus had `role="menu"` but no arrow keys | Not usable as a menu with the keyboard |
| P-7 | "New hackathon" (`?new=1`) did not open the dialog when the Hackathons page was already open | Link seemed broken |
| P-8 | Several important actions happen with one click | Changing a user's role, removing an uploaded file, closing submissions, starting an evaluation (costs money in real mode), removing a filled-in rubric criterion |
| P-9 | Form errors appear in one box under the form, not at the field | Hard to see which field is wrong |
| P-10 | The user search sends one request per key press | Unneeded load |
| P-11 | The Submissions and Audit lists show a skeleton forever when the first load fails | No recovery |

**Requests that do not fit the current design.** These need a team decision (section 4) before they are built:
- assigning single submissions to reviewers;
- archiving or deleting records;
- autosave to the server;
- new onboarding data.

---

## 2. Checklist of the 20 patterns

Status: **Done** = works and was checked in the browser. **Partly** = some of it exists. **Planned** = phase given. **Decision** = waits for section 4.

| # | Pattern | Status | Where, or what is missing |
|---|---|---|---|
| 1 | Optimistic UI | Planned (Phase 3) | Only for low-risk changes (assign an evaluator, remove an uploaded file), with rollback. Evaluation, verification, finalize and release are **never** shown as done before the server confirms |
| 2 | Skeleton loaders | Partly | Skeleton bars exist. Phase 2: skeletons shaped like tables, cards, the comparison and the review screen |
| 3 | Command palette | **Done** (Phase 1) | `Ctrl/⌘ K` or the search button. Pages and actions of the own role, search in own hackathons, projects and pending reviews. **Not for students** (team decision 2026-12-07): their workspace has two pages and nothing to search |
| 4 | Persistent sidebar | **Done** (Phase 1) | Collapses to icons (button or `[`), remembered in this browser, active page marked, role-specific, drawer on phones |
| 5 | Loading and empty states | Partly | Most lists have them. Done in Phase 1: "no results" in the palette, error states with a next step. Phase 2: lists (P-11) |
| 6 | Autosave | Decision D-3 | Phase 3 |
| 7 | Debouncing | Partly | Phase 1: older answers are ignored (P-3). Phase 2: wait for a pause in typing before searching (P-10) |
| 8 | Throttling | Partly | Idempotency keys and rate limits exist (section 1). Phase 3: rate limit on CSV export, with tests |
| 9 | Smart form validation | Partly | HTML checks and backend checks exist. Phase 3: messages next to each field, checks while typing, input kept on error (P-9) |
| 10 | Bulk actions | Planned (Phase 2) + Decision D-1, D-2 | Possible within today's rules: "Evaluate selected", "Send failed ones to a human", "Export selected". Assigning reviewers and archiving need decisions |
| 11 | Reusable data table | Planned (Phase 2) | Sorting, pages, search, selection, column choice, loading/empty/error, cards on phones |
| 12 | Advanced filtering | Partly | Search, hackathon and status exist. Phase 2: score range, date, review status, filter chips, "Clear all", filters kept in the address. "Assigned reviewer" needs D-1 |
| 13 | Keyboard shortcuts | **Done** (Phase 1), except `Ctrl/⌘ S` | `Ctrl/⌘ K`, `?`, `/`, `[`, `Esc`, arrows and `Enter` in palette and menus, arrows in tabs. `Ctrl/⌘ S` comes with the forms in Phase 3 |
| 14 | Status indicators | Partly | Badges with words exist. Phase 2: one step indicator per project (Submitted → A → B → Verification → Human review → Final) |
| 15 | Onboarding | Planned (Phase 4) + Decision D-4 | Guided checklists for organizer, student and evaluator, built from real records, so they resume by themselves |
| 16 | Referral and affiliate pages | **Not applicable** | Not in the requirements, the HLD or the decisions, and not useful for an evaluation tool run by an institution. No page was added. Possible later as an optional module if the team wants one |
| 17 | Custom 404 page | **Done** (Phase 1) | Branded, explains the problem, way back to the start page or the website |
| 18 | Mobile layouts | Partly | Phase 1 parts checked at 390 and 1024 px. Phase 4: full pass, tables as cards, dialogs |
| 19 | Destructive action protection | Partly + Decision D-2 | Phase 3: confirmations for the one-click actions of P-8. Deleting hackathons, submissions, rubrics or team members does not exist today (D-2) |
| 20 | Graceful error recovery | **Done for the foundation** (Phase 1) | Network, server, timeout, ended login, missing permission, not found, page crash, offline. Field errors: Phase 3. Failed or invalid AI output is already shown as such and never finalized (backend rule, tested) |

---

## 3. Phase plan

| Phase | Content | Backend change? |
|---|---|---|
| **1 (done)** | Application frame: command palette, sidebar, shortcuts, 404, error recovery (patterns 3, 4, 13, 17, 20) | No |
| 2 | Lists: data table, filters, debouncing, shaped skeletons, empty states, step indicator, bulk actions within today's rules (2, 5, 7, 10, 11, 12, 14) | Probably none |
| 3 | Forms and actions: validation, autosave, `Ctrl/⌘ S`, optimistic updates, confirmations, throttling (1, 6, 8, 9, 13, 19) | Yes: CSV export limit; conflict check for rubric drafts (D-3) |
| 4 | Onboarding, mobile pass, all roles and workflows, screenshots, final report (15, 16, 18) | Depends on D-4 |

Each phase ends with tests, updated documents and a request for approval (PROJECT_RULES.md).

---

## 4. Decisions the team must take

| ID | Question | Options | Recommendation |
|---|---|---|---|
| D-1 | Who may decide a human review? Today any evaluator assigned to the **hackathon** may decide any of its pending reviews (OD-14). The request asks to "assign selected submissions to reviewers" and to filter by "assigned reviewer". | (a) Keep per hackathon; the bulk action becomes "assign evaluators to the hackathon". (b) Add an optional reviewer per review: new column, endpoint, permission rule, audit entry, tests. | (a) for the prototype |
| D-2 | Delete and archive. Nothing can be deleted or archived today. The audit log is append-only and finalized results are locked (OD-24). | (a) Nothing new; only protect today's actions. (b) Allow deleting only what never influenced a score: a draft hackathon without submissions, a draft rubric version, a team member before submission. (c) Add an "archived" state for completed hackathons (hidden from lists, all data kept). | (a) now, (b) or (c) later if needed |
| D-3 | Autosave of rubric drafts. Every save to the server writes an audit entry, and nothing stops one browser tab from overwriting a newer save from another. | (a) Autosave in this browser only (restored after a reload or crash), "Save draft" and `Ctrl/⌘ S` save to the server, with a conflict check (the server refuses a save based on an older version). (b) Autosave to the server every few seconds: many audit entries, so the audit design would change. | (a). The conflict check needs a small API addition (an optional header), no database change |
| D-4 | Onboarding data. Profiles have only a name; there is no organization and no reviewer profile. | (a) Checklists that use existing data only. (b) New fields (organization, team description, reviewer expertise): database and API change. | (a) for the prototype |
| D-5 | The requirements say students "register, join/create a team". The prototype has no self-registration (Supabase Auth later); a team leader adds members by email. | (a) Keep; the UX work does not add registration. (b) Add an invite code to join a team. | (a) |

Also: "test both AI integrations" cannot be done with real models until the team provides API keys (A-09). The adapters are tested against fake servers (32 tests). No real AI result will be claimed.

---

## 5. Phase 1 in detail

### What it does (in simple words)

- **Command palette.** Press `Ctrl K` (`⌘ K` on a Mac) or click "Search or jump to…". Type a page, an action or the name of a hackathon, project or team. Arrow keys move, `Enter` opens, `Esc` closes. Each role sees only its own pages and records. The records come from the same endpoints as the pages, so the backend still checks every permission. Students have no search bar and no palette; for them `Ctrl K` does what the browser normally does.
- **Sidebar.** The button at the bottom (or the `[` key) collapses it to icons. The browser remembers the choice. Phones keep the drawer.
- **Shortcuts.** `?` lists them all. Single keys do nothing while you type in a field.
- **404 page.** Unknown addresses show a branded page with a way back.
- **Error recovery.**
  - Every page that cannot load its data says why (offline, server not reachable, too slow, server error, no permission, not found), offers "Try again" only when that can help, and offers a way back.
  - Server errors show the request reference, which is also in the server log.
  - A crash in a page shows an error page with "Try again" instead of a blank screen.
- **Live updates survive network problems.** A failed update is retried after 4, 8, 16 and at most 30 seconds. All pages load again when the connection or the login comes back. Data already on the screen stays visible.
- **Ended login.** A bar and a dialog ask for the password. The page stays open, so typed text is kept. Another account opens its own start page.
- **Offline bar.** Shown while the browser has no network.

### Files

New:
- `frontend/components/`: `CommandPalette.tsx`, `ShortcutsDialog.tsx`, `SessionNotices.tsx`, `ErrorState.tsx`, `NotFound.tsx`, `navigation.ts`
- `frontend/lib/`: `errors.ts`, `keyboard.ts`, `commands.ts`, `errors.test.ts`, `commands.test.ts`
- `frontend/app/`: `not-found.tsx`, `error.tsx`, `global-error.tsx`

Changed:
- `frontend/components/`: `Shell.tsx`, `Dialog.tsx` (new `useModal`), `Menu.tsx`, `ui.tsx` (`Kbd`), `FilterBar.tsx`
- `frontend/lib/`: `api.ts`, `hooks.ts`, `auth.tsx`
- `frontend/app/template.tsx`, `frontend/package.json` (test script)
- Pages, to use the new error state:
  - submissions, reviews, organizer hackathon and student hackathon detail pages;
  - hackathon lists, evaluations, human reviews, reports, rubrics;
  - the dashboard, the rubric section and the evaluation section.

Backend, database and API contract: **unchanged**.

### Bugs fixed

P-1 to P-7 from section 1.

The browser checks also found one more bug, now fixed. Pressing `Ctrl K` right after `Esc` sometimes did not open the palette again: 10 of 25 tries failed. The browser reports a closed dialog a moment late, so React still thought it was open, and `Ctrl K` closed it instead. `useModal` in `Dialog.tsx` now updates the state at once, and ignores a late close report for a dialog that was opened again. All dialogs use it. After the fix, the palette opened again 25 of 25 times, and the shortcuts dialog 25 of 25 times.

### How to try it

Start the backend and the frontend as described in the README, log in as the demo organizer, then:

1. Press `Ctrl K` and type `rural`: the project "Rural Telehealth Connect" appears. Press `Enter`.
2. Press `?` to see all shortcuts, `Esc` to close, `[` to collapse the sidebar.
3. Open <http://localhost:3100/nothing>: the 404 page.
4. Stop the backend and press "Try again" on any page: a clear message. Start it again and press "Try again": the page loads.

### Test results

| Check | Result |
|---|---|
| Backend tests (`pytest`) | 281 passed (backend not changed) |
| Frontend unit tests (`npm test`) | 26 passed (13 earlier + 13 new) |
| Type check (`tsc --noEmit`) | 0 errors |
| Production build (`next build`) | succeeded |
| Browser checks (Edge, all four roles, 1440, 1024 and 390 px) | 39 of 39 passed |

Details and what was not tested: `TEST_RESULTS.md`, section 4. Screenshots 11 to 19 in `docs/screenshots/`.

## Product roadmap decision

The owner accepted the recommended options for OD-28 through OD-40 and D-1 through D-5 for development. The newer account decisions OD-26 and OD-41 through OD-43 govern hosted registration. Keep demo login local. Student code is never executed. No paid runs or production rollout have been performed.

## Design of version 1.1 (2026-12-26)

**Idea.** Rangefinder cameras lay two pictures from two lenses on top of each other. When they meet, the distance is right. Dual Lens does the same with two totals, so the product now shows it everywhere.

| Part | Rule |
|---|---|
| Two lenses (`components/Lenses.tsx`) | The distance is the difference in marks. At exactly 5 marks, the edge of each lens reaches the centre of the other one. Up to there the shared part is filled. An amber dot means a judge: hollow while waiting, filled after the decision. A dashed lens has no usable total. |
| Colours | Evaluator A cobalt, evaluator B orchid, a person amber, the rule ink. These four are used for nothing else. Bars for weights and final scores are neutral. Tokens: `app/globals.css`, light and dark. |
| Frame | Dark like a camera body, with the page as the bright picture inside. |
| Rings (`components/Rings.tsx`) | The pattern of two lenses on top of each other. Only on the login page, the end of the website and certificates. |
| Words | "Judge" for the human evaluator, "hand in" for students, full sentences instead of codes. |

Screenshots: `docs/screenshots/v11-*.jpg`. Screenshots 01 to 19 show the earlier design.
