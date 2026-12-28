// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import type { Hackathon, HackathonReport, ReportRow } from "@/types/api";
import { meanScore, nextSteps, ranking, summarize } from "./overview.ts";

const row = (changes: Partial<ReportRow>): ReportRow => ({
  submission_id: "s", team_name: "t", project_title: "p", status: "auto_finalized", total_a: null, total_b: null,
  difference: null, decision: null, reasons: [], final_score: null, source: null, review_id: null, has_links: false, links_captured: false, ...changes,
});
const report = (submissions: ReportRow[], changes: Partial<HackathonReport> = {}): HackathonReport => ({
  hackathon_id: "h", total_submissions: submissions.length, draft: 0, awaiting_evaluations: 0, evaluating: 0,
  awaiting_verification: 0, auto_finalized: 0, manual_review_required: 0, manually_finalized: 0, failed: 0,
  evaluations_failed: 0, evaluations_validation_failed: 0, submissions, ...changes,
});
const hackathon = (changes: Partial<Hackathon> = {}): Hackathon => ({
  id: "h", title: "Demo", description: null, problem_statement: "", submission_deadline: "", status: "closed",
  results_released_at: null, submissions_open: false, created_at: "",
  registration_deadline: null, registration_open: false,
  active_rubric: { id: "r", version: 1, title: "Rubric", content_hash: "x" }, ...changes,
});

test("the six demo results give the right numbers", () => {
  const auto = { decision: "auto_finalize_eligible" };
  const manual = { decision: "manual_review_required", status: "manual_review_required" as const };
  const numbers = summarize([hackathon()], [report([
    row({ ...auto, difference: "3.00", final_score: "83.500" }),
    row({ ...auto, difference: "5.00", final_score: "82.500" }),
    row({ ...manual, difference: "7.00", reasons: ["SCORE_DIFFERENCE_EXCEEDS_THRESHOLD"] }),
    row({ ...auto, difference: "0.00", final_score: "90.000" }),
    row({ ...manual, reasons: ["EVALUATION_B_FAILED"] }),
    row({ ...manual, reasons: ["EVALUATION_A_INVALID"] }),
  ], { manual_review_required: 3 })]);
  assert.deepEqual(
    [numbers.submissions, numbers.evaluated, numbers.pendingReviews, numbers.averageScore, numbers.compared, numbers.agreed],
    [6, 6, 3, "85.33", 4, 3],
  );
});

test("without final scores there is no average", () => {
  assert.equal(summarize([], []).averageScore, null);
});

test("the next step follows the state of the hackathon", () => {
  const text = (item: Hackathon, counts: Partial<HackathonReport>) => nextSteps([item], [report([], counts)])[0]?.text;
  assert.equal(text(hackathon({ active_rubric: null, status: "draft" }), {}), "Approve a rubric");
  assert.equal(text(hackathon({ status: "draft" }), {}), "Open it for submissions");
  assert.equal(text(hackathon(), { awaiting_evaluations: 6 }), "Start the evaluation of 6 projects");
  assert.equal(text(hackathon({ status: "evaluating" }), { evaluating: 2 }), "Watch the evaluation live");
  assert.equal(text(hackathon({ status: "evaluating" }), { manual_review_required: 1 }), "1 project waits for a judge");
  assert.equal(text(hackathon({ status: "evaluating" }), {}), "Release the results to the students");
  assert.equal(text(hackathon({ status: "completed" }), {}), undefined);
});

test("the mean of scores is exact and has two decimals", () => {
  assert.equal(meanScore(["83.500", "82.000"]), "82.75");
  assert.equal(meanScore(["0.1", "0.2"]), "0.15");
  assert.equal(meanScore(["90"]), "90.00");
});

test("no scores give no mean", () => {
  assert.equal(meanScore([]), null);
});

test("equal final scores share a place", () => {
  const places = ranking([
    row({ project_title: "C", final_score: "82.500" }), row({ project_title: "A", final_score: "90.000" }),
    row({ project_title: "B", final_score: "82.500" }), row({ project_title: "D", final_score: "9.500" }), row({ project_title: "Open" }),
  ]);
  assert.deepEqual(places.map((item) => [item.place, item.row.project_title]), [[1, "A"], [2, "B"], [2, "C"], [4, "D"]]);
});
