"use client";

import { MailCheck } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { PasswordField } from "@/components/PasswordField";
import { Alert, Button, Field, inputStyle } from "@/components/ui";
import { api, ApiError, token } from "@/lib/api";
import { HOME, useAuth } from "@/lib/auth";
import { messageOf } from "@/lib/hooks";
import { hosted, identity } from "@/lib/identity";
import { SECOND_FACTOR_REQUIRED } from "@/lib/secondFactor";
import { LoginForm } from "./LoginForm";
import { SecondFactorStep } from "./SecondFactorStep";

/** The local demo has its own simple login. A hosted server uses real accounts. */
export function AccountForm() {
  return hosted ? <HostedForm /> : <LoginForm />;
}

type Mode = "login" | "signup" | "forgot" | "reset" | "student" | "judge" | "mail" | "factor";

const TEXTS: Record<Exclude<Mode, "mail" | "factor">, { title: string; text?: string; action: string }> = {
  login: { title: "Log in", action: "Log in" },
  signup: { title: "Create an account", text: "For students and for invited judges. You confirm your email address first.", action: "Create account" },
  forgot: { title: "Reset your password", text: "We send a link to your email address.", action: "Send link" },
  reset: { title: "Choose a new password", action: "Save password" },
  student: { title: "Tell us who you are", text: "These details tell students apart. The AI evaluators never receive them.", action: "Finish" },
  judge: { title: "Judge account", text: "Works only with the email address that was invited.", action: "Finish" },
};

const STUDENT_FIELDS = [
  ["institution", "College or university"], ["department", "Department"], ["roll_number", "Roll number"],
] as const;

function HostedForm() {
  const { user, ready, login, logout } = useAuth();
  const [mode, setMode] = useState<Mode>("login");
  const [address, setAddress] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const open = (next: Mode) => { setMode(next); setError(null); };

  function askForMore(problem: unknown) {
    const code = problem instanceof ApiError ? problem.code : "";
    if (code === SECOND_FACTOR_REQUIRED) open("factor");
    else if (code === "PROFILE_REQUIRED") open("student");
    else setError(messageOf(problem));
  }

  useEffect(() => {
    if (!ready) return;
    if (new URLSearchParams(location.search).has("reset")) setMode("reset");
    else if (user) location.replace(HOME[user.role]);
    else if (token.get()) void api.get("/users/me").catch(askForMore); // logged in, but one step is missing
  }, [ready, user]);

  async function send(values: Record<string, string>) {
    const auth = identity().auth;
    const back = `${location.origin}/login`;
    if (mode === "login") return login(values.email, values.password);
    if (mode === "student") {
      await api.post("/workspaces/profile", { ...values, year: Number(values.year) });
      return location.replace(HOME.student);
    }
    if (mode === "judge") {
      await api.post("/workspaces/judge-profile", { full_name: values.full_name });
      return location.replace(HOME.evaluator);
    }
    if (mode === "reset") {
      const { error: problem } = await auth.updateUser({ password: values.password });
      if (problem) throw problem;
      // Whoever knew the old password must not stay logged in on another device.
      await api.post("/auth/logout", { everywhere: true }).catch(() => undefined); // fails only without a profile
      await auth.signOut({ scope: "global" });
      return location.replace("/login");
    }
    const { error: problem } = mode === "signup"
      ? await auth.signUp({ email: values.email, password: values.password, options: { emailRedirectTo: back } })
      : await auth.resetPasswordForEmail(values.email, { redirectTo: `${back}?reset=1` });
    if (problem) throw problem;
    setAddress(values.email);
    setMode(mode === "signup" && token.get() ? "student" : "mail");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    setBusy(true);
    setError(null);
    try {
      await send(values);
    } catch (problem) {
      askForMore(problem);
    } finally {
      setBusy(false);
    }
  }

  async function withGoogle() {
    const { error: problem } = await identity().auth.signInWithOAuth({ provider: "google", options: { redirectTo: `${location.origin}/login` } });
    if (problem) setError(problem.message);
  }

  if (mode === "mail") {
    return (
      <div role="status">
        <MailCheck aria-hidden className="size-8 text-success" />
        <h1 className="mt-5 text-[1.75rem] font-semibold tracking-[-0.03em]">Check your email</h1>
        <p className="mt-2 text-soft">We sent a link to <span className="font-medium text-ink">{address}</span>. Open it in this browser to continue.</p>
        <p className="mt-6 text-sm text-muted">Nothing arrived? Look in the spam folder, or <TextButton onClick={() => open("login")}>go back to the login</TextButton>.</p>
      </div>
    );
  }

  if (mode === "factor") {
    return (
      <>
        <SecondFactorStep />
        <p className="mt-6 text-sm text-muted">Wrong account, or no access to your app? <TextButton onClick={() => { logout(); open("login"); }}>Log out</TextButton>. Another admin can reset the second step of your account.</p>
      </>
    );
  }

  const { title, text, action } = TEXTS[mode];
  const profile = mode === "student" || mode === "judge";
  return (
    <>
      <h1 className="text-[1.75rem] font-semibold tracking-[-0.03em]">{title}</h1>
      {text && <p className="mt-2 text-sm text-soft">{text}</p>}
      {profile && (
        <div role="group" aria-label="Kind of account" className="mt-6 grid grid-cols-2 gap-1 rounded-lg bg-subtle p-1">
          {([["student", "I am a student"], ["judge", "I was invited as a judge"]] as const).map(([key, name]) => (
            <button key={key} type="button" aria-pressed={mode === key} onClick={() => open(key)}
              className={`rounded-md px-2 py-1.5 text-sm font-medium transition-colors ${mode === key ? "bg-surface text-ink shadow-card" : "text-soft hover:text-ink"}`}>{name}</button>
          ))}
        </div>
      )}
      <form method="post" key={mode} onSubmit={submit} className="mt-6 space-y-4" aria-busy={busy}>
        {(mode === "login" || mode === "signup" || mode === "forgot") && (
          <Field label="Email"><input name="email" type="email" autoComplete="username" required className={`${inputStyle} h-10`} /></Field>
        )}
        {(mode === "login" || mode === "signup" || mode === "reset") && (
          <PasswordField label={mode === "reset" ? "New password" : "Password"} autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={mode === "login" ? undefined : 8} hint={mode === "login" ? undefined : "At least 8 characters."} />
        )}
        {profile && (
          <Field label="Full name" hint={mode === "student" ? "Exactly as it should stand on a certificate." : undefined}>
            <input name="full_name" autoComplete="name" required minLength={2} maxLength={120} className={`${inputStyle} h-10`} />
          </Field>
        )}
        {mode === "student" && (
          <>
            {STUDENT_FIELDS.map(([name, label]) => (
              <Field key={name} label={label}><input name={name} required maxLength={name === "roll_number" ? 60 : 120} className={`${inputStyle} h-10`} /></Field>
            ))}
            <Field label="Year of study"><input name="year" type="number" inputMode="numeric" required min={1} max={12} className={`${inputStyle} h-10`} /></Field>
          </>
        )}
        <Alert>{error}</Alert>
        <Button type="submit" busy={busy} className="h-11 w-full">{action}</Button>
        {(mode === "login" || mode === "signup") && (
          <Button look="secondary" className="h-11 w-full" disabled={busy} onClick={() => void withGoogle()}>Continue with Google</Button>
        )}
      </form>
      <p className="mt-6 text-sm text-muted">
        {mode === "login" && <>New here? <TextButton onClick={() => open("signup")}>Create an account</TextButton>. <TextButton onClick={() => open("forgot")}>Forgot your password?</TextButton></>}
        {(mode === "signup" || mode === "forgot") && <>Already have an account? <TextButton onClick={() => open("login")}>Log in</TextButton></>}
        {profile && <>Wrong account? <TextButton onClick={() => { logout(); open("login"); }}>Log out</TextButton></>}
      </p>
    </>
  );
}

function TextButton({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return <button type="button" onClick={onClick} className="font-medium text-ink underline underline-offset-4 hover:text-brand">{children}</button>;
}
