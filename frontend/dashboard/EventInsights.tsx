"use client";

import { useState } from "react";
import { Alert, Button, Card, Field, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import { providerName, reasonText } from "@/lib/format";
import type { HackathonReport } from "@/types/api";

interface Metrics {
  comparable: number;
  agreed: number;
  agreement_percent: string | null;
  models: {model:string; estimated_usd:string|null; provider:string; attempts:number; input:number|null; output:number|null; average_ms:number|null}[];
  flags: Record<string, number>;
  appeals: {id:string; title:string; reason:string}[];
}

function Reply({ id, label, reload }: {id:string; label:string; reload:()=>Promise<void>}) {
  const {busy,error,run} = useAction();
  return <form className="mt-4 space-y-3" onSubmit={event => {
    event.preventDefault();
    const message = new FormData(event.currentTarget).get("message");
    void run(async () => {
      await api.post("/submissions/"+id+"/appeal", {message});
      await reload();
    });
  }}>
    <Field label={label} hint="20–3000 characters. The official score stays unchanged.">
      <textarea className={inputStyle} name="message" required minLength={20} maxLength={3000} rows={3} />
    </Field>
    <Alert>{error}</Alert>
    <Button busy={busy} type="submit">Submit</Button>
  </form>;
}

export function Appeal({ id }: {id:string}) {
  const {data,error,reload} = useApi<{reason?:string; response?:string}>("/submissions/"+id+"/appeal");
  return <details className="mt-5 border-t border-line pt-4 text-sm print:hidden">
    <summary className="cursor-pointer font-medium">Result appeal</summary>
    <Alert>{error}</Alert>
    {data?.reason ? <div className="mt-3 space-y-2 break-words">
      <p>Your team’s request · {data.reason}</p>
      <p>Organizer · {data.response || "Awaiting response"}</p>
    </div> : data && <Reply id={id} label="Describe the issue and cite evidence. One appeal per team." reload={reload} />}
  </details>;
}

export function EventInsights({ report }: {report:HackathonReport}) {
  const {data,error,reload} = useApi<Metrics>("/reports/hackathons/"+report.hackathon_id+"/metrics");
  const [compare, setCompare] = useState(false);
  const similarity = useApi<{left:string;right:string;text:number;code:number|null}[]>(
    compare ? "/reports/hackathons/"+report.hackathon_id+"/similarity" : null);
  const ranked = report.submissions.filter(row => row.final_score !== null)
    .sort((a,b) => b.final_score!.localeCompare(a.final_score!, "en", {numeric:true}));
  return <Card title="Evaluation insights" actions={<Button look="secondary" onClick={() => void reload()}>Refresh</Button>}>
    <Alert>{error}</Alert>
    {data && <div className="space-y-4 text-sm">
      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <p className="text-muted">Within score threshold</p>
          <strong className="text-xl">{data.agreement_percent ? data.agreement_percent+"%" : "No pairs yet"}</strong>
          <p>{data.agreed} of {data.comparable} comparable pairs</p>
        </div>
        {data.models.map(m => <div key={m.provider+"/"+m.model}>
          <p className="text-muted">{providerName(m.provider)} · {m.attempts} attempts</p>
          <p>Input {m.input ?? "—"} · Output {m.output ?? "—"} tokens</p>
          <p className="break-all">{m.model}</p>
          <p>Estimated usage cost {m.estimated_usd === null ? "unavailable" : "$"+m.estimated_usd}</p>
          <p>Mean latency {m.average_ms ?? "—"} ms</p>
        </div>)}
      </div>
      {Object.entries(data.flags).map(([reason,n]) => <p key={reason}>{reasonText(reason)} · {n}</p>)}
      <details>
        <summary className="cursor-pointer font-medium">Leaderboard · {ranked.length} finalized projects</summary>
        {ranked.map(row => <div key={row.submission_id} className="flex justify-between gap-4 border-b border-line py-2">
          <span>{row.project_title} · {row.team_name}</span><strong>{row.final_score}</strong>
        </div>)}
      </details>
      <details onToggle={event => setCompare(event.currentTarget.open)}>
        <summary className="cursor-pointer font-medium">Compare submitted projects</summary>
        <p className="my-2 text-muted">Top ten pairs in this event. Shared templates may inflate overlap. Investigate before drawing conclusions. Scores are unaffected.</p>
        <Alert>{similarity.error}</Alert>
        {similarity.data?.length === 0 && <p>At least two submitted projects are needed.</p>}
        {similarity.data?.map((pair,i) => <p key={i} className="border-t border-line py-2">
          {pair.left} / {pair.right} · Text {pair.text}% · Code {pair.code === null ? "unavailable" : pair.code+"%"}
        </p>)}
      </details>
      {data.appeals.map(a => <details key={a.id}>
        <summary className="cursor-pointer font-medium">Open appeal · {a.title}</summary>
        <p className="mt-3 break-words">{a.reason}</p>
        <Reply id={a.id} label="Explain your decision to the team" reload={reload} />
      </details>)}
    </div>}
  </Card>;
}
