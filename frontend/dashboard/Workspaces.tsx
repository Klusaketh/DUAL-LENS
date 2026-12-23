"use client";

import { useState } from "react";
import { Alert, Button, Card, Field, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useApi } from "@/lib/hooks";

interface Item { id: string; name: string }
interface Overview {
  requests?: (Item & {email:string})[];
  invitations?: (Item & {event:string})[];
  pending?: boolean;
  spaces?: Item[];
  events?: (Item & {space:string|null})[];
}

export function Workspaces() {
  const { user } = useAuth();
  const {data, error, reload} = useApi<Overview>("/workspaces");
  const action = useAction();
  const [selected, select] = useState("");
  const [notice, notify] = useState("");
  const space = selected || data?.spaces?.[0]?.id;
  const organizer = user?.role === "organizer";
  function send(path:string, body:unknown, message:string) {
    notify("");
    void action.run(async () => {
      await api.post("/workspaces" + path, body);
      await reload();
      notify(message);
    });
  }
  return <Card title="Organizations" description="Manage organizer access and judge invitations.">
    <div className="space-y-4">
      <Alert>{error || action.error}</Alert>
      {notice && <Alert look="info">{notice}</Alert>}
      {data?.requests?.length === 0 && <p>No pending organizer requests.</p>}
      {data?.requests?.map(r => <div key={r.id} className="space-y-2">
        <p>{r.name} · {r.email}</p>
        {["approve","decline"].map(choice => <Button key={choice} busy={action.busy} look="secondary"
          onClick={() => send("/requests/"+r.id+"/"+choice, {}, "Request reviewed.")}>{choice}</Button>)}
      </div>)}
      {data?.pending && <p>Waiting for administrator approval.</p>}
      {data && !data.pending && (organizer || user?.role === "student") &&
        <form className="space-y-2" onSubmit={event => {
          event.preventDefault();
          const name = new FormData(event.currentTarget).get("name");
          send(organizer ? "" : "/requests", {name}, organizer ? "Workspace created." : "Request sent.");
        }}>
          <Field label="Organization name"><input className={inputStyle} name="name" minLength={2} maxLength={120} required /></Field>
          <Button busy={action.busy} type="submit">{organizer ? "Create workspace" : "Request organizer access"}</Button>
        </form>}
      {space && data?.events?.some(event => !event.space) && <div className="space-y-2">
        <p className="text-sm">Link events to {data.spaces?.find(s => s.id === space)?.name} for certificate branding. Links are permanent.</p>
        {data.events.filter(event => !event.space).map(event =>
          <Button key={event.id} look="secondary" busy={action.busy} onClick={() =>
            send("/"+space+"/events/"+event.id, {}, "Event linked.")}>Link {event.name}</Button>)}
      </div>}
      {space && <form className="space-y-3" onSubmit={event => {
        event.preventDefault();
        send("/"+space+"/invite", Object.fromEntries(new FormData(event.currentTarget)), "Invitation available in Settings for seven days.");
      }}>
        <Field label="Workspace"><select className={inputStyle} value={space} onChange={e => select(e.target.value)}>
          {data?.spaces?.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select></Field>
        <Field label="Hackathon" hint="Sending the first invitation links this event to the selected workspace.">
          <select className={inputStyle} name="hackathon_id" required key={space}>
            {data?.events?.filter(e => !e.space || e.space === space).map(e => <option key={e.id} value={e.id}>{e.name}</option>)}
          </select>
        </Field>
        <Field label="Judge email" hint="The judge needs an evaluator account. Invitations appear in the app.">
          <input name="email" type="email" required className={inputStyle} />
        </Field>
        <Button busy={action.busy} type="submit">Invite judge</Button>
      </form>}
      {data?.invitations?.map(i => <div key={i.id}>
        <p>{i.name} · {i.event}</p>
        {user?.role === "evaluator" ? <Button busy={action.busy} onClick={() => send("/invitations/"+i.id+"/accept", {}, "Event added to your assignments.")}>Accept invitation</Button>
          : <p>Administrator approval for the evaluator role is required.</p>}
      </div>)}
      {user?.role === "evaluator" && !data?.invitations?.length && <p>No pending invitations.</p>}
    </div>
  </Card>;
}
