"use client";

import { UserPlus, Users } from "lucide-react";
import { useState } from "react";
import { Alert, Button, Card, Empty, inputStyle, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import type { Person } from "@/types/api";

/** People who decide when the AI evaluations cannot be used automatically. */
export function EvaluatorSection({ hackathonId }: { hackathonId: string }) {
  const path = `/hackathons/${hackathonId}/evaluators`;
  const { data, error, reload } = useApi<{ assigned: Person[]; available: Person[] }>(path);
  const { busy, error: actionError, run } = useAction();
  const [selected, setSelected] = useState("");

  return (
    <Card title="Human evaluators" description="They decide when the two AI evaluators cannot.">
      <Alert>{error}</Alert>
      {!data && !error && <Loading lines={2} />}
      {data?.assigned.length === 0 && <Empty icon={Users}>Nobody is assigned. Cases for a human would have to wait.</Empty>}
      <ul className="-my-1 divide-y divide-line text-sm">
        {data?.assigned.map((person) => (
          <li key={person.id} className="flex items-center gap-3 py-2.5">
            <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-eval-b-bg text-xs font-semibold text-eval-b">
              {person.full_name.split(" ").map((part) => part[0]).slice(0, 2).join("")}
            </span>
            <span className="min-w-0">
              <span className="block font-medium">{person.full_name}</span>
              <span className="block truncate text-xs text-muted">{person.email}</span>
            </span>
          </li>
        ))}
      </ul>
      {data && data.available.length > 0 && (
        <div className="mt-4 flex flex-wrap items-end gap-2 border-t border-line pt-4">
          <label className="min-w-0 flex-1 basis-48 text-sm font-medium">
            Assign an evaluator
            <select className={inputStyle} value={selected} onChange={(event) => setSelected(event.target.value)}>
              <option value="">Choose…</option>
              {data.available.map((person) => (
                <option key={person.id} value={person.id}>{person.full_name} ({person.email})</option>
              ))}
            </select>
          </label>
          <Button
            look="secondary"
            disabled={busy || !selected}
            onClick={() => run(async () => {
              await api.post(path, { user_id: selected });
              setSelected("");
              await reload();
            })}
          >
            <UserPlus aria-hidden className="size-4" /> Assign
          </Button>
        </div>
      )}
      <div className="mt-3"><Alert>{actionError}</Alert></div>
    </Card>
  );
}
