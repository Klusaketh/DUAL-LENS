// Texts for the security page. The server sends short codes (backend/app/services/security_overview.py).

import { label } from "./format.ts";
import type { EventCount, TestedBackup } from "@/types/api";

interface FindingText {
  title: string;
  /** What the admin can do about it. */
  advice: string;
}

const FINDINGS: Record<string, FindingText> = {
  database_unreachable: { title: "The database does not answer", advice: "Nobody can work at the moment. Look at the status page of the database service." },
  database_outdated: { title: "The database is older than the program", advice: "Run the migrations, see docs/DEPLOYMENT.md, step 7." },
  storage_unreachable: { title: "The file storage does not answer", advice: "Uploads and downloads fail. On a laptop, check whether the folder can be written." },
  storage_public: { title: "The file storage is public", advice: "Every document can be opened without a login. Switch off “Public bucket” for the bucket submissions now." },
  storage_almost_full: { title: "The disk is almost full", advice: "Less than 500 MB are free. Uploads will fail soon." },
  worker_never_started: { title: "The evaluation worker has never started", advice: "Evaluations wait until it runs. Start python -m app.worker." },
  worker_silent: { title: "The evaluation worker gives no sign of life", advice: "It has probably stopped. Look at its log and start it again. Waiting evaluations are not lost." },
  worker_hanging: { title: "The evaluation worker hangs", advice: "One evaluation takes far too long. Start the worker again, then a judge gets this project." },
  worker_stopped: { title: "The evaluation worker was stopped", advice: "Evaluations wait until somebody starts it again." },
  job_waits_too_long: { title: "An evaluation has been waiting for more than 15 minutes", advice: "Check the evaluation worker below." },
  job_hangs: { title: "An evaluation could not be finished", advice: "Start the server or the worker again. Nothing was decided, and a judge gets this project then." },
  evaluator_a_fails: { title: "Evaluator A gives no answers", advice: "All answers of the last 7 days failed. Check the key, the model name and the status page of the provider." },
  evaluator_b_fails: { title: "Evaluator B gives no answers", advice: "All answers of the last 7 days failed. Check the key, the model name and the status page of the provider." },
  server_errors: { title: "The server had unexpected errors", advice: "Search the server log for lines with ERROR. Every line has the request ID." },
  many_failed_logins: { title: "Many failed logins today", advice: "Somebody may be trying passwords. The limits are active. Block an account if its owner did not do it." },
  dangerous_uploads: { title: "Dangerous files were uploaded", advice: "They were refused and not stored. The audit log shows the project. Talk to the team before you assume bad intent." },
  security_reviews_waiting: { title: "Projects wait for a judge for a security reason", advice: "They contain instructions for the evaluators, a secret that could not be removed, or a document that the virus check holds." },
  no_backup: { title: "There is no tested backup", advice: "Make one before the first real event, see docs/BACKUP_AND_RECOVERY.md." },
  backup_too_old: { title: "The last tested backup is older than 7 days", advice: "Make a new one, see docs/BACKUP_AND_RECOVERY.md." },
  virus_check_off: { title: "Uploads are not checked for viruses", advice: "Documents are still read in a closed process. Set MALWARE_SCAN=clamav to add the check." },
  second_factor_off: { title: "Admins and organizers log in with a password only", advice: "The team decides about the second login step, see docs/DEPLOYMENT.md, step 2.5." },
  deletion_not_running: { title: "Old documents are not being deleted", advice: "python -m app.retention --apply must run once a day." },
};

export function findingText(code: string): FindingText {
  return FINDINGS[code] ?? { title: label(code), advice: "" };
}

/** Number and note of one tile. A hosted login checks passwords itself, so we must not show 0 for something we cannot see. */
export function eventText(event: EventCount | undefined, known: boolean): { value: string | number; note: string } {
  if (!known) return { value: "Unknown", note: "only in the log of Supabase" };
  return { value: event?.last_day ?? 0, note: `last 24 hours, ${event?.last_week ?? 0} in 7 days` };
}

/** What the last tested copy contained, and how long a restore took. */
export function backupText({ documents, missing_documents: missing, test_seconds: seconds }: TestedBackup): string {
  const parts = [
    documents === null ? "" : `${documents} ${documents === 1 ? "document" : "documents"}`,
    missing === null ? "missing documents unknown" : missing ? `${missing} missing` : "none missing",
    seconds === null ? "duration unknown" : `restored in ${seconds < 90 ? `${seconds} s` : `${Math.round(seconds / 60)} min`}`,
  ];
  return parts.filter(Boolean).join(", ");
}

const REASONS: Record<string, string> = {
  UNSUPPORTED_TYPE: "Not a PDF, DOCX or PPTX file",
  TYPE_MISMATCH: "Content does not fit the file name",
  EMPTY_FILE: "Empty file",
  FILE_TOO_LARGE: "Larger than allowed",
  CORRUPT_FILE: "Damaged file",
  ENCRYPTED: "Protected with a password",
  MACROS: "Contains macros",
  TOO_LONG: "Too many pages",
  TOO_COMPLEX: "Took too long or needed too much memory",
  MALWARE: "Found by the virus check",
  UNSAFE_CONTENT: "Tried something forbidden while it was read",
  UNSAFE_PATH: "Path that leaves the project",
  ARCHIVE_TOO_LARGE: "Too large when unpacked",
  ARCHIVE_BOMB: "Built to grow without end",
  TOO_DEEP: "Too many folders inside each other",
  SERVICE_UNAVAILABLE: "Virus check or server busy",
};

export const uploadReason = (code: string): string => REASONS[code] ?? label(code);

const WORKER: Record<string, { status: string; text: string }> = {
  ready: { status: "valid", text: "Ready" },
  busy: { status: "running", text: "Evaluating" },
  hanging: { status: "failed", text: "Hangs" },
  silent: { status: "failed", text: "No sign of life" },
  stopped: { status: "failed", text: "Stopped" },
  never_started: { status: "failed", text: "Never started" },
};

export const workerText = (state: string) => WORKER[state] ?? { status: "pending", text: label(state) };
