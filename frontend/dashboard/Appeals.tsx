"use client";

import { MessageSquareText } from "lucide-react";
import { Alert, Button, Card, Empty, Field, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import type { EventMetrics } from "@/types/api";

function MessageForm({ id, label, hint, action, onSent }: {
  id: string;
  label: string;
  hint: string;
  action: string;
  onSent: () => Promise<void>;
}) {
  const { busy, error, run } = useAction();
  return (
    <form method="post" className="space-y-3" onSubmit={(event) => {
      event.preventDefault();
      const message = new FormData(event.currentTarget).get("message");
      void run(async () => {
        await api.post(`/submissions/${id}/appeal`, { message });
        await onSent();
      });
    }}>
      <Field label={label} hint={hint}>
        <textarea className={inputStyle} name="message" required minLength={20} maxLength={3000} rows={4} />
      </Field>
      <Alert>{error}</Alert>
      <Button busy={busy} type="submit">{action}</Button>
    </form>
  );
}

/** For a team: ask one question about the released result, and read the answer. */
export function TeamAppeal({ submissionId }: { submissionId: string }) {
  const { data, error, reload } = useApi<{ reason?: string; response?: string }>(`/submissions/${submissionId}/appeal`);
  if (!data) return <Alert>{error}</Alert>;
  if (!data.reason) {
    return (
      <details className="text-sm">
        <summary className="w-fit text-soft">Do you think something is wrong? <span className="font-medium text-ink underline underline-offset-4">Send an appeal</span></summary>
        <div className="mt-4 max-w-2xl">
          <MessageForm id={submissionId} label="What should the organizer check?" action="Send appeal" onSent={reload}
            hint="Name the criterion and where your documents show it. A team can send one appeal. The score itself stays locked." />
        </div>
      </details>
    );
  }
  return (
    <dl className="max-w-2xl space-y-4 text-sm">
      <div><dt className="font-medium">Your appeal</dt><dd className="mt-1 whitespace-pre-wrap break-words text-soft">{data.reason}</dd></div>
      <div><dt className="font-medium">Answer of the organizer</dt><dd className="mt-1 whitespace-pre-wrap break-words text-soft">{data.response || "Not answered yet."}</dd></div>
    </dl>
  );
}

/** For the organizer: the appeals that still need an answer. */
export function AppealsSection({ appeals, onAnswered }: { appeals: EventMetrics["appeals"]; onAnswered: () => Promise<void> }) {
  if (appeals.length === 0) {
    return <Card><Empty icon={MessageSquareText} title="No open appeals">After the release, a team can ask one question about its result. It appears here.</Empty></Card>;
  }
  return (
    <div className="space-y-6">
      {appeals.map((appeal) => (
        <Card key={appeal.id} title={appeal.title}>
          <p className="mb-5 max-w-3xl whitespace-pre-wrap break-words border-l-2 border-warning pl-4 text-sm leading-relaxed text-soft">{appeal.reason}</p>
          <div className="max-w-2xl">
            <MessageForm id={appeal.id} label="Your answer to the team" action="Send answer" onSent={onAnswered}
              hint="Explain what you checked. The team sees this text. The score stays locked." />
          </div>
        </Card>
      ))}
    </div>
  );
}
