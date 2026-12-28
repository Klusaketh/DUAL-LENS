// Numbers for the command center. Pure functions: they only count what the reports contain.

import type { Hackathon, HackathonReport, ReportRow } from "@/types/api";

export interface OverviewNumbers {
  submissions: number;
  submitted: number;
  evaluated: number;
  pendingReviews: number;
  running: number;
  activeHackathons: number;
  averageScore: string | null;
  finalScores: number;
  compared: number;
  agreed: number;
}

/** "83.500" -> 83500. Whole numbers add up without rounding errors. */
function thousandths(value: string): number {
  const [whole, fraction = ""] = value.split(".");
  return Number(whole) * 1000 + Number(fraction.padEnd(3, "0").slice(0, 3));
}

/** Two totals exist and the engine did not report that they are too far apart. */
export function isAgreement(row: ReportRow): boolean {
  return row.difference !== null && !row.reasons.includes("SCORE_DIFFERENCE_EXCEEDS_THRESHOLD");
}

export function summarize(hackathons: Hackathon[], reports: HackathonReport[]): OverviewNumbers {
  const rows = reports.flatMap((report) => report.submissions);
  const sum = (name: "draft" | "evaluating" | "awaiting_verification" | "manual_review_required") =>
    reports.reduce((total, report) => total + report[name], 0);
  const finals = rows.flatMap((row) => (row.final_score === null ? [] : [thousandths(row.final_score)]));
  const average = finals.reduce((total, value) => total + value, 0) / (finals.length || 1);
  const compared = rows.filter((row) => row.difference !== null);
  return {
    submissions: rows.length,
    submitted: rows.length - sum("draft"),
    evaluated: rows.filter((row) => row.decision !== null).length,
    pendingReviews: sum("manual_review_required"),
    running: sum("evaluating") + sum("awaiting_verification"),
    activeHackathons: hackathons.filter((item) => ["open", "closed", "evaluating"].includes(item.status)).length,
    averageScore: finals.length ? (Math.round(average / 10) / 100).toFixed(2) : null,
    finalScores: finals.length,
    compared: compared.length,
    agreed: compared.filter(isAgreement).length,
  };
}

export interface NextStep {
  hackathonId: string;
  hackathon: string;
  text: string;
  urgent: boolean;
}

/** The one thing the organizer can do next in each hackathon. */
export function nextSteps(hackathons: Hackathon[], reports: HackathonReport[]): NextStep[] {
  return hackathons.flatMap((hackathon) => {
    const report = reports.find((item) => item.hackathon_id === hackathon.id);
    const step = report && stepFor(hackathon, report);
    return step ? [{ hackathonId: hackathon.id, hackathon: hackathon.title, ...step }] : [];
  });
}

function stepFor(hackathon: Hackathon, report: HackathonReport): { text: string; urgent: boolean } | null {
  if (hackathon.status === "completed") return null;
  if (!hackathon.active_rubric) return { text: "Approve a rubric", urgent: true };
  if (hackathon.status === "draft") return { text: "Open it for submissions", urgent: true };
  if (hackathon.submissions_open) return { text: "Submissions are coming in", urgent: false };
  if (report.evaluating + report.awaiting_verification > 0) return { text: "Watch the evaluation live", urgent: true };
  const waiting = report.awaiting_evaluations;
  if (waiting > 0) return { text: `Start the evaluation of ${waiting} ${waiting === 1 ? "project" : "projects"}`, urgent: true };
  const reviews = report.manual_review_required;
  if (reviews > 0) return { text: `${reviews} ${reviews === 1 ? "project waits" : "projects wait"} for a judge`, urgent: false };
  if (hackathon.status === "evaluating") return { text: "Release the results to the students", urgent: true };
  return null;
}

/** Every report row of every hackathon, with the title of its hackathon. */
export function allRows(hackathons: Hackathon[], reports: HackathonReport[]): (ReportRow & { hackathon_id: string; hackathon_title: string })[] {
  return reports.flatMap((report) => {
    const title = hackathons.find((item) => item.id === report.hackathon_id)?.title ?? "";
    return report.submissions.map((row) => ({ ...row, hackathon_id: report.hackathon_id, hackathon_title: title }));
  });
}

/** The mean of score strings, rounded to two decimals, or null without values. */
export function meanScore(values: string[]): string | null {
  if (values.length === 0) return null;
  const total = values.reduce((sum, value) => sum + thousandths(value), 0);
  return (Math.round(total / values.length / 10) / 100).toFixed(2);
}

/** Final results from the best to the last. Equal scores share a place: 1, 2, 2, 4. */
export function ranking(rows: ReportRow[]): { place: number; row: ReportRow }[] {
  const finals = rows.filter((row) => row.final_score !== null)
    .sort((a, b) => thousandths(b.final_score!) - thousandths(a.final_score!) || a.project_title.localeCompare(b.project_title));
  return finals.map((row) => ({ row, place: 1 + finals.filter((other) => thousandths(other.final_score!) > thousandths(row.final_score!)).length }));
}
