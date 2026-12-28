# Dual Lens: privacy

This document says what the program does with personal data. The text for students is the page `/privacy`
(`frontend/site/PrivacyNotice.tsx`). **That text is a draft. Somebody who knows Indian data protection law
(the DPDP Act and its rules) has to read it before real students use Dual Lens.**

| Topic | What the program does | Where |
|---|---|---|
| Agreement | Nobody can hand in a project without accepting the current notice. The person, the version and the time are stored each time. | `submission_consents`, `privacy_service.NOTICE_VERSION` |
| New version | A changed `NOTICE_VERSION` makes every later hand-in accept the new text. | `submission_service.submit` |
| AI providers | They receive the text of the documents, the project description and the code that was read. Names and roll numbers of the team, the names of the team and the institution, its GitHub account, e-mail addresses and phone numbers are replaced first. Private keys, API keys, passwords and login tokens are removed. When that fails, nothing is sent and a judge decides. Other names in a document can remain. | `services/redaction.py` |
| Similar projects | The organizer can compare the projects of one hackathon with each other. This happens only on the own server, without AI. Organizers and admins see equal places, with passwords and keys removed. A note about a pair is deleted together with the documents. It is not part of "Download my data". | `app/similarity/`, `similarity_reviews` |
| Judges | They see an anonymous code and the same masked text. | `submissions.submission_out` |
| Own data | Settings, "Download my data": a JSON file with the account, teams, projects, agreements, certificates and invitations. The audit log is not part of it. | `GET /users/me/export` |
| Leaving | Settings, "Delete my account": possible when no own hackathon is still running. Name, e-mail, student details and certificates are removed. The empty row stays, because results and the audit log point to it. | `POST /users/me/delete` |
| Keeping time | Documents, their text, the code and the text that the evaluators received are deleted `RETENTION_DAYS` days after the release. Scores, decisions and the log stay. They can contain short quotes. | `python -m app.retention --apply` |
| Logins | The time of every login and logout, without the address of the computer. The audit log also keeps failed logins, refused access and downloads by organizers, judges and admins, and it is never deleted. | `user_sessions`, `audit_logs` |
| Virus check | Optional, with a ClamAV server. An infected file is refused. When the scanner does not answer, the upload is refused too. | `MALWARE_SCAN=clamav` |

## Before real students

1. Check `INSTITUTION_NAME` (Calibo) and set `PRIVACY_CONTACT`. A hosted server refuses to start without them. Confirm the responsible operator and a monitored privacy address before collecting personal data. Website branding permission is recorded under OD-65.
2. Let a person who knows the law read the notice, also the part about students under 18.
3. Decide the keeping time and run the retention command once a day.

## Limits

- After the evaluation has started, a team cannot take a project back by itself. It has to ask the contact person.
- One person agrees for the whole team. The program cannot check whether everybody was asked.
