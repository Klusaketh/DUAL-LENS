// Where a hackathon stands, from the first rubric to the released results. Pure functions:
// every step follows from what the server has stored, so the page can never promise too much.

import type { Hackathon, HackathonReport } from "@/types/api";

export type StageKey = "rubric" | "teams" | "links" | "evaluation" | "review" | "release";
export type StageAction =
  | "approve_rubric" | "open" | "close" | "read_links" | "start" | "assign_judge" | "release" | "ranking" | null;

export interface Stage {
  key: StageKey;
  name: string;
  detail: string;
  done: boolean;
}

export interface EventProgress {
  stages: Stage[];
  /** The first stage that is not finished, or null after the release. */
  current: StageKey | null;
  title: string;
  help: string;
  action: StageAction;
}

export const count = (number: number, one: string, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;

/** Projects whose GitHub or demo link can still be read before the evaluation. */
export function unreadLinks(report: HackathonReport) {
  return report.submissions.filter((row) => row.status === "awaiting_evaluations" && row.has_links && !row.links_captured);
}

export function eventProgress(hackathon: Hackathon, report: HackathonReport, judges: number | null): EventProgress {
  // "failed" means that a draft was never handed in (see the state machine of the backend).
  const handedIn = report.total_submissions - report.draft - report.failed;
  const running = report.evaluating + report.awaiting_verification;
  const waiting = report.awaiting_evaluations;
  const forJudges = report.manual_review_required;
  const unread = unreadLinks(report).length;
  const withLinks = report.submissions.filter((row) => row.has_links && row.status !== "draft").length;
  const closed = hackathon.status !== "draft" && !hackathon.submissions_open;
  const released = hackathon.results_released_at !== null;
  const evaluated = closed && waiting + running === 0 && report.draft === 0 && handedIn > 0;

  const stages: Stage[] = [
    {
      key: "rubric", name: "Rubric", done: hackathon.active_rubric !== null,
      detail: hackathon.active_rubric ? `Version ${hackathon.active_rubric.version}` : "Not approved",
    },
    { key: "teams", name: "Submissions", done: closed, detail: `${handedIn} of ${report.total_submissions} handed in` },
    {
      key: "links", name: "Project links", done: closed && unread === 0,
      detail: withLinks === 0 ? "No links" : unread > 0 ? `${unread} not read` : `${withLinks} with links`,
    },
    {
      key: "evaluation", name: "AI evaluation", done: evaluated,
      detail: running > 0 ? `${running} running` : waiting > 0 ? `${waiting} waiting` : evaluated ? "Finished" : "Not started",
    },
    {
      key: "review", name: "Judges", done: evaluated && forJudges === 0,
      detail: forJudges > 0 ? `${forJudges} to decide` : report.manually_finalized > 0 ? `${report.manually_finalized} decided` : evaluated ? "None needed" : "If needed",
    },
    { key: "release", name: "Results", done: released, detail: released ? "Released" : "Not released" },
  ];
  const current = released ? null : stages.find((stage) => !stage.done)?.key ?? null;
  return { stages, current, ...nextStep() };

  function nextStep(): Pick<EventProgress, "title" | "help" | "action"> {
    switch (current) {
      case null:
        return { title: "The results are released", help: "Every team sees its own result and can print it.", action: "ranking" };
      case "rubric":
        return { title: "Approve a rubric", help: "Both AI evaluators and every judge score with exactly this rubric.", action: "approve_rubric" };
      case "teams":
        return hackathon.status === "draft"
          ? { title: "Open the hackathon", help: "Students see it and can form teams as soon as it is open.", action: "open" }
          : { title: "Teams are handing in", help: `${handedIn} of ${report.total_submissions} projects are handed in. The evaluation can start after the deadline.`, action: "close" };
      case "links":
        return {
          title: `Read the links of ${count(unread, "project")}`,
          help: "The code on GitHub becomes evidence for both evaluators. A project with an unread GitHub link always goes to a judge.",
          action: "read_links",
        };
      case "evaluation":
        if (running > 0) return { title: "Both AI evaluators are reading", help: `${count(running, "project")} left. This page updates by itself.`, action: null };
        if (waiting > 0) return { title: "Start the evaluation", help: `${count(waiting, "project is", "projects are")} ready. Each one is read by two AI evaluators that never see each other's answer.`, action: "start" };
        if (handedIn > 0) return { title: `Close ${count(report.draft, "unfinished draft")}`, help: "These teams did not hand in before the deadline. They get no evaluation and no marks.", action: "start" };
        return { title: "Nothing to evaluate", help: "No project was handed in before the deadline.", action: null };
      case "review":
        return judges === 0
          ? { title: `${count(forJudges, "project needs", "projects need")} a judge`, help: "Nobody is assigned to this hackathon yet, so these projects cannot be decided.", action: "assign_judge" }
          : { title: `${count(forJudges, "project waits", "projects wait")} for a judge`, help: "The AI results could not be used automatically. The results can be released after the last decision.", action: null };
      case "release":
        return { title: "Release the results", help: "Every project has its final result. Teams see it only after the release.", action: "release" };
    }
  }
}
