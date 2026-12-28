import { Steps } from "@/components/Steps";
import type { Submission, Team } from "@/types/api";

/** Where the team stands. Every step follows from stored data. */
export function ProgressSteps({ team, submission }: { team: Team | undefined; submission: Submission | undefined }) {
  const submitted = submission !== undefined && submission.status !== "draft" && submission.submitted_at !== null;
  return (
    <Steps label="Progress" steps={[
      { name: "Team", done: team !== undefined },
      { name: "Project", done: submission !== undefined },
      { name: "Files", done: (submission?.files.length ?? 0) > 0 },
      { name: "Handed in", done: submitted },
      { name: "Result", done: submission?.results_released ?? false },
    ]} />
  );
}
