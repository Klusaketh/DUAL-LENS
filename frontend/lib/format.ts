// Turns API codes into readable text.

/** Evaluator A is always OpenAI, evaluator B is always Anthropic. */
export const COMPANIES = { A: "OpenAI", B: "Anthropic" } as const;

const PROVIDERS: Record<string, string> = { openai: "OpenAI", anthropic: "Anthropic" };

/** The provider that the server stored for an evaluation. */
export function providerName(provider: string): string {
  return PROVIDERS[provider] ?? label(provider);
}

const STATUSES: Record<string, string> = {
  awaiting_evaluations: "Handed in",
  awaiting_verification: "Verifying",
  auto_finalized: "Auto-finalized",
  manual_review_required: "Waits for a judge",
  manually_finalized: "Decided by a judge",
  validation_failed: "Invalid output",
  extracted: "Text extracted",
  needs_ocr: "Needs OCR",
};

export const FILE_CATEGORIES = {
  presentation: "Presentation",
  documentation: "Documentation",
  supporting: "Supporting material",
} as const;

const HISTORY: Record<string, string> = {
  TEAM_CREATED: "Team created",
  TEAM_MEMBER_ADDED: "Member added",
  TEAM_MEMBER_REMOVED: "Member removed by the organizer",
  SUBMISSION_CREATED: "Draft created",
  SUBMISSION_UPDATED: "Project details changed",
  SUBMISSION_SUBMITTED: "Project handed in",
  SUBMISSION_REOPENED: "Reopened for changes",
  FILE_UPLOADED: "File uploaded",
  FILE_REMOVED: "File removed",
  FILE_CATEGORY_CHANGED: "File category changed",
};

/** Text for one line of the team history. */
export function historyText(action: string): string {
  return HISTORY[action] ?? label(action);
}

/** "Mulla Javeed" -> "MJ", for the round mark beside a name. */
export const initials = (name: string) => name.split(" ").filter(Boolean).map((part) => part[0]).slice(0, 2).join("").toUpperCase();

/** The database calls the role "evaluator". People call it "judge", which also separates it from the AI evaluators. */
export function roleName(role: string): string {
  return role === "evaluator" ? "Judge" : label(role);
}

/** Short names for status codes in badges. */
export function statusText(code: string): string {
  return STATUSES[code] ?? label(code);
}

const POLICIES: Record<string, string> = {
  mean_of_two_v1: "Final score: mean of A and B",
  human_review: "Final score: decided by a judge",
};

export function policyText(method: string): string {
  return POLICIES[method] ?? `Final score: ${label(method)}`;
}

const REASONS: Record<string, string> = {
  REPOSITORY_UNVERIFIED: "The GitHub link was not read, so the code could not be checked",
  INSUFFICIENT_EVIDENCE: "An evaluator found no evidence for a criterion",
  SCORE_DIFFERENCE_EXCEEDS_THRESHOLD: "The two totals differ by more than 5 marks",
  SUSPECTED_PROMPT_INJECTION: "The document may contain instructions for the AI",
  JOB_INTERRUPTED: "The evaluation was interrupted",
  SANITIZATION_FAILED: "Passwords and keys could not be removed for sure, so nothing was sent to the evaluators",
  FILE_HELD: "The virus check found a problem in a document, so nothing was sent to the evaluators and nobody can open it",
  NO_AI_EVALUATION: "No AI evaluation exists for this submission",
};

const PROBLEMS: Record<string, string> = {
  MISSING: "has no result",
  FAILED: "did not answer",
  INVALID: "gave an invalid answer",
  PROVIDER_MISMATCH: "has the wrong provider",
  INPUT_MISMATCH: "used a different input",
};

export function reasonText(code: string): string {
  const match = code.match(/^EVALUATION_([AB])_(.+)$/);
  if (match) return `Evaluator ${match[1]} ${PROBLEMS[match[2]] ?? match[2]}`;
  return REASONS[code] ?? code;
}

const HIDDEN_ORDERS: Record<string, string> = {
  ignore_instructions: "asks to ignore the rules",
  demand_score: "asks for a score",
  fake_role: "gives the AI a new role",
  address_ai_judge: "speaks to an AI",
  fake_marker: "copies an internal marker",
};

/** What the scan for hidden instructions found, for example "report.pdf, page 3: asks for a score". */
export function findingText(item: { source: string; location: number | null; patterns: string[] }): string {
  const match = item.source.match(/^(?:repo\/)?(.+) \(([a-z ]+)\)$/);
  const place = !match ? label(item.source)
    : item.location === null ? `${match[1]} (${match[2]})`
    : match[2] === "start line" ? `${match[1]}, from line ${item.location}` : `${match[1]}, ${match[2]} ${item.location}`;
  return `${place}: ${item.patterns.map((name) => HIDDEN_ORDERS[name] ?? label(name)).join(", ")}`;
}

const SECRETS: Record<string, [string, string]> = {
  private_key: ["private key", "private keys"],
  api_key: ["API key", "API keys"],
  password: ["password", "passwords"],
  login_token: ["login token", "login tokens"],
};

/** "1 private key and 2 passwords", or an empty text when nothing was found. */
export function secretsText(secrets: Record<string, number> = {}): string {
  const parts = Object.entries(secrets).filter(([, count]) => count > 0)
    .map(([kind, count]) => `${count} ${(SECRETS[kind] ?? [label(kind), label(kind)])[count === 1 ? 0 : 1]}`);
  return parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
}

/** "manual_review_required" -> "Manual review required" */
export function label(code: string): string {
  const text = code.replace(/_/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** "82.500" -> "82.5", without turning the score into a floating point number. */
export function score(value: string | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return value.includes(".") ? value.replace(/\.?0+$/, "") : value;
}

export function dateTime(value: string | null): string {
  return value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "–";
}

/** "5 min ago", for lists of recent events. */
export function timeAgo(value: string): string {
  const minutes = Math.round((Date.now() - new Date(value).getTime()) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 24 * 60) return `${Math.round(minutes / 60)} h ago`;
  return dateTime(value);
}

export function fileSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** Scores have half-mark steps, so adding them as whole half-marks is exact. */
export function sumScores(values: string[]): string {
  const halves = values.reduce((sum, value) => sum + Math.round(Number(value || 0) * 2), 0);
  return String(halves / 2);
}

/** "Team registration until …, submission deadline …", or only the submission deadline. */
export function deadlines(hackathon: { submission_deadline: string; registration_deadline: string | null }): string {
  const submissions = `Submission deadline: ${dateTime(hackathon.submission_deadline)}`;
  return hackathon.registration_deadline
    ? `Team registration until ${dateTime(hackathon.registration_deadline)}. ${submissions}`
    : submissions;
}
