# Access control matrix

**Purpose.** Who may use which endpoint. `backend/tests/test_access_matrix.py` reads the table below, calls every endpoint as
every kind of person and compares the answers. A new endpoint without a line here, or an answer that differs, fails the tests.

**Where it is checked.** Only on the server: the role in `backend/app/security/permissions.py` for every request, and the
object (own team, own hackathon, assigned judge) before anything is read or changed. The website hides pages only for comfort.

| Cell | Meaning |
|---|---|
| yes | Allowed. Lists contain only what the person may see |
| 401 | No valid login |
| 403 | This role may never do this |
| 404 | The object belongs to somebody else. The answer is the same as for an ID that does not exist |

**People.** "Team" is a member of the team, "student" a student of another team, "organizer" the owner of the hackathon,
"judge" an assigned judge. "Other organizer" and "other judge" have nothing to do with this hackathon.

| Endpoint | No login | Team | Student | Organizer | Other organizer | Judge | Other judge | Admin |
|---|---|---|---|---|---|---|---|---|
| `GET /health` | yes | yes | yes | yes | yes | yes | yes | yes |
| `GET /ready` | yes | yes | yes | yes | yes | yes | yes | yes |
| `GET /privacy` | yes | yes | yes | yes | yes | yes | yes | yes |
| `POST /auth/login` | yes | yes | yes | yes | yes | yes | yes | yes |
| `POST /auth/logout` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `GET /reports/certificates/{certificate_id}` | yes | yes | yes | yes | yes | yes | yes | yes |
| `GET /users/me` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `PATCH /users/me` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `GET /users/me/export` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `POST /users/me/delete` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `GET /users` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `PATCH /users/{user_id}/role` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `PATCH /users/{user_id}/status` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `DELETE /users/{user_id}/second-factor` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `POST /workspaces/profile` | 401 | 401 | 401 | 401 | 401 | 401 | 401 | 401 |
| `POST /workspaces/judge-profile` | 401 | 401 | 401 | 401 | 401 | 401 | 401 | 401 |
| `POST /workspaces/requests` | 401 | yes | yes | 403 | 403 | 403 | 403 | 403 |
| `POST /workspaces/requests/{user_id}/{decision}` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `GET /workspaces` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `POST /workspaces` | 401 | 403 | 403 | yes | yes | 403 | 403 | 403 |
| `POST /workspaces/{space_id}/invite` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /workspaces/{space_id}/events/{event_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /workspaces/events/{event_id}/invitations` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `DELETE /workspaces/invitations/{invite_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /workspaces/invitations/{invite_id}/accept` | 401 | 404 | 404 | 404 | 404 | 404 | 404 | 404 |
| `POST /hackathons` | 401 | 403 | 403 | yes | yes | 403 | 403 | 403 |
| `GET /hackathons` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `GET /hackathons/{hackathon_id}` | 401 | yes | yes | yes | 404 | yes | 404 | yes |
| `PATCH /hackathons/{hackathon_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /hackathons/{hackathon_id}/evaluators` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /hackathons/{hackathon_id}/evaluators` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /hackathons/{hackathon_id}/evaluate` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /hackathons/{hackathon_id}/release-results` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /hackathons/{hackathon_id}/teams` | 401 | yes | yes | yes | 404 | 403 | 404 | yes |
| `POST /hackathons/{hackathon_id}/teams` | 401 | yes | yes | 403 | 403 | 403 | 403 | 403 |
| `POST /teams/{team_id}/members` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `DELETE /hackathons/{hackathon_id}/teams/{team_id}/members/{user_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /hackathons/{hackathon_id}/rubrics` | 401 | yes | yes | yes | 404 | yes | 404 | yes |
| `POST /hackathons/{hackathon_id}/rubrics` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /rubrics/{rubric_id}` | 401 | yes | yes | yes | 404 | yes | 404 | yes |
| `PATCH /rubrics/{rubric_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /rubrics/{rubric_id}/approve` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /submissions` | 401 | yes | yes | yes | yes | yes | yes | yes |
| `POST /submissions` | 401 | yes | yes | 403 | 403 | 403 | 403 | 403 |
| `GET /submissions/{submission_id}` | 401 | yes | 404 | yes | 404 | yes | 404 | yes |
| `PATCH /submissions/{submission_id}` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `GET /submissions/{submission_id}/history` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `POST /submissions/{submission_id}/files` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `PATCH /submissions/{submission_id}/files/{file_id}` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `DELETE /submissions/{submission_id}/files/{file_id}` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `GET /submissions/{submission_id}/files/{file_id}/download` | 401 | yes | 404 | yes | 404 | yes | 404 | yes |
| `POST /submissions/{submission_id}/submit` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `POST /submissions/{submission_id}/reopen` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `POST /submissions/{submission_id}/snapshot` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /submissions/{submission_id}/evaluate` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `POST /submissions/{submission_id}/send-to-review` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /submissions/{submission_id}/evidence` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /submissions/{submission_id}/evidence-package` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /submissions/{submission_id}/submission.md` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /submissions/{submission_id}/processing_manifest.json` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /submissions/{submission_id}/evaluations` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /submissions/{submission_id}/verification` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /evaluations/{evaluation_id}` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `GET /reviews/pending` | 401 | 403 | 403 | 403 | 403 | yes | yes | 403 |
| `GET /reviews/{review_id}` | 401 | 404 | 404 | yes | 404 | yes | 404 | yes |
| `POST /reviews/{review_id}/finalize` | 401 | 403 | 403 | 403 | 403 | yes | 404 | 403 |
| `GET /submissions/{submission_id}/appeal` | 401 | yes | 404 | yes | 404 | 404 | 404 | 404 |
| `POST /submissions/{submission_id}/appeal` | 401 | yes | 404 | yes | 404 | 404 | 404 | 404 |
| `POST /reports/submissions/{submission_id}/certificate` | 401 | yes | 404 | 403 | 403 | 403 | 403 | 403 |
| `GET /reports/submissions/{submission_id}` | 401 | yes | 404 | yes | 404 | yes | 404 | yes |
| `GET /reports/hackathons/{hackathon_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `GET /reports/hackathons/{hackathon_id}/export.csv` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `GET /reports/hackathons/{hackathon_id}/metrics` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `GET /reports/hackathons/{hackathon_id}/similarity` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `GET /reports/hackathons/{hackathon_id}/similarity.csv` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `GET /reports/hackathons/{hackathon_id}/similarity/{first_id}/{second_id}` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `PUT /reports/hackathons/{hackathon_id}/similarity/{first_id}/{second_id}/review` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /reports/hackathons/{hackathon_id}/starter-project` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `PUT /reports/hackathons/{hackathon_id}/starter-project` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `DELETE /reports/hackathons/{hackathon_id}/starter-project` | 401 | 403 | 403 | yes | 404 | 403 | 403 | 403 |
| `GET /audit-logs` | 401 | 403 | 403 | yes | 404 | 403 | 403 | yes |
| `GET /audit-logs/verify` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `GET /studies/events/{event_id}` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `PUT /studies/events/{event_id}` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `POST /studies/prices` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `GET /studies/submissions/{submission_id}` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `POST /studies/submissions/{submission_id}` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |
| `POST /studies/reviews/{review_id}` | 401 | 403 | 403 | 403 | 403 | yes | 404 | 403 |
| `GET /security/overview` | 401 | 403 | 403 | 403 | 403 | 403 | 403 | yes |

## Rules that a table cannot show

- **Public on purpose:** the health check, the privacy notice, the demo login (switched off on a hosted server) and the
  certificate check. A certificate shows only the name, the event, the organization and the date, and only to somebody who
  has its random link.
- **The two profile endpoints** work only on a hosted server, with a confirmed e-mail address that has no account yet. The role
  is always student, or judge when there is an open invitation. Nobody can choose a role.
- **An invitation** can be accepted only with the e-mail address it was sent to.
- **Students see results only after the release.** Before it their report gives 404.
- **Judges see no names.** Texts and file names are cleaned, links are hidden, and a download gives the cleaned text. They cannot
  decide in a hackathon in which they are a member of a team.
- **Judges of other organizers** do not appear in the list of an organizer. A new judge joins by invitation.
- **Roles and blocked accounts:** only an admin changes them, never for the own account, and a role only when the person has no
  part in a running hackathon. Both count from the next request on.
- **Admins read, but do not decide:** they cannot start an evaluation, finish a review or release results.
- **Every refusal of a role or of a foreign object** is written into the audit log with the request ID.

## Limits

- The matrix covers the API. The rights inside the database are in `DATABASE_DESIGN.md` and `backend/tests/test_database_roles.py`.
- Settings in Supabase, Render, Vercel and GitHub are not part of these tests.
- Open team decisions: maximum team size, whether a student must agree before joining a team, and a second login factor.
