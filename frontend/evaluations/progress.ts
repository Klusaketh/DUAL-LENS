// Turns the stored backend state into what the verification summary shows. Pure functions.
// Nothing here calculates a score, a difference or a decision. Those always come from the server.

import type { EvaluationJob, FinalResult, Verification } from "@/types/api";

export type Phase = "idle" | "processing" | "comparing" | "verified" | "review" | "failed";
export type SideStatus = "waiting" | "running" | "valid" | "invalid" | "failed";

export interface Side {
  status: SideStatus;
  total: string | null;
  provider: string | null;
  model: string | null;
}

export interface Progress {
  phase: Phase;
  a: Side;
  b: Side;
  inputHash: string | null;
  /** All of these stay empty until the verification engine has stored its decision. */
  difference: string | null;
  threshold: string | null;
  reasons: string[];
  final: FinalResult | null;
}

const SIDE_STATUS = {
  pending: "waiting", running: "running", valid: "valid", validation_failed: "invalid", failed: "failed",
} as const;

export function isDone(side: Side): boolean {
  return side.status === "valid" || side.status === "invalid" || side.status === "failed";
}

function sideOf(job: EvaluationJob | undefined, slot: "A" | "B"): Side {
  const evaluation = job?.evaluations.find((item) => item.slot === slot);
  if (!evaluation) return { status: "waiting", total: null, provider: null, model: null };
  return {
    status: SIDE_STATUS[evaluation.status],
    total: evaluation.calculated_total,
    provider: evaluation.provider,
    model: evaluation.model_id,
  };
}

export function deriveProgress(job: EvaluationJob | undefined, stored: Verification | null): Progress {
  const a = sideOf(job, "A");
  const b = sideOf(job, "B");
  // A decision of an older run must never be shown for the current run.
  const verification = stored && stored.job_id === job?.job_id ? stored : null;
  return {
    phase: phaseOf(job, verification, a, b),
    a,
    b,
    inputHash: job?.input_package_hash ?? null,
    difference: verification?.difference ?? null,
    threshold: verification?.threshold ?? null,
    reasons: verification?.reasons ?? [],
    final: verification?.final_result ?? null,
  };
}

function phaseOf(job: EvaluationJob | undefined, verification: Verification | null, a: Side, b: Side): Phase {
  if (!job) return "idle";
  // Only the stored decision can mark a result as verified, never two finished evaluators.
  if (verification) return verification.decision === "auto_finalize_eligible" ? "verified" : "review";
  if (job.status === "failed") return "failed";
  return isDone(a) && isDone(b) ? "comparing" : "processing";
}
