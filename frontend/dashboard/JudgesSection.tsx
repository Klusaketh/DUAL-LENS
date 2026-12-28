"use client";

import { Copy, CopyCheck, UserPlus, Users } from "lucide-react";
import { useState } from "react";
import { Alert, Badge, Button, Card, Empty, Field, inputStyle, Loading } from "@/components/ui";
import { useWorkspaces } from "@/dashboard/Workspaces";
import { api } from "@/lib/api";
import { dateTime, initials } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Hackathon, Person } from "@/types/api";

export interface JudgeList {
  assigned: Person[];
  available: Person[];
}

interface Invitation {
  id: string;
  email: string;
  expires: string;
  state: "pending" | "accepted" | "expired";
}

/** The people who decide when the AI evaluations cannot be used automatically. */
export function JudgesSection({ hackathon, judges, onChange }: {
  hackathon: Hackathon;
  judges: { data: JudgeList | null; error: string | null };
  onChange: () => Promise<void>;
}) {
  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <Assigned hackathonId={hackathon.id} judges={judges} onChange={onChange} />
      {!hackathon.results_released_at && <Invitations hackathon={hackathon} />}
    </div>
  );
}

function Assigned({ hackathonId, judges: { data, error }, onChange }: {
  hackathonId: string;
  judges: { data: JudgeList | null; error: string | null };
  onChange: () => Promise<void>;
}) {
  const { busy, error: actionError, run } = useAction();
  const [selected, setSelected] = useState("");
  return (
    <Card title="Assigned judges" description="They see anonymous codes instead of team names.">
      <Alert>{error}</Alert>
      {!data && !error && <Loading lines={2} />}
      {data?.assigned.length === 0 && <Empty icon={Users}>Nobody is assigned yet. Projects that need a person would have to wait.</Empty>}
      <ul className="-my-1 divide-y divide-line text-sm">
        {data?.assigned.map((person) => (
          <li key={person.id} className="flex items-center gap-3 py-2.5">
            <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-human-bg text-xs font-semibold text-human">{initials(person.full_name)}</span>
            <span className="min-w-0"><span className="block font-medium">{person.full_name}</span><span className="block truncate text-xs text-muted">{person.email}</span></span>
          </li>
        ))}
      </ul>
      {data && data.available.length > 0 && (
        <div className="mt-4 flex flex-wrap items-end gap-2 border-t border-line pt-4">
          <div className="min-w-0 flex-1 basis-48">
            <Field label="Add a judge who has already worked with you">
              <select className={inputStyle} value={selected} onChange={(event) => setSelected(event.target.value)}>
                <option value="">Choose…</option>
                {data.available.map((person) => <option key={person.id} value={person.id}>{person.full_name} ({person.email})</option>)}
              </select>
            </Field>
          </div>
          <Button look="secondary" className="h-[2.375rem]" disabled={busy || !selected} onClick={() => run(async () => {
            await api.post(`/hackathons/${hackathonId}/evaluators`, { user_id: selected });
            setSelected("");
            await onChange();
          })}><UserPlus aria-hidden className="size-4" /> Add</Button>
        </div>
      )}
      <div className="mt-3"><Alert>{actionError}</Alert></div>
    </Card>
  );
}

function Invitations({ hackathon }: { hackathon: Hackathon }) {
  const spaces = useWorkspaces();
  const list = useApi<Invitation[]>(`/workspaces/events/${hackathon.id}/invitations`);
  const { busy, error, run } = useAction();
  const [copied, setCopied] = useState("");
  const linked = spaces.data?.events?.find((event) => event.id === hackathon.id)?.space;
  const choices = linked ? spaces.data?.spaces?.filter((space) => space.id === linked) : spaces.data?.spaces;
  const open = list.data?.filter((item) => item.state !== "accepted") ?? [];

  const text = (invitation: Invitation) =>
    `Hello,\n\nyou are invited to judge "${hackathon.title}" on Dual Lens.\n\n1. Open ${location.origin}/login\n`
    + `2. Create an account with this email address: ${invitation.email}\n3. Choose "I was invited as a judge" and accept the invitation.\n\n`
    + `The invitation is valid until ${dateTime(invitation.expires)}.`;

  const copy = (invitation: Invitation) => run(async () => {
    await navigator.clipboard.writeText(text(invitation));
    setCopied(invitation.id);
  });

  return (
    <Card title="Invite a judge" description="For everybody who has not judged for you before. Dual Lens does not send emails yet, so copy the invitation and send it yourself.">
      <form method="post" className="space-y-4" onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const values = new FormData(form);
        void run(async () => {
          const space = values.get("space") ?? (await api.post<{ id: string }>("/workspaces", { name: values.get("organization") })).id;
          await api.post(`/workspaces/${space}/invite`, { hackathon_id: hackathon.id, email: values.get("email") });
          form.reset();
          await Promise.all([list.reload(), spaces.reload()]);
        });
      }}>
        {choices?.length === 0 && (
          <Field label="Your college or organization" hint="The judge sees this name. It also stands on the certificates of this hackathon.">
            <input className={inputStyle} name="organization" minLength={2} maxLength={120} required />
          </Field>
        )}
        {choices && choices.length === 1 && <input type="hidden" name="space" value={choices[0].id} />}
        {choices && choices.length > 1 && (
          <Field label="Organization" hint="This hackathon then belongs to it for good.">
            <select className={inputStyle} name="space">{choices.map((space) => <option key={space.id} value={space.id}>{space.name}</option>)}</select>
          </Field>
        )}
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-0 flex-1 basis-52">
            <Field label="Email address of the judge"><input className={inputStyle} name="email" type="email" required autoComplete="off" /></Field>
          </div>
          <Button type="submit" busy={busy} disabled={!spaces.data} className="h-[2.375rem]">Create invitation</Button>
        </div>
      </form>
      <div className="mt-3"><Alert>{error ?? spaces.error ?? list.error}</Alert></div>
      {open.length > 0 && (
        <ul className="mt-4 divide-y divide-line border-t border-line text-sm">
          {open.map((invitation) => (
            <li key={invitation.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
              <span className="min-w-0 flex-1 basis-44">
                <span className="block truncate font-medium">{invitation.email}</span>
                <span className="block text-xs text-muted">{invitation.state === "expired" ? "Expired" : "Valid until"} {dateTime(invitation.expires)}</span>
              </span>
              {invitation.state === "expired" ? <Badge status="none" text="Expired" /> : (
                <Button look="secondary" size="sm" onClick={() => copy(invitation)}>
                  {copied === invitation.id ? <CopyCheck aria-hidden className="size-4 text-success" /> : <Copy aria-hidden className="size-4" />}
                  {copied === invitation.id ? "Copied" : "Copy invitation"}
                </Button>
              )}
              <Button look="danger" size="sm" disabled={busy} onClick={() => run(async () => {
                await api.delete(`/workspaces/invitations/${invitation.id}`);
                await list.reload();
              })}>{invitation.state === "expired" ? "Remove" : "Withdraw"}</Button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
