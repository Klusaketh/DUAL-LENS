"use client";

import { CircleCheck, Save } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Alert, Button, Field, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import type { Submission } from "@/types/api";

/** Creates a draft, or changes an existing one. */
export function SubmissionForm({ hackathonId, submission, onChange }: {
  hackathonId: string;
  submission: Submission | undefined;
  onChange: () => Promise<void>;
}) {
  const { busy, error, run } = useAction();
  const [saved, setSaved] = useState(false);
  const [values, setValues] = useState({
    project_title: submission?.project_title ?? "",
    project_description: submission?.project_description ?? "",
    github_url: submission?.github_url ?? "",
    demo_url: submission?.demo_url ?? "",
    additional_info: submission?.additional_info ?? "",
    problem_statement: submission?.problem_statement ?? "",
    proposed_solution: submission?.proposed_solution ?? "",
    tech_stack: submission?.tech_stack ?? "",
  });

  const bind = (name: keyof typeof values) => ({
    className: inputStyle,
    value: values[name],
    onChange: (event: { target: { value: string } }) => {
      setSaved(false);
      setValues({ ...values, [name]: event.target.value });
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      if (submission) await api.patch(`/submissions/${submission.id}`, values);
      else await api.post("/submissions", { hackathon_id: hackathonId, ...values });
      setSaved(true);
      await onChange();
    });
  }

  return (
    <form method="post" onSubmit={submit} className="space-y-4">
      <Field label="Project name"><input {...bind("project_title")} required minLength={3} maxLength={200} /></Field>
      <Field label="Description" hint="What does the project do, and how? Up to 5000 characters.">
        <textarea {...bind("project_description")} rows={4} required maxLength={5000} />
      </Field>
      <Field label="Problem you address (optional)" hint="Which problem does your project solve, and for whom?">
        <textarea {...bind("problem_statement")} rows={3} maxLength={5000} />
      </Field>
      <Field label="Proposed solution (optional)" hint="How does your project solve it?">
        <textarea {...bind("proposed_solution")} rows={3} maxLength={5000} />
      </Field>
      <Field label="Tech stack (optional)" hint="For example: Python, FastAPI, React, PostgreSQL">
        <input {...bind("tech_stack")} maxLength={500} />
      </Field>
      <div className="grid gap-4 md:grid-cols-2">
        <Field label="GitHub URL (optional)" hint="A public repository. Its code is read once after the deadline, as evidence for both evaluators.">
          <input {...bind("github_url")} type="url" pattern="https://.+" />
        </Field>
        <Field label="Demo URL (optional)" hint="Only the organizer can open it. Judges are told whether the link answers. The AI evaluators do not see it.">
          <input {...bind("demo_url")} type="url" pattern="https://.+" />
        </Field>
      </div>
      <Field label="Additional information (optional)">
        <textarea {...bind("additional_info")} rows={2} maxLength={5000} />
      </Field>
      <Alert>{error}</Alert>
      <div className="flex items-center gap-3">
        <Button type="submit" look={submission ? "secondary" : "primary"} busy={busy}>
          {!busy && <Save aria-hidden className="size-4" />}
          {submission ? "Save changes" : "Create draft"}
        </Button>
        {saved && (
          <span role="status" className="flex animate-enter items-center gap-1.5 text-sm text-success-ink">
            <CircleCheck aria-hidden className="size-4" /> Saved
          </span>
        )}
      </div>
    </form>
  );
}
