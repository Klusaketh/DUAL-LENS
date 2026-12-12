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
}

export type HackathonStatus = "draft" | "open" | "closed" | "evaluating" | "completed";

export interface Hackathon {
  id: string;
  title: string;
  description: string | null;
  problem_statement: string;
  submission_deadline: string;
  status: HackathonStatus;
  results_released_at: string | null;
  submissions_open: boolean;
  active_rubric: { id: string; version: number; title: string; content_hash: string } | null;
  /** Institution names hidden from the AI models (blind evaluation). */
  blind_terms: string[];
  created_at: string;
}

export interface Team {
  id: string;
  hackathon_id: string;
  name: string;
  members: { user_id: string; full_name: string; email: string; member_role: string }[];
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
}

export interface Submission {
  id: string;
  hackathon_id: string;
  hackathon_title: string;
  team_id: string;
  /** Judges get the anonymous code here instead of the team name. */
  team_name: string;
  anonymous_code: string;
  identity_hidden: boolean;
  project_title: string;
  project_description: string;
  github_url: string | null;
  demo_url: string | null;
  additional_info: string | null;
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
  /** C is the advisory third opinion: it is never part of the decision. */
  slot: "A" | "B" | "C";
  provider: "openai" | "anthropic" | "advisory";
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

/** One evaluation run: both evaluators work on the same frozen input package. */
export interface EvaluationJob {
  job_id: string;
  attempt_number: number;
  status: "queued" | "running" | "completed" | "failed";
  prompt_version: string;
  input_package_hash: string;
  input_truncated: boolean;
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
  anonymous_code: string;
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

export interface Review {
  review_id: string;
  status: "pending" | "finalized";
  can_finalize: boolean;
  problem_statement: string;
  submission: Submission;
  rubric: Rubric;
  evaluation_a: Evaluation | null;
  evaluation_b: Evaluation | null;
  evaluation_c: Evaluation | null;
  advisory_provider_name: string | null;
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
  anonymous_code: string;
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
  evaluation_c: Evaluation | null;
  verification: Verification | null;
  final_result: FinalResult | null;
  final_criteria: FinalCriterion[];
  reviewer_name: string | null;
  justification: string | null;
}

export interface StudentReport {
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
  prev_hash: string | null;
  record_hash: string;
  created_at: string;
}

export interface ChainReport {
  ok: boolean;
  records_checked: number;
  first_broken_sequence_no: number | null;
}

export interface RepositoryFile {
  id: string;
  path: string;
  size_bytes: number;
}

export interface LinkCheck {
  url: string;
  status: "reachable" | "error_status" | "unreachable" | "blocked" | "skipped";
  http_status: number | null;
  detail: string;
  checked_at: string;
}

/** Text files of a public GitHub repository at one fixed commit. Code is never run. */
export interface RepositorySnapshot {
  id: string;
  source_url: string | null;
  owner: string | null;
  name: string | null;
  default_branch: string | null;
  commit_sha: string | null;
  status: "captured" | "not_found" | "unreachable" | "invalid_url" | "unsupported_host" | "too_large" | "failed" | "skipped";
  detail: string | null;
  files_total: number;
  files_read: number;
  bytes_read: number;
  truncated: boolean;
  languages: Record<string, number>;
  demo_check: LinkCheck | null;
  is_demo_fixture: boolean;
  captured_at: string;
  blocks_auto_finalization: boolean;
  files: RepositoryFile[];
}

export interface SimilaritySide {
  submission_id: string;
  project_title: string;
  team_name: string;
  anonymous_code: string;
}

export interface SimilarityPair {
  submission_a: SimilaritySide;
  submission_b: SimilaritySide;
  document_similarity: number;
  document_level: "high" | "medium" | "low";
  code_similarity: number | null;
  code_level: "high" | "medium" | "low" | "none";
  shared_passages: string[];
}

export interface SimilarityReport {
  hackathon_id: string;
  submissions_compared: number;
  repositories_compared: number;
  pairs: SimilarityPair[];
  method: string;
  notice: string;
}
