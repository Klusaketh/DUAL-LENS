# Security test plan

**Purpose.** Shows for every required defensive test which automatic test covers it, and what must be true before a release.
`backend/tests/test_test_plan.py` reads this file: every test that is named here must exist, and no case may be without a test.

**Rules.** All tests use invented accounts, a new empty database for each test, scripted evaluators or fake providers, and
harmless files. No test calls a paid service, a production system or a real account. "PostgreSQL" means that the test runs
only with `TEST_DATABASE_URL`. All other tests run on SQLite and on PostgreSQL.

```mermaid
flowchart LR
    A[Change] --> B[Backend tests on SQLite]
    A --> C[Backend tests on PostgreSQL 17]
    A --> D[Website: types, unit tests, build]
    D --> E[Browser tests with the complete program]
    A --> F[Known problems in packages]
    B & C & E & F --> G{All green?}
    G -- yes --> H[A person reviews the pull request]
    G -- no --> A
```

## 1. Authentication

| Case | Tests |
|---|---|
| Missing authentication | `test_every_endpoint_except_the_public_ones_needs_a_login`, `test_the_api_answers_as_the_matrix_says` |
| Expired test tokens | `test_forged_and_expired_tokens_are_refused`, `test_a_remembered_token_never_outlives_its_own_time` |
| Invalid test sessions | `test_forged_and_expired_tokens_are_refused`, `test_an_expired_login_is_normal_and_an_invented_one_is_recorded` |
| Logged-out sessions | `test_a_copied_token_is_useless_after_the_logout`, `test_hosted_logout_also_stops_a_refreshed_token`, Browser: "a copied login is useless after the logout" |
| Unauthorized privileged actions | `test_the_api_answers_as_the_matrix_says`, `test_role_matrix`, Browser: "a student reaches no page and no data of the admins" |
| Login rate-limit behaviour | `test_login_hides_which_emails_exist_and_is_limited`, `test_one_computer_cannot_try_many_accounts` |
| Second login step (optional) | `test_a_password_alone_opens_nothing_for_these_roles`, `test_it_is_switched_off_until_the_team_decides` |

## 2. Authorization

| Case | Tests |
|---|---|
| Student opens a private submission of another team | `test_tc_sec_01_student_cannot_reach_another_teams_submission` |
| Student opens unreleased results | `test_tc_sec_07_students_see_nothing_before_the_release` |
| Organizer opens a hackathon of somebody else | `test_organizers_see_only_their_own_hackathons` |
| Judge opens a review without being assigned | `test_tc_sec_03_evaluator_must_be_assigned` |
| Unauthorized role assignment | `test_nobody_can_choose_a_role`, `test_team_members_and_organizers_cannot_become_judges_by_invitation` |
| Conflict of interest | `test_team_members_cannot_judge_their_own_hackathon` |
| Unauthorized file downloads | `test_the_api_answers_as_the_matrix_says`, `test_uploads_use_generated_names_outside_any_public_folder` |
| A refused request changes no record and no file | `test_refused_requests_change_nothing` |
| Limits of the public certificate check | `test_a_certificate_shows_only_public_facts`, `test_the_public_certificate_check_is_limited_by_address` |

## 3. Database

| Case | Tests |
|---|---|
| Second final result is refused | `test_only_one_review_and_one_result_exist_per_submission`, `test_tc_int_06_two_simultaneous_decisions` |
| Final score cannot change | `test_tc_sec_04_the_database_refuses_to_change_results`, `test_final_result_is_exact_written_once_and_never_changed` (PostgreSQL) |
| Approved rubric cannot change | `test_tc_sec_04_the_database_refuses_to_change_results`, `test_approved_rubric_and_its_criteria_cannot_change` (PostgreSQL) |
| Audit entry cannot be updated | `test_tc_sec_04_the_database_refuses_to_change_results`, `test_tampering_with_the_log_is_found` |
| Audit entry cannot be deleted | `test_audit_log_is_append_only` (PostgreSQL), `test_removing_the_newest_entries_is_found_with_a_checkpoint` |
| A failed transaction leaves nothing | `test_tc_int_08_database_error_while_finalizing_rolls_back`, `test_database_error_while_a_human_finalizes_changes_nothing`, `test_no_release_without_its_audit_entry` |
| Access policies of the database | `test_every_table_has_row_level_security` (PostgreSQL), `test_every_table_gives_exactly_the_agreed_rights` (PostgreSQL) |

## 4. File processing

| Case | Tests |
|---|---|
| Unsupported file types | `test_refused_names_and_types` |
| Wrong file signatures | `test_refused_names_and_types`, `test_tc_sec_05_program_renamed_to_pdf_is_rejected` |
| Empty files | `test_refused_names_and_types`, `test_documents_without_text_are_reported_as_empty` |
| Damaged documents | `test_damaged_files_are_refused` |
| Size limits | `test_tc_sec_06_large_files_are_rejected`, `test_a_long_body_without_a_length_is_refused_while_it_arrives` |
| Limit of files with several uploads at once | `test_files_that_arrive_at_the_same_moment_respect_the_limit`, `test_no_file_slips_into_a_project_that_was_handed_in_meanwhile` |
| Required virus check: missing, no answer, something found | `test_an_old_file_is_checked_before_its_evaluation`, `test_without_an_answer_of_the_scanner_no_evaluation_starts`, `test_a_held_file_reaches_no_evaluator_and_nobody_can_open_it` |
| Unsafe archive entries | `test_every_entry_has_a_status_and_a_reason`, `test_paths_that_leave_the_project_are_refused` |
| Limits while reading | `test_the_limits_for_the_whole_archive`, `test_a_document_that_needs_too_much_time_or_memory_is_refused`, `test_the_api_answers_while_a_slow_document_is_read` |
| Temporary files are removed | `test_a_refused_upload_leaves_only_an_audit_entry`, `test_an_upload_that_breaks_off_leaves_nothing` |
| Invented secrets are removed | `test_secrets_are_found`, `test_no_secret_reaches_an_evaluator_a_judge_or_a_log` |
| Submitted content is never executed | `test_the_reading_process_can_only_read`, `test_the_reading_process_knows_no_secret` |

## 5. Evaluation

| Case | Tests |
|---|---|
| Independent inputs | `test_tc_int_07_neither_request_contains_the_other_result` |
| Same frozen evidence, same hash | `test_tc_int_07_neither_request_contains_the_other_result`, `test_package_cannot_be_changed_and_its_hash_shows_every_difference` |
| Invalid structured answers | `test_tc_val_01_not_json_or_wrong_structure` |
| Missing rubric criteria | `test_tc_val_02_missing_criterion` |
| Scores above the maximum | `test_tc_val_05_score_out_of_range` |
| Missing evidence | `test_tc_val_09_criterion_without_evidence`, `test_tc_val_10_invented_quote` |
| Provider does not answer in time | `test_tc_int_03_provider_timeout_goes_to_a_human`, `test_timeouts_and_lost_connections_are_retried` |
| Duplicate criteria | `test_tc_val_03_duplicate_criterion` |
| Suspicious instructions | `test_prompt_injection_always_goes_to_a_human` |
| Wrong totals | `test_tc_val_07_wrong_total` |
| Way to a judge | `test_tc_int_02_disagreement_is_decided_by_a_human`, `test_the_seven_mandatory_cases_with_the_real_adapters` |
| An answer has a total, but it is incomplete, wrong or from another model | `test_a_total_in_the_answer_is_not_enough` |
| Answer of another model | `test_the_answer_must_come_from_the_configured_model`, `test_an_answer_of_another_model_goes_to_a_judge` |

## 6. The seven mandatory cases

`test_the_seven_mandatory_cases_with_the_real_adapters` runs them through the whole program, with the real SDKs and fake
servers. `test_the_approved_rule_through_the_whole_program` repeats the pairs of totals with the scripted evaluators, and adds
79.5 and 85. `test_a_total_in_the_answer_is_not_enough` shows that a number alone never makes a result.

| Evaluator A | Evaluator B | Difference | Expected |
|---|---|---|---|
| 80 | 85 | 5 | automatic, 82.5 |
| 85 | 80 | 5 | automatic, 82.5 |
| 78 | 85 | 7 | a judge |
| 79.5 | 85 | 5.5 | a judge (added in 2.1) |
| 90 | 90 | 0 | automatic, 90 |
| valid | failed | – | a judge |
| invalid | valid | – | a judge |
| incomplete | incomplete | – | a judge |

## 7. Operation

| Case | Tests |
|---|---|
| Database outage | `test_a_request_during_a_database_outage_gets_a_clean_503`, `test_not_ready_without_database_or_storage` |
| Storage outage or full disk | `test_a_full_disk_leaves_no_row_and_no_file`, `test_an_outage_of_the_hosted_storage_is_a_clear_answer` |
| Worker stops, hangs or is replaced | `test_a_new_worker_waits_for_the_old_one_and_takes_over` (PostgreSQL), `test_what_the_signs_of_life_mean`, `test_server_restart_during_the_ai_calls` |
| One broken evaluation | `test_one_broken_job_does_not_stop_the_others`, `test_a_job_that_takes_too_long_goes_to_a_judge` |
| Duplicate evaluation requests | `test_tc_int_05_duplicate_start_creates_one_job`, `test_two_simultaneous_starts_create_one_job` |
| The same evaluation is delivered twice | `test_a_job_that_is_delivered_twice_runs_once`, `test_two_workers_cannot_run_the_same_job` |
| Alerts, with a sink inside the test | `test_every_finding_of_the_page_is_passed_on`, `test_a_failed_sink_hides_no_other_alert`, `test_without_the_database_the_alert_says_so`, `test_the_command_fails_only_when_something_is_broken` |
| No test reaches another computer | `test_no_test_can_reach_another_computer`, and the same lock around every other test |
| Audit log cannot be written | `test_no_release_without_its_audit_entry`, `test_no_download_without_an_audit_entry` |
| Backup and restore | `test_a_restored_server_goes_on_where_the_copy_was_made`, `test_a_changed_or_incomplete_copy_is_refused` |
| No personal data in logs and overview | `test_the_id_in_an_error_message_finds_the_log_line`, `test_the_log_shows_no_link_of_a_certificate_and_no_text_of_a_visitor`, `test_the_page_names_no_person_and_no_content`, `test_the_server_log_has_no_secrets_even_after_a_crash` |
| Foreign scripts in the website | Browser: "a foreign script does not run, and nothing is sent to another server", Browser: "all pages work with the Content Security Policy" |

## 8. Evidence and similar projects

| Case | Tests |
|---|---|
| Every file is accounted for, also when it cannot be read | `test_no_file_disappears_from_the_list`, `test_every_file_is_in_the_manifest_with_its_evidence`, `test_other_files_get_a_reason` |
| Both evaluators get the same text, and it never changes | `test_the_same_files_always_give_the_same_text`, `test_a_package_is_written_only_together_with_its_job` |
| A team cannot write its own headings into the text | `test_a_team_cannot_write_a_heading_or_end_the_document` |
| Claims of the team are told apart from what was seen | `test_claims_of_the_team_are_told_apart_from_what_was_seen` |
| The manifest file names every file, the decision and the reason | `test_the_manifest_file_says_for_every_file_whether_it_was_used`, `test_a_file_that_was_read_but_did_not_fit_has_its_reason_in_the_manifest` |
| An instruction in the name of a file | `test_an_instruction_in_a_file_name_goes_to_a_judge` |
| Too much evidence is shortened openly | `test_the_size_limit_keeps_the_best_evidence_and_names_the_rest`, `test_a_very_large_repository_is_marked_as_incomplete` |
| Only the right people read the text | `test_the_package_can_be_read_by_the_right_people`, Browser: "a hackathon from the evaluation to the certificate" |
| Deleted after the retention time | `test_after_the_retention_time_only_the_hash_and_the_numbers_stay`, `test_notes_are_deleted_together_with_the_documents` |
| ZIP files stay refused until they are approved, and unsafe ones are refused as a whole | `test_archives_are_refused_until_the_team_approves_them`, `test_one_unsafe_path_refuses_the_whole_archive` |
| A copy is found, independent work is not | `test_copies_are_found_and_independent_code_is_not`, `test_the_report_puts_the_copy_first_and_names_its_limits` |
| What everybody has does not count | `test_text_of_the_organizer_common_text_and_tool_files_do_not_count`, `test_the_starter_project_does_not_count` |
| What could not be compared is unknown, not 0 % | `test_what_could_not_be_compared_is_unknown_and_not_zero` |
| A similarity changes no score and no decision | `test_a_note_about_a_pair_is_kept_and_changes_nothing_else` |
| Only projects of the same hackathon | `test_only_handed_in_projects_of_the_same_hackathon_are_compared` |
| No secret in the comparison | `test_the_side_by_side_view_shows_the_places_and_no_secret`, `test_everything_is_compared_without_secrets` |
| A prepared file cannot block the server | `test_no_file_makes_the_patterns_slow`, `test_no_file_makes_the_reader_slow`, `test_the_borders_of_the_comparison` |

## 9. How to run everything

| What | Command |
|---|---|
| Backend, SQLite | `cd backend`, `python -m pip install -r requirements.txt`, `python -m pytest -q` |
| Backend, PostgreSQL | the same with `TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/postgres`. Only a server on this computer is accepted |
| Website | `cd frontend`, `npm ci`, `npm run typecheck`, `npm test`, `npm run build` |
| Browser | once: `npx playwright install chromium`. Then `npm run build`, `npm run test:browser`. Ports 8000 and 3100 must be free |
| Known problems in packages | `python -m pip install pip-audit`, `python -m pip_audit -r requirements.txt --require-hashes --disable-pip`, `npm audit` |

GitHub runs the same steps for every push and every Monday (`.github/workflows/checks.yml`).

## 10. Before a release

| Condition | How it is checked |
|---|---|
| No known critical or high security problem is open | Security review (private) |
| Authentication and authorization tests pass | Sections 1 and 2 |
| Database integrity tests pass | Section 3, on PostgreSQL |
| The seven mandatory cases pass | Section 6 |
| File, confidentiality and audit tests pass | Sections 3, 4, 7 and 8 |
| Types, unit tests and build of the website pass | Section 9 |
| All backend tests pass on both databases | Section 9. A skipped test counts as skipped, not as passed |
| Manual checks are written down | `TEST_RESULTS.md`, only what was really done |
| Open points of the deployment are listed | `RISKS_AND_LIMITATIONS.md` |

**Remaining limitations.** The tests show what the program does with fake services. They do not replace a test with a real
Supabase project, a real virus scanner and the real models. They are no penetration test by an independent person.
