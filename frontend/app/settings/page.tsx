"use client";

import { Download, LogOut, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { ConfirmDialog, Dialog } from "@/components/Dialog";
import { FactorSetup } from "@/components/SecondFactor";
import { Alert, Badge, Button, Card, Field, inputStyle, linkStyle, Loading, PageHeader, Skeleton } from "@/components/ui";
import { OrganizerAccess, Organizations } from "@/dashboard/Workspaces";
import { api } from "@/lib/api";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime, roleName } from "@/lib/format";
import { useSecondFactorOffered } from "@/lib/health";
import { useAction, useApi, useLoad } from "@/lib/hooks";
import { loadFactors, removeFactor, type Factor } from "@/lib/secondFactor";
import type { Health, User } from "@/types/api";

export default function SettingsPage() {
  return (
    <RequireRole roles={["student", "organizer", "evaluator", "admin"]}>
      <Settings />
    </RequireRole>
  );
}

function Settings() {
  const { user } = useAuth();
  const manages = user?.role === "organizer" || user?.role === "admin";
  const secondFactor = useSecondFactorOffered();
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <Profile />
          {user?.role === "organizer" && <Organizations />}
          {user?.role === "student" && <OrganizerAccess />}
        </div>
        <div className="space-y-6">
          {manages && <SystemStatus />}
          {secondFactor && <SecondFactor />}
          <Session />
          <OwnData />
        </div>
      </div>
    </>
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
    <Card title="Profile" description="Your name is shown to your team, in reviews, in the audit log and on certificates.">
      <form method="post" onSubmit={submit} className="space-y-4">
        <Field label="Full name">
          <input className={inputStyle} required maxLength={120} value={name}
            onChange={(event) => { setName(event.target.value); setSaved(false); }} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email" hint="The email address cannot be changed here.">
            <input className={inputStyle} value={user?.email ?? ""} disabled />
          </Field>
          <Field label="Role" hint="Only an admin can change it.">
            <input className={inputStyle} value={roleName(user?.role ?? "")} disabled />
          </Field>
        </div>
        <Alert>{error}</Alert>
        {saved && <Alert look="success">Your name is saved.</Alert>}
        <Button type="submit" busy={busy} disabled={name.trim() === user?.full_name}>Save changes</Button>
      </form>
    </Card>
  );
}

function Session() {
  const { logout, logoutEverywhere } = useAuth();
  const { busy, error, run } = useAction();
  return (
    <Card title="Login" description="Every browser tab has its own login, so several roles can be open at the same time.">
      <div className="flex flex-wrap gap-2">
        <Button look="secondary" onClick={logout}><LogOut aria-hidden className="size-4" /> Log out of this tab</Button>
        <Button look="secondary" busy={busy} onClick={() => run(logoutEverywhere)}>Log out on all devices</Button>
      </div>
      <p className="mt-3 text-[0.8125rem] text-muted">Use the second button when you forgot to log out on another computer.</p>
      <div className="mt-3"><Alert>{error}</Alert></div>
    </Card>
  );
}

/** The own authenticator apps. The last one cannot be removed where the role needs it: the next page asks for a new one. */
function SecondFactor() {
  const { data, error, reload } = useLoad(loadFactors);
  const { busy, error: actionError, run } = useAction();
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<Factor | null>(null);

  const remove = () => run(async () => {
    await removeFactor(removing!.id);
    setRemoving(null);
    await reload();
  });

  return (
    <Card title="Second login step" description="After your password, a code from an app on your phone. Then a stolen password alone is useless.">
      <Alert>{error}</Alert>
      {!data && !error && <Loading lines={1} />}
      {data?.length === 0 && <p className="text-sm text-soft">No app is connected yet.</p>}
      {data && data.length > 0 && (
        <ul className="-my-2 divide-y divide-line text-sm">
          {data.map((factor) => (
            <li key={factor.id} className="flex items-center justify-between gap-3 py-2">
              <span>{factor.name}<span className="block text-xs text-muted">Connected on {dateTime(factor.since)}</span></span>
              <Button look="ghost" size="sm" aria-label={`Remove ${factor.name}`} onClick={() => setRemoving(factor)}>Remove</Button>
            </li>
          ))}
        </ul>
      )}
      <Button look="secondary" className="mt-4" onClick={() => setAdding(true)}><Plus aria-hidden className="size-4" /> Connect {data?.length ? "another" : "an"} app</Button>
      {data?.length === 1 && <p className="mt-3 text-[0.8125rem] text-muted">Connect a second device too, so a lost phone does not lock you out.</p>}
      <Dialog open={adding} title="Connect an authenticator app" onClose={() => setAdding(false)}>
        <FactorSetup onDone={() => { setAdding(false); void reload(); }} />
      </Dialog>
      <ConfirmDialog open={removing !== null} title="Remove this app?" action="Remove the app" busy={busy} error={actionError}
        onConfirm={() => void remove()} onClose={() => setRemoving(null)}>
        <p>Its codes stop working. {data?.length === 1 && "It is your only app, so your account is protected by the password alone afterwards."}</p>
      </ConfirmDialog>
    </Card>
  );
}

/** A copy of the own data, and the way to leave. */
function OwnData() {
  const { user, logout } = useAuth();
  const { busy, error, run } = useAction();
  const [asking, setAsking] = useState(false);
  const [email, setEmail] = useState("");
  const isAdmin = user?.role === "admin";

  const remove = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      await api.post("/users/me/delete", { email });
      logout();
    });
  };

  return (
    <Card title="Your data" description="You can take your data with you, or leave.">
      <div className="flex flex-wrap gap-2">
        <Button look="secondary" busy={busy && !asking} onClick={() => run(() => api.download("/users/me/export", "dual-lens-my-data.json"))}>
          <Download aria-hidden className="size-4" /> Download my data
        </Button>
        {!isAdmin && (
          <Button look="danger" onClick={() => { setEmail(""); setAsking(true); }}><Trash2 aria-hidden className="size-4" /> Delete my account</Button>
        )}
      </div>
      {isAdmin && <p className="mt-3 text-[0.8125rem] text-muted">An admin account can be deleted only after another admin has changed its role.</p>}
      <p className="mt-4 text-[0.8125rem] text-muted">What we store and why: <Link href="/privacy" target="_blank" className={linkStyle}>privacy notice</Link>.</p>
      {!asking && <div className="mt-3"><Alert>{error}</Alert></div>}
      <Dialog open={asking} title="Delete your account?" onClose={() => setAsking(false)}
        description="Your name, email address, student details and certificates are removed. Released results and the audit log stay, without your name. This cannot be undone.">
        <form method="post" onSubmit={remove} className="space-y-4">
          <Field label={`Type ${user?.email} to confirm`}>
            <input className={inputStyle} type="email" required autoComplete="off" value={email} onChange={(event) => setEmail(event.target.value)} />
          </Field>
          <Alert>{error}</Alert>
          <div className="flex flex-wrap justify-end gap-2">
            <Button look="secondary" onClick={() => setAsking(false)}>Keep my account</Button>
            <Button type="submit" look="danger" busy={busy} disabled={email.trim().toLowerCase() !== user?.email}>Delete my account</Button>
          </div>
        </form>
      </Dialog>
    </Card>
  );
}

/** Read from the server. API keys stay on the server and are never shown, only whether they exist. */
function SystemStatus() {
  const { data, error } = useApi<Health>("/health");
  const rows: [string, ReactNode][] = data ? [
    ["Server", <Badge key="api" status={data.status === "ok" ? "valid" : "failed"} text={data.status === "ok" ? "Online" : data.status} />],
    ["Database", <Badge key="db" status={data.database === "ok" ? "valid" : "failed"} text={data.database === "ok" ? "Connected" : data.database} />],
    ["AI mode", <Badge key="mode" status={data.ai_mode === "real" ? "valid" : "pending"} text={data.ai_mode === "real" ? "Real AI models" : "Mock (scripted answers)"} />],
    ...(data.ai_mode === "real" ? [
      ["Evaluator A, OpenAI", <Configured key="a" value={data.providers_configured.openai} />],
      ["Evaluator B, Anthropic", <Configured key="b" value={data.providers_configured.anthropic} />],
    ] as [string, ReactNode][] : []),
  ] : [];
  return (
    <Card title="System status" description="API keys are stored only on the server and are never shown.">
      <Alert>{error}</Alert>
      {!data && !error && <Skeleton className="h-40" />}
      {data && (
        <dl className="-my-2 divide-y divide-line text-sm">
          {rows.map(([name, value]) => (
            <div key={name} className="flex items-center justify-between gap-4 py-2.5"><dt className="text-soft">{name}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      )}
    </Card>
  );
}

function Configured({ value }: { value: boolean }) {
  return <Badge status={value ? "valid" : "failed"} text={value ? "Key and model set" : "Key or model missing"} />;
}
