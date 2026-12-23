"use client";

import { Workspaces } from "@/dashboard/Workspaces";
import { LogOut } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Alert, Badge, Button, Card, Field, inputStyle, PageHeader, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { RequireRole, useAuth } from "@/lib/auth";
import { label } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Health, User } from "@/types/api";

export default function SettingsPage() {
  return (
    <RequireRole roles={["student", "organizer", "evaluator", "admin"]}>
      <PageHeader title="Settings" description="Your profile, your session and the state of the system." />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <Profile />
          <Workspaces /><Session />
        </div>
        <SystemStatus />
      </div>
    </RequireRole>
  );
}

function Profile() {
  const { user, refresh } = useAuth();
  const [name, setName] = useState(user?.full_name ?? "");
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await api.patch<User>("/users/me", { full_name: name });
      await refresh();
      setSaved(true);
    });
  }

  return (
    <Card title="Profile" description="Your name is shown in reviews and in the audit log.">
      <form onSubmit={submit} className="space-y-4">
        <Field label="Full name">
          <input className={inputStyle} required maxLength={120} value={name}
            onChange={(event) => { setName(event.target.value); setSaved(false); }} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email" hint="The email address cannot be changed here.">
            <input className={inputStyle} value={user?.email ?? ""} disabled />
          </Field>
          <Field label="Role" hint="Only an admin can change roles.">
            <input className={inputStyle} value={label(user?.role ?? "")} disabled />
          </Field>
        </div>
        <Alert>{error}</Alert>
        {saved && <Alert look="success">Your name was saved.</Alert>}
        <Button type="submit" busy={busy} disabled={name.trim() === user?.full_name}>Save changes</Button>
      </form>
    </Card>
  );
}

function Session() {
  const { logout } = useAuth();
  return (
    <Card title="Session" description="Every browser tab has its own login, so several roles can be open at the same time.">
      <Button look="secondary" onClick={logout}><LogOut aria-hidden className="size-4" /> Log out of this tab</Button>
    </Card>
  );
}

/** Read from the server. API keys stay on the server and are never shown, only whether they exist. */
function SystemStatus() {
  const { data, error } = useApi<Health>("/health");
  const rows: [string, React.ReactNode][] = data ? [
    ["API", <Badge key="api" status={data.status === "ok" ? "valid" : "failed"} text={data.status === "ok" ? "Online" : data.status} />],
    ["Database", <Badge key="db" status={data.database === "ok" ? "valid" : "failed"} text={data.database === "ok" ? "Connected" : data.database} />],
    ["AI mode", <Badge key="mode" status={data.ai_mode === "real" ? "valid" : "pending"} text={data.ai_mode === "real" ? "Real AI models" : "Mock (scripted answers)"} />],
    ["Evaluator A · OpenAI", <Configured key="a" value={data.providers_configured.openai} />],
    ["Evaluator B · Anthropic", <Configured key="b" value={data.providers_configured.anthropic} />],
  ] : [];
  return (
    <Card title="System status" description="API keys are stored only on the server. They are never shown here.">
      <Alert>{error}</Alert>
      {!data && !error && <Skeleton className="h-40" />}
      {data && (
        <dl className="-my-2 divide-y divide-line text-sm">
          {rows.map(([name, value]) => (
            <div key={name} className="flex items-center justify-between gap-4 py-2.5">
              <dt className="text-soft">{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="mt-5 border-t border-line pt-4 text-xs text-muted">Dual Lens prototype</p>
    </Card>
  );
}

function Configured({ value }: { value: boolean }) {
  return <span className={`text-sm font-medium ${value ? "text-success-ink" : "text-muted"}`}>{value ? "Key configured" : "No key"}</span>;
}
