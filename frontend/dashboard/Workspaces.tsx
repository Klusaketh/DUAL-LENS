"use client";

import { Building2, Check, UserCheck, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert, Badge, Button, Card, Empty, Field, inputStyle, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useApi } from "@/lib/hooks";

export interface Organization {
  id: string;
  name: string;
}

export interface Workspaces {
  /** For admins: students who want to organize hackathons. */
  requests?: (Organization & { email: string })[];
  /** For students and judges: open invitations to judge. */
  invitations?: (Organization & { event: string })[];
  /** For students: the own request waits for an admin. */
  pending?: boolean;
  /** For organizers. */
  spaces?: Organization[];
  events?: (Organization & { space: string | null })[];
}

export const useWorkspaces = () => useApi<Workspaces>("/workspaces");

/** Shown on the start page of students and judges while somebody waits for their answer. */
export function InvitationNotice() {
  const { user, refresh } = useAuth();
  const router = useRouter();
  const { data, reload } = useWorkspaces();
  const { busy, error, run } = useAction();
  if (!data?.invitations?.length) return null;

  const accept = (id: string) => run(async () => {
    await api.post(`/workspaces/invitations/${id}/accept`);
    await refresh(); // a new judge gets the judge role with the first invitation
    await reload();
    router.push("/evaluator");
  });

  return (
    <section aria-label="Invitations" className="space-y-3">
      {data.invitations.map((invitation) => (
        <div key={invitation.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-xl border border-warning/30 bg-human-bg px-5 py-4">
          <div className="flex min-w-0 items-start gap-3">
            <UserCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-human" />
            <div className="min-w-0">
              <p className="font-semibold">You are invited to judge {invitation.event}</p>
              <p className="mt-0.5 text-sm text-soft">
                {invitation.name} asks you to decide the projects that need a person.
                {user?.role === "student" && " Accepting turns this account into a judge account, so you can no longer take part as a student with it."}
              </p>
            </div>
          </div>
          <Button busy={busy} onClick={() => accept(invitation.id)}>Accept invitation</Button>
        </div>
      ))}
      <Alert>{error}</Alert>
    </section>
  );
}

/** For students: ask an admin for organizer access. */
export function OrganizerAccess() {
  const { data, error, reload } = useWorkspaces();
  const { busy, error: actionError, run } = useAction();
  if (!data) return error ? <Alert>{error}</Alert> : <Loading lines={2} />;
  return (
    <Card title="Organize your own hackathon" description="An admin checks every request before the account changes.">
      {data.pending ? <Alert look="info">Your request is waiting for an admin.</Alert> : (
        <form method="post" className="space-y-4" onSubmit={(event) => {
          event.preventDefault();
          const name = new FormData(event.currentTarget).get("name");
          void run(async () => { await api.post("/workspaces/requests", { name }); await reload(); });
        }}>
          <Field label="Your college or organization">
            <input className={inputStyle} name="name" minLength={2} maxLength={120} required />
          </Field>
          <Alert>{actionError}</Alert>
          <Button look="secondary" busy={busy} type="submit">Request organizer access</Button>
        </form>
      )}
    </Card>
  );
}

/** For organizers: the organizations whose name stands on certificates and invitations. */
export function Organizations() {
  const { data, error, reload } = useWorkspaces();
  const { busy, error: actionError, run } = useAction();
  const perform = (action: () => Promise<unknown>) => run(async () => { await action(); await reload(); });
  if (!data) return error ? <Alert>{error}</Alert> : <Loading lines={3} />;
  const spaces = data.spaces ?? [];
  const events = data.events ?? [];

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    void perform(async () => {
      await api.post("/workspaces", { name: new FormData(form).get("name") });
      form.reset();
    });
  }

  return (
    <Card title="Organizations" description="The name stands on certificates and in judge invitations. A hackathon belongs to one organization, and that cannot be changed later.">
      {spaces.length === 0 && <Empty icon={Building2}>Add your college or club first.</Empty>}
      <ul className="divide-y divide-line">
        {spaces.map((space) => {
          const own = events.filter((event) => event.space === space.id);
          return (
            <li key={space.id} className="py-3.5 first:pt-0">
              <p className="font-medium">{space.name}</p>
              <p className="mt-0.5 text-sm text-muted">{own.length ? own.map((event) => event.name).join(", ") : "No hackathon yet"}</p>
              <LinkForm events={events.filter((event) => !event.space)} busy={busy}
                onLink={(id) => perform(() => api.post(`/workspaces/${space.id}/events/${id}`))} />
            </li>
          );
        })}
      </ul>
      <form method="post" className="mt-2 flex flex-wrap items-end gap-2 border-t border-line pt-4" onSubmit={create}>
        <div className="min-w-0 flex-1 basis-56">
          <Field label="New organization"><input className={inputStyle} name="name" minLength={2} maxLength={120} required /></Field>
        </div>
        <Button look="secondary" busy={busy} type="submit" className="h-[2.375rem]">Add</Button>
      </form>
      <div className="mt-3"><Alert>{actionError}</Alert></div>
    </Card>
  );
}

function LinkForm({ events, busy, onLink }: { events: Organization[]; busy: boolean; onLink: (id: string) => void }) {
  const [selected, setSelected] = useState("");
  if (events.length === 0) return null;
  return (
    <div className="mt-2.5 flex flex-wrap items-center gap-2">
      <select aria-label="Hackathon to add" className={`${inputStyle} mt-0 w-auto min-w-0 flex-1 basis-48 py-1.5`} value={selected} onChange={(event) => setSelected(event.target.value)}>
        <option value="">Add a hackathon…</option>
        {events.map((event) => <option key={event.id} value={event.id}>{event.name}</option>)}
      </select>
      <Button look="secondary" size="sm" disabled={busy || !selected} onClick={() => { onLink(selected); setSelected(""); }}>Add hackathon</Button>
    </div>
  );
}

/** For admins: people who asked for organizer access. */
export function OrganizerRequests() {
  const { data, error, reload } = useWorkspaces();
  const { busy, error: actionError, run } = useAction();
  const requests = data?.requests ?? [];
  if (!error && requests.length === 0) return null;
  const decide = (id: string, decision: "approve" | "decline") =>
    run(async () => { await api.post(`/workspaces/requests/${id}/${decision}`); await reload(); });
  return (
    <Card title="Organizer requests" description="An organizer can create hackathons, invite judges and release results." actions={<Badge status="pending" text={`${requests.length} open`} />}>
      <Alert>{error ?? actionError}</Alert>
      <ul className="divide-y divide-line">
        {requests.map((request) => (
          <li key={request.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
            <div className="min-w-0"><p className="font-medium">{request.name}</p><p className="break-all text-sm text-muted">{request.email}</p></div>
            <div className="flex gap-2">
              <Button look="ghost" size="sm" disabled={busy} onClick={() => decide(request.id, "decline")}><X aria-hidden className="size-4" /> Decline</Button>
              <Button size="sm" disabled={busy} onClick={() => decide(request.id, "approve")}><Check aria-hidden className="size-4" /> Approve</Button>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
