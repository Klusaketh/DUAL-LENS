// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import type { EvaluationJob, Verification } from "@/types/api";
import { deriveProgress } from "./progress.ts";

type Status = EvaluationJob["evaluations"][number]["status"];

function job(a: [Status, string | null], b: [Status, string | null], status: EvaluationJob["status"] = "running"): EvaluationJob {
  const side = (slot: "A" | "B", [state, total]: [Status, string | null]) => ({
    id: slot, slot, provider: slot === "A" ? ("openai" as const) : ("anthropic" as const),
    model_id: `model-${slot}`, status: state, calculated_total: total,
  });
  return {
    job_id: "job-1", attempt_number: 1, status, prompt_version: "v1", input_package_hash: "abc", input_truncated: false, redaction_summary: {},
    started_at: null, completed_at: null, evaluations: [side("A", a), side("B", b)],
  };
}

function decided(decision: Verification["decision"], changes: Partial<Verification> = {}): Verification {
  return {
    job_id: "job-1", decision, total_a: "80.00", total_b: "85.00", difference: "5.00", threshold: "5.00", reasons: [],
    criterion_differences: [], engine_version: "1", final_result: null, ...changes,
  };
}

test("no evaluation run means idle", () => {
  assert.equal(deriveProgress(undefined, null).phase, "idle");
});

test("one finished evaluator is shown while the other one still works", () => {
  const state = deriveProgress(job(["valid", "82.00"], ["running", null]), null);
  assert.equal(state.phase, "processing");
  assert.deepEqual([state.a.status, state.a.total], ["valid", "82.00"]);
  assert.deepEqual([state.b.status, state.b.total], ["running", null]);
});

test("two good and close scores are not verified before the engine has decided", () => {
  const state = deriveProgress(job(["valid", "90.00"], ["valid", "90.00"]), null);
  assert.equal(state.phase, "comparing");
  assert.deepEqual([state.difference, state.final], [null, null]);
});

test("the stored decision makes it verified, also at a difference of exactly 5", () => {
  const state = deriveProgress(job(["valid", "80.00"], ["valid", "85.00"], "completed"), decided("auto_finalize_eligible"));
  assert.deepEqual([state.phase, state.difference, state.threshold], ["verified", "5.00", "5.00"]);
});

test("the decision is followed even if the scores look fine", () => {
  const verification = decided("manual_review_required", { reasons: ["SUSPECTED_PROMPT_INJECTION"] });
  const state = deriveProgress(job(["valid", "90.00"], ["valid", "90.00"], "completed"), verification);
  assert.deepEqual([state.phase, state.reasons], ["review", ["SUSPECTED_PROMPT_INJECTION"]]);
});

test("failed and invalid evaluators lead to a human and show no total", () => {
  const verification = decided("manual_review_required", { total_b: null, difference: null, reasons: ["EVALUATION_B_FAILED"] });
  const state = deriveProgress(job(["validation_failed", null], ["failed", null], "completed"), verification);
  assert.deepEqual([state.phase, state.a.status, state.b.status, state.difference], ["review", "invalid", "failed", null]);
});

test("a decision of an older run is ignored", () => {
  const old = decided("auto_finalize_eligible", { job_id: "job-0" });
  assert.equal(deriveProgress(job(["running", null], ["running", null]), old).phase, "processing");
});

test("a run that stopped before the AI calls is failed", () => {
  assert.equal(deriveProgress(job(["pending", null], ["pending", null], "failed"), null).phase, "failed");
});
