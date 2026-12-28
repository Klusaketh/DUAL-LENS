"use client";

import { Plus, Trash2 } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, Field, inputStyle } from "@/components/ui";
import { WeightBar } from "@/dashboard/WeightBar";
import { api } from "@/lib/api";
import { score, sumScores } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { Rubric } from "@/types/api";

interface Row {
  id: string; // only for React
  name: string;
  max_score: string;
  description: string;
  evaluation_guidance: string;
}

const emptyRow = (): Row => ({
  id: crypto.randomUUID(), name: "", max_score: "", description: "", evaluation_guidance: "",
});

/** "Problem Relevance" -> "problem_relevance" */
function keyFrom(name: string): string {
  const key = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 45);
  return /^[a-z]./.test(key) ? key : `c_${key}`;
}

export function RubricEditor({ hackathonId, draft, startFrom, onSaved, onCancel }: {
  hackathonId: string;
  draft: Rubric | null; // null: save as a new version
  startFrom: Rubric | undefined;
  onSaved: () => Promise<void>;
  onCancel: () => void;
}) {
  const { busy, error, run } = useAction();
  const [title, setTitle] = useState(startFrom?.title ?? "");
  const [rows, setRows] = useState<Row[]>(
    () => startFrom?.criteria.map((item) => ({ ...item, max_score: score(item.max_score) })) ?? [emptyRow()],
  );
  const { user } = useAuth();
  const cacheKey = ["rubric", user?.id, hackathonId, draft?.id ?? "new", startFrom?.updated_at].join("/");
  const [initialized, setInitialized] = useState(false);
  const [notice, setNotice] = useState("");
  useEffect(() => {
    try {
      const stored = sessionStorage.getItem(cacheKey);
      if (stored) {
        const saved = JSON.parse(stored);
        if (Array.isArray(saved.rows) && typeof saved.title === "string") {
          setTitle(saved.title);
          setRows(saved.rows);
          setNotice("Recovered a draft from this tab.");
        }
      }
    } catch { setNotice("Local recovery unavailable."); }
    setInitialized(true);
  }, [cacheKey]);
  useEffect(() => {
    if (!initialized) return;
    try { sessionStorage.setItem(cacheKey, JSON.stringify({title, rows})); }
    catch { setNotice("Local recovery unavailable."); }
  }, [cacheKey, initialized, title, rows]);
  const total = sumScores(rows.map((row) => row.max_score));
  const change = (id: string, name: keyof Row, value: string) =>
    setRows(rows.map((row) => (row.id === id ? { ...row, [name]: value } : row)));

  function submit(event: FormEvent) {
    event.preventDefault();
    const body = {
      title,
      criteria: rows.map((row) => ({
        criterion_key: keyFrom(row.name),
        name: row.name,
        max_score: row.max_score,
        description: row.description,
        evaluation_guidance: row.evaluation_guidance,
      })),
    };
    void run(async () => {
      if (draft) await api.patch(`/rubrics/${draft.id}`, body, draft.updated_at);
      else await api.post(`/hackathons/${hackathonId}/rubrics`, body);
      sessionStorage.removeItem(cacheKey);
      await onSaved();
    });
  }

  return (
    <form method="post" onSubmit={submit} className="space-y-5" onKeyDown={event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (!busy) event.currentTarget.requestSubmit();
      }
    }}>
      <p className="text-xs text-muted">{notice || "Draft kept in this tab. Save to share changes."}</p>
      <Field label="Rubric title">
        <input className={inputStyle} required value={title} onChange={(event) => setTitle(event.target.value)} />
      </Field>
      {rows.map((row, index) => (
        <fieldset key={row.id} className="relative animate-enter space-y-4 rounded-xl border border-line bg-canvas p-4 sm:p-5">
          <legend className="sr-only">Criterion {index + 1}</legend>
          <p aria-hidden className="text-[0.8125rem] font-semibold text-muted">Criterion {index + 1}</p>
          <div className="grid gap-3 sm:grid-cols-[1fr_8rem]">
            <Field label="Name">
              <input className={inputStyle} required maxLength={120} value={row.name}
                onChange={(event) => change(row.id, "name", event.target.value)} />
            </Field>
            <Field label="Maximum">
              <input className={inputStyle} type="number" min={0.5} max={100} step={0.5} required value={row.max_score}
                onChange={(event) => change(row.id, "max_score", event.target.value)} />
            </Field>
          </div>
          <Field label="What is measured">
            <input className={inputStyle} required maxLength={2000} value={row.description}
              onChange={(event) => change(row.id, "description", event.target.value)} />
          </Field>
          <Field label="Guidance for the evaluators">
            <textarea className={inputStyle} rows={2} required maxLength={4000} value={row.evaluation_guidance}
              onChange={(event) => change(row.id, "evaluation_guidance", event.target.value)} />
          </Field>
          {rows.length > 1 && (
            <Button look="danger" size="sm" className="absolute right-3 top-3 px-2" aria-label={`Remove criterion ${index + 1}`}
              onClick={() => setRows(rows.filter((item) => item.id !== row.id))}>
              <Trash2 aria-hidden className="size-4" />
            </Button>
          )}
        </fieldset>
      ))}
      <Button look="secondary" onClick={() => setRows([...rows, emptyRow()])}><Plus aria-hidden className="size-4" /> Add criterion</Button>
      <div className="space-y-3 rounded-xl border border-line p-4 sm:p-5">
        <p className={`text-sm font-medium ${total === "100" ? "text-success-ink" : "text-warning-ink"}`}>
          Total of the maximum marks: {total} of 100{total === "100" ? "" : " (must be exactly 100 to approve)"}
        </p>
        <WeightBar criteria={rows} />
      </div>
      <Alert>{error}</Alert>
      <div className="flex gap-2 border-t border-line pt-5">
        <Button type="submit" busy={busy}>Save draft</Button>
        <Button look="secondary" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}
