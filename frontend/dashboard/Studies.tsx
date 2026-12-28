"use client";

import { useRef, useState } from "react";
import { Alert, Button, Card, Field, inputStyle, Loading, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, score } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Review, StudyReading } from "@/types/api";

export function Advisory({ review }: { review: Review }) {
  const [result, setResult] = useState(review.advisory?.[0]);
  const { busy, run, error } = useAction();
  if (!review.advisory_available || (!review.can_finalize && !result)) return null;
  return (
    <Card title="Evaluator C · advisory demo" description="An independent scripted example using the frozen submission. It cannot change a decision or fill in your marks.">
      {result ? <div className="space-y-3 text-sm">
        <p className="font-semibold">{result.total === null ? "No valid opinion available." : `Advisory total · ${score(result.total)} / 100`}</p>
        <div className="grid gap-2 sm:grid-cols-3">
          {result.criteria.map(item => <div key={item.criterion} className="flex justify-between gap-3 rounded-lg bg-subtle p-3">
            {review.rubric.criteria.find(c => c.criterion_key === item.criterion)?.name}
            <strong>{score(item.score)}</strong></div>)}
        </div>
      </div> : <Button look="secondary" busy={busy} onClick={() => run(async () => {
        const rows = await api.post<StudyReading[]>(`/studies/reviews/${review.review_id}`, {}, crypto.randomUUID());
        setResult(rows[0]);
      })}>Show third opinion</Button>}
      <Alert>{error}</Alert>
    </Card>
  );
}

type History = {enabled: boolean; estimate_usd: string | null; trials: {number: number; readings: StudyReading[]}[]};

export function Consistency({ id }: { id: string }) {
  const path = `/studies/submissions/${id}`;
  const { data, error, reload } = useApi<History>(path);
  const task = useAction();
  const key = useRef<string | null>(null);
  if (!data) return error ? <Alert>{error}</Alert> : <Loading />;
  return (
    <details className="rounded-xl border border-line bg-surface p-5 shadow-card">
      <summary className="text-sm font-semibold">Consistency checks · {data.trials.length} of 5 repeats</summary>
      {!data.enabled ? <p className="mt-3 text-sm">Live repeats are disabled. Cost unavailable.</p> : <>
        <p className="my-3 text-sm text-soft">Scripted repeats use the same frozen input. Estimated cost USD {data.estimate_usd}. Official results stay unchanged.</p>
        {data.trials.length > 0 && <Table head={["Run", "Evaluator A", "Evaluator B"]}>
          {data.trials.map(t => <tr key={t.number}><td>{t.number}</td>
            {t.readings.map(r => <td key={r.slot}>{r.total === null ? "Unavailable" : score(r.total)}</td>)}</tr>)}
        </Table>}
        <Button className="mt-3" look="secondary" disabled={data.trials.length >= 5} busy={task.busy} onClick={() => task.run(async () => {
          key.current ??= crypto.randomUUID();
          await api.post(path, {}, key.current);
          key.current = null;
          await reload();
        })}>Run a scripted repeat</Button>
        <Alert>{task.error}</Alert>
      </>}
    </details>
  );
}

type Options = {
  choices: Record<"A" | "B", string[]>; locked: boolean; model_a: string; model_b: string; mode: string;
  prices: {slot: string; model: string; incoming: string; outgoing: string; valid_from: string}[];
};

export function ModelSettings({ events }: { events: {id: string; title: string}[] }) {
  const [id, select] = useState(events[0].id);
  return (
    <details className="rounded-xl border border-line bg-surface p-5 shadow-card">
      <summary className="font-semibold">Evaluator settings and prices</summary>
      <div className="mt-5 space-y-4">
        <Field label="Hackathon">
          <select aria-label="Hackathon for model settings" className={inputStyle} value={id} onChange={event => select(event.target.value)}>
            {events.map(h => <option key={h.id} value={h.id}>{h.title}</option>)}
          </select>
        </Field>
        <EventOptions key={id} id={id}/>
      </div>
    </details>
  );
}

function EventOptions({ id }: { id: string }) {
  const path = `/studies/events/${id}`;
  const { data, error, reload } = useApi<Options>(path);
  const [notice, message] = useState("");
  const task = useAction();
  if (!data) return error ? <Alert>{error}</Alert> : <Loading/>;
  const modelName = (value: string) => value.startsWith("mock-") ? "Scripted demo" : value;
  return (
    <>
      <p className="text-sm text-muted">{data.locked ? "The first job locked this event’s models." : "The event’s first job locks both selections."}</p>
      <form method="post" className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={event => {
        event.preventDefault();
        const body = Object.fromEntries(new FormData(event.currentTarget));
        message("");
        void task.run(async () => { await api.put(path,body); await reload(); message("Model selection saved."); });
      }}>
        {(["A","B"] as const).map(slot => <Field key={slot} label={`Evaluator ${slot}`}>
          <select disabled={data.locked} name={slot==="A" ? "model_a" : "model_b"} className={inputStyle}
            defaultValue={slot==="A" ? data.model_a : data.model_b}>
            {data.choices[slot].map(v => <option value={v} key={v}>{modelName(v)}</option>)}
          </select>
        </Field>)}
        <Button disabled={data.locked} busy={task.busy} type="submit">Save models</Button>
      </form>
      <p className="text-sm text-muted">Prices apply to future calls across all events, in USD per million tokens. Demo models have no billable calls.</p>
      <form method="post" className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={event => {
        event.preventDefault();
        const raw = new FormData(event.currentTarget);
        const choice = String(raw.get("choice"));
        const body = {slot:choice[0], model:choice.slice(1), incoming:raw.get("incoming"), outgoing:raw.get("outgoing")};
        message("");
        void task.run(async () => { await api.post("/studies/prices",body); await reload(); message("Price recorded."); });
      }}>
        <Field label="Model"><select name="choice" className={inputStyle}>
          {(["A","B"] as const).flatMap(slot => data.choices[slot].map(model =>
            <option key={slot+model} value={slot+model}>{slot} · {modelName(model)}</option>))}
        </select></Field>
        <Field label="Input price"><input name="incoming" className={inputStyle} type="number" min="0" step="0.000001" required /></Field>
        <Field label="Output price"><input name="outgoing" className={inputStyle} type="number" min="0" step="0.000001" required /></Field>
        <Button look="secondary" type="submit" busy={task.busy}>Record price</Button>
      </form>
      <Alert>{task.error}</Alert>
      <span role="status" className="text-sm text-success-ink">{notice}</span>
      {data.prices.length > 0 && <Table head={["Evaluator", "Model", "Input", "Output", "Effective from"]}>
        {data.prices.map((r,i) => <tr key={i}><td>{r.slot}</td><td>{modelName(r.model)}</td><td>{r.incoming}</td>
          <td>{r.outgoing}</td><td>{dateTime(r.valid_from)}</td></tr>)}
      </Table>}
    </>
  );
}
