// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import type { Hackathon, HackathonReport, ReportRow } from "@/types/api";
import { eventProgress } from "./stages.ts";

const row = (status: ReportRow["status"], changes: Partial<ReportRow> = {}): ReportRow => ({
  submission_id: "s", team_name: "t", project_title: "p", status, total_a: null, total_b: null, difference: null,
  decision: null, reasons: [], final_score: null, source: null, review_id: null, has_links: false, links_captured: false, ...changes,
});
const COUNTED = ["draft", "awaiting_evaluations", "evaluating", "awaiting_verification", "auto_finalized", "manual_review_required",
  "manually_finalized", "failed"] as const;
const report = (...submissions: ReportRow[]): HackathonReport => ({
  hackathon_id: "h", total_submissions: submissions.length, evaluations_failed: 0, evaluations_validation_failed: 0, submissions,
  ...(Object.fromEntries(COUNTED.map((name) => [name, submissions.filter((item) => item.status === name).length])) as
    Record<(typeof COUNTED)[number], number>),
});
const hackathon = (changes: Partial<Hackathon> = {}): Hackathon => ({
  id: "h", title: "Demo", description: null, problem_statement: "", submission_deadline: "", registration_deadline: null,
  registration_open: false, status: "closed", results_released_at: null, submissions_open: false, created_at: "",
  active_rubric: { id: "r", version: 1, title: "Rubric", content_hash: "x" }, ...changes,
});
const step = (event: Hackathon, data: HackathonReport, judges: number | null = 1) => {
  const { current, action } = eventProgress(event, data, judges);
  return [current, action];
};

test("the steps follow the life of a hackathon", () => {
  assert.deepEqual(step(hackathon({ status: "draft", active_rubric: null }), report()), ["rubric", "approve_rubric"]);
  assert.deepEqual(step(hackathon({ status: "draft" }), report()), ["teams", "open"]);
  assert.deepEqual(step(hackathon({ status: "open", submissions_open: true }), report(row("draft"))), ["teams", "close"]);
  assert.deepEqual(step(hackathon(), report(row("awaiting_evaluations", { has_links: true }))), ["links", "read_links"]);
  assert.deepEqual(step(hackathon(), report(row("awaiting_evaluations", { has_links: true, links_captured: true }))), ["evaluation", "start"]);
  assert.deepEqual(step(hackathon({ status: "evaluating" }), report(row("evaluating"), row("auto_finalized"))), ["evaluation", null]);
  assert.deepEqual(step(hackathon({ status: "evaluating" }), report(row("manual_review_required"))), ["review", null]);
  assert.deepEqual(step(hackathon({ status: "evaluating" }), report(row("auto_finalized"), row("manually_finalized"))), ["release", "release"]);
  const released = hackathon({ status: "completed", results_released_at: "2026-12-26T00:00:00Z" });
  assert.deepEqual(step(released, report(row("auto_finalized"))), [null, "ranking"]);
});

test("without an assigned judge the organizer is asked to add one", () => {
  const waiting = report(row("manual_review_required"));
  assert.equal(eventProgress(hackathon({ status: "evaluating" }), waiting, 0).action, "assign_judge");
  assert.equal(eventProgress(hackathon({ status: "evaluating" }), waiting, null).action, null); // not loaded yet
});

test("a closed hackathon without projects never offers an evaluation", () => {
  assert.deepEqual(step(hackathon(), report()), ["evaluation", null]);
  assert.deepEqual(step(hackathon(), report(row("draft"))), ["evaluation", null]);
  assert.deepEqual(step(hackathon({ status: "evaluating" }), report(row("draft"), row("auto_finalized"))), ["evaluation", "start"]);
});

test("links that were not read in time do not block the next steps", () => {
  const data = report(row("manual_review_required", { has_links: true }));
  assert.equal(eventProgress(hackathon({ status: "evaluating" }), data, 1).stages[2].done, true);
});
