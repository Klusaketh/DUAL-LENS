// Shapes of the backend API (see docs/API_SPECIFICATION.md).
// Scores are strings such as "82.50", so JavaScript never rounds them.

export type Role = "student" | "organizer" | "evaluator" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface Person {
  id: string;
  full_name: string;
  email: string;
}

export interface Health {
  status: string;
  database: string;
  ai_mode: "mock" | "real";
  providers_configured: { openai: boolean; anthropic: boolean };
  /** True when accounts can have a second login step. */
  second_factor: boolean;
  /** True when teams may upload their source code as a ZIP file. */
  zip_uploads: boolean;
}

export type HackathonStatus = "draft" | "open" | "closed" | "evaluating" | "completed";

export interface Hackathon {
  id: string;
  title: string;
  description: string | null;
  problem_statement: string;
  submission_deadline: string;
  /** Teams are formed until then; null means until the submission deadline. */
  registration_deadline: string | null;
  status: HackathonStatus;
  results_released_at: string | null;
  submissions_open: boolean;
  registration_open: boolean;
  active_rubric: { id: string; version: number; title: string; content_hash: string } | null;
  created_at: string;
}

export interface Team {
  id: string;
  hackathon_id: string;
  name: string;
  members: { user_id: string; full_name: string; email: string; member_role: string }[];
  /** Only in the organizer's list. */
  submission_status?: SubmissionStatus | null;
}

export interface Criterion {
  id: string;
  criterion_key: string;
  name: string;
  description: string;
  max_score: string;
  evaluation_guidance: string;
}

export interface Rubric {
  updated_at: string;
  id: string;
  hackathon_id: string;
  version: number;
  title: string;
  total_max_score: string;
  status: "draft" | "approved" | "archived";
  content_hash: string | null;
  approved_at: string | null;
  criteria: Criterion[];
}

export type SubmissionStatus =
  | "draft"
  | "awaiting_evaluations"
  | "evaluating"
  | "awaiting_verification"
  | "auto_finalized"
  | "manual_review_required"
  | "manually_finalized"
  | "failed";

export interface SubmissionFile {
  id: string;
  original_filename: string;
  detected_mime_type: string;
  size_bytes: number;
  sha256: string;
  extraction_status: string;
  extraction_error: string | null;
  page_count: number | null;
  category: FileCategory;
  malware_scan: "skipped" | "clean";
  /** Set when the document was deleted after the retention time. */
  purged_at: string | null;
}

export type FileCategory = "presentation" | "documentation" | "supporting";

/** One line of a team's own history (internal evaluation events are never included). */
export interface HistoryEntry {
  action: string;
  at: string;
  actor_name: string | null;
  detail: string | null;
}

export interface Submission {
  id: string;
  hackathon_id: string;
  hackathon_title: string;
  team_id: string;
  team_name: string;
  project_title: string;
  project_description: string;
  github_url: string | null;
  demo_url: string | null;
  additional_info: string | null;
  problem_statement: string | null;
  proposed_solution: string | null;
  tech_stack: string | null;
  status: SubmissionStatus;
  submitted_at: string | null;
  results_released: boolean;
  files: SubmissionFile[];
}

export interface Evidence {
  claimed_source_file: string;
  location_number: number | null;
  excerpt: string;
  is_verified: boolean;
  match_ratio: string | null;
  matched_location: string | null;
  location_mismatch: boolean;
}

export interface CriterionScore {
  criterion_key: string;
  criterion_name: string;
  score: string;
  max_score: string;
  feedback: string;
  evidence: Evidence[];
}

export interface Evaluation {
  id: string;
  slot: "A" | "B";
  provider: "openai" | "anthropic";
  model_id: string;
  status: "pending" | "running" | "valid" | "validation_failed" | "failed";
  calculated_total: string | null;
  prompt_version: string;
  reported_total: string | null;
  strengths: string[];
  weaknesses: string[];
  recommendations: string[];
  limitations: string[];
  validation_errors: { code: string; field: string; message: string }[];
  error_code: string | null;
  error_message: string | null;
  retry_count: number;
  latency_ms: number | null;
  started_at: string | null;
  completed_at: string | null;
  criterion_scores: CriterionScore[];
}

/** What was removed before the evaluation. Only numbers by kind, never a removed value. */
export interface RedactionSummary {
  status?: "done" | "failed" | "held";
  secrets?: Record<string, number>;
  identities?: Record<string, number>;
  /** Cleaned names of the files in which a secret was found. */
  sources?: string[];
}

export type FileStatus = "ACCEPTED" | "SKIPPED" | "REJECTED" | "UNSUPPORTED" | "QUARANTINED" | "FAILED";

/** What happened to one file before the evaluation. A skipped folder is one line for all its files. */
export interface EvidenceFile {
  id: string;
  path: string;
  origin: "upload" | "archive" | "repository";
  category: string;
  language: string;
  status: FileStatus;
  reason: string;
  files: number;
  size_bytes: number;
  fingerprint: string;
  redactions: Record<string, number>;
  characters_read: number;
  characters_used: number;
  /** For example "page 1-3, 7" or "line 1-120". */
  evidence: string[];
}

/** The text that both evaluators received (submission.md), without the text itself. */
export interface EvidencePackage {
  attempt_number: number;
  created_at: string;
  sha256: string;
  purged: boolean;
  summary: {
    files: number;
    files_read: number;
    files_used: number;
    characters: number;
    estimated_tokens: number;
    truncated: boolean;
    limitations: string[];
  };
  files: EvidenceFile[];
}

/** One evaluation run: both evaluators work on the same frozen input package. */
export interface EvaluationJob {
  job_id: string;
  attempt_number: number;
  status: "queued" | "running" | "completed" | "failed";
  prompt_version: string;
  input_package_hash: string;
  input_truncated: boolean;
  redaction_summary: RedactionSummary;
  started_at: string | null;
  completed_at: string | null;
  evaluations: Pick<Evaluation, "id" | "slot" | "provider" | "model_id" | "status" | "calculated_total">[];
}

export interface FinalResult {
  source: "auto" | "manual";
  final_score: string;
  display_score: string;
  aggregation_method: string;
  finalized_at: string;
}

export interface Verification {
  job_id: string;
  decision: "auto_finalize_eligible" | "manual_review_required";
  total_a: string | null;
  total_b: string | null;
  difference: string | null;
  threshold: string;
  reasons: string[];
  criterion_differences: {
    criterion_key: string;
    score_a: string;
    score_b: string;
    difference: string;
    flagged: boolean;
  }[];
  engine_version: string;
  final_result: FinalResult | null;
}

export interface PendingReview {
  review_id: string;
  submission_id: string;
  project_title: string;
  hackathon_title: string;
  reasons: string[];
  created_at: string;
}

export interface InjectionFinding {
  source: string;
  location: number | null;
  patterns: string[];
}

export interface StudyReading {
  slot: "A" | "B" | "C";
  total: string | null;
  criteria: { criterion: string; score: string }[];
}

export interface Review {
  advisory_available: boolean;
  advisory: StudyReading[] | null;
  review_id: string;
  status: "pending" | "finalized";
  can_finalize: boolean;
  problem_statement: string;
  submission: Submission;
  rubric: Rubric;
  evaluation_a: Evaluation | null;
  evaluation_b: Evaluation | null;
  verification: Verification | null;
  injection_findings: InjectionFinding[];
  reviewer_name: string | null;
  human_scores: { criterion_key: string; score: string }[];
  final_score: string | null;
  justification: string | null;
  finalized_at: string | null;
}

export interface ReportRow {
  submission_id: string;
  team_name: string;
  project_title: string;
  status: SubmissionStatus;
  total_a: string | null;
  total_b: string | null;
  difference: string | null;
  decision: string | null;
  reasons: string[];
  final_score: string | null;
  source: "auto" | "manual" | null;
  review_id: string | null;
  /** The project has a GitHub or demo link, and the organizer has read it. */
  has_links: boolean;
  links_captured: boolean;
}

export interface HackathonReport {
  hackathon_id: string;
  total_submissions: number;
  draft: number;
  awaiting_evaluations: number;
  evaluating: number;
  awaiting_verification: number;
  auto_finalized: number;
  manual_review_required: number;
  manually_finalized: number;
  failed: number;
  evaluations_failed: number;
  evaluations_validation_failed: number;
  submissions: ReportRow[];
}

export interface FinalCriterion {
  criterion_key: string;
  name: string;
  max_score: string;
  final_score: string;
}

export interface SubmissionReport {
  submission: Submission;
  rubric: Rubric | null;
  evaluation_a: Evaluation | null;
  evaluation_b: Evaluation | null;
  verification: Verification | null;
  final_result: FinalResult | null;
  final_criteria: FinalCriterion[];
  reviewer_name: string | null;
  justification: string | null;
}

export interface StudentReport {
  weaknesses: string[];
  missing_evidence: string[];
  judge_feedback: string | null;
  project_title: string;
  final_score_display: string;
  criteria: FinalCriterion[];
  strengths: string[];
  recommendations: string[];
}

export interface AuditEntry {
  sequence_no: number;
  actor_type: "user" | "system";
  actor_name: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  hackathon_id: string | null;
  details: Record<string, unknown>;
  /** Empty in entries from before version 1.2. */
  outcome: "success" | "refused" | "failed" | null;
  request_id: string | null;
  prev_hash: string | null;
  record_hash: string;
  created_at: string;
}

export interface ChainReport {
  ok: boolean;
  records_checked: number;
  first_broken_sequence_no: number | null;
  /** With records_checked: the checkpoint that an admin writes down. */
  last_hash: string | null;
  checkpoint_ok: boolean | null;
}

export interface EventMetrics {
  by_criterion: {name:string; version:number; maximum:string; count:number; average:string; lowest:string; highest:string}[];
  judge_comparisons: {name:string; version:number; provider:string; model:string; group:string; count:number; mean_difference:string; mean_absolute_difference:string}[];
  comparable: number;
  agreed: number;
  agreement_percent: string | null;
  models: {
    provider: string;
    model: string;
    attempts: number;
    input: number | null;
    output: number | null;
    estimated_usd: string | null;
    average_ms: number | null;
  }[];
  flags: Record<string, number>;
  appeals: { id: string; title: string; reason: string }[];
}

/** What the public privacy page shows. */
export interface PrivacyNotice {
  version: string;
  institution: string | null;
  contact: string | null;
  retention_days: number | null;
  ai_mode: "mock" | "real";
}

/** The security page of the admins: numbers and states, never names or content. */
export interface EventCount {
  kind: string;
  last_day: number;
  last_week: number;
}

export interface TestedBackup {
  tested_at: string;
  made_at: string | null;
  documents: number | null;
  missing_documents: number | null;
  test_seconds: number | null;
}

export interface SecurityOverview {
  generated_at: string;
  findings: { level: "problem" | "warning"; code: string }[];
  events: EventCount[];
  passwords_checked_here: boolean;
  refused_uploads: Record<string, number>;
  stopped_as_dangerous: number;
  evaluators: {
    slot: "A" | "B";
    provider: string;
    valid: number;
    invalid: number;
    failed: number;
    errors: Record<string, number>;
    last_valid_at: string | null;
  }[];
  jobs: { waiting: number; running: number; waiting_since: string | null; running_since: string | null; interrupted: number };
  reviews: { waiting: number; because_of_security: number };
  worker: { needed: boolean; state: string; last_seen_at: string | null; busy_since: string | null; jobs_finished: number };
  backup: TestedBackup | null;
  admin_actions: { sequence_no: number; action: string; at: string }[];
  system: {
    checks: Record<string, string>;
    hosted: boolean;
    ai_mode: "mock" | "real";
    virus_check: boolean;
    second_factor_roles: Role[];
    retention_days: number | null;
    last_deletion_run_at: string | null;
    your_address: string;
    trusted_proxies: number;
    running_since: string;
    requests: number;
    server_errors: number;
    slowest_ms: number;
    slowest_route: string;
  };
}

// --- Similar projects ----------------------------------------------------------------------

export type SimilarityLevel = "low" | "medium" | "high";
export type SimilarityReviewStatus = "open" | "no_concern" | "follow_up";

export interface SimilarProject {
  id: string;
  title: string;
  team: string;
}

/** Percent. "same_words": the same uncommon words. "word_for_word": the same words in the same order. */
export interface TextMeasure {
  same_words: number;
  word_for_word: number;
  level: SimilarityLevel;
}

export interface CodeMeasure {
  of_first: number;
  of_second: number;
  /** False: only the structure is equal, the names are different. */
  same_names: boolean;
  level: SimilarityLevel;
}

export interface SimilarPair {
  first: SimilarProject;
  second: SimilarProject;
  level: SimilarityLevel;
  documents: TextMeasure | null;
  presentation: TextMeasure | null;
  readme: TextMeasure | null;
  code: CodeMeasure | null;
  equal_documents: number;
  equal_files: number;
  review: { status: SimilarityReviewStatus; note: string; reviewer: string; reviewed_at: string } | null;
}

export interface SimilarityReport {
  created_at: string;
  coverage: {
    projects: number;
    pairs: number;
    compared: number;
    with_text: number;
    with_code: number;
    code_files: number;
    code_files_read: number;
    shortened: number;
  };
  not_counted: {
    starter_project: string | null;
    starter_code: number;
    common_code: number;
    common_passages: number;
    common_files: number;
  };
  levels: Record<SimilarityLevel, number>;
  pairs: SimilarPair[];
  limitations: string[];
}

export interface TextPlace {
  file: string;
  place: string;
  text: string;
}

export interface PairDetails {
  pair: SimilarPair;
  passages: { words: number; first: TextPlace; second: TextPlace }[];
  code: { tokens: number; same_names: boolean; first: TextPlace; second: TextPlace }[];
  equal_files: { first: string; second: string; size_bytes: number }[];
  limitations: string[];
}

export interface StarterProject {
  url: string;
  revision: string;
  files: number;
  created_at: string;
}
