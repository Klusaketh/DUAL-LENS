"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, Field, inputStyle } from "@/components/ui";
import { api, ApiError, token } from "@/lib/api";
import { HOME, useAuth } from "@/lib/auth";
import { hosted, identity } from "@/lib/identity";
import { LoginForm } from "./LoginForm";

export function AccountForm() {
  return hosted ? <HostedForm /> : <LoginForm />;
}

function HostedForm() {
  const { user, ready, login, logout } = useAuth();
  const [mode, setMode] = useState("login");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!ready) return;
    if (new URLSearchParams(location.search).has("reset")) setMode("reset");
    else if (user) location.replace(HOME[user.role]);
    else if (token.get()) setMode("profile");
  }, [ready, user]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const email = String(values.email);
    const password = String(values.password);
    const auth = identity().auth;
    setBusy(true);
    setMessage("");
    try {
      if (mode === "profile") {
        await api.post("/workspaces/profile", { ...values, year: Number(values.year) });
        location.replace("/student");
      } else if (mode === "login") await login(email, password);
      else {
        const redirect = location.origin + "/login";
        const result = mode === "signup"
          ? await auth.signUp({ email, password, options: { emailRedirectTo: redirect } })
          : mode === "forgot"
          ? await auth.resetPasswordForEmail(email, { redirectTo: redirect + "?reset=1" })
          : await auth.updateUser({ password });
        if (result.error) throw result.error;
        if (mode === "reset") {
          await auth.signOut({ scope: "local" });
          location.replace("/login");
        } else if (mode === "signup" && token.get()) setMode("profile");
        else setMessage("Check your email and open the link in this browser.");
      }
    } catch (error) {
      if (error instanceof ApiError && error.code === "PROFILE_REQUIRED") setMode("profile");
      else setMessage(error instanceof Error ? error.message : "Please try again.");
    } finally { setBusy(false); }
  }

  const credentials = ["signup", "login", "forgot"].includes(mode);
  return <form className="space-y-4" onSubmit={submit} key={mode}>
    {credentials && <Field label="Email"><input className={inputStyle} required type="email" name="email" /></Field>}
    {mode !== "profile" && mode !== "forgot" && <Field label={mode === "reset" ? "New password" : "Password"}>
      <input className={inputStyle} required type="password" name="password" minLength={mode === "login" ? 1 : 8} />
    </Field>}
    {mode === "profile" && Object.entries({ full_name: "Full name", institution: "Institution", department: "Department", roll_number: "Roll number", year: "Year of study" }).map(([name, label]) =>
      <Field key={name} label={label}><input className={inputStyle} required name={name} type={name === "year" ? "number" : "text"} min={1} max={12} /></Field>)}
    {message && <Alert look="info">{message}</Alert>}
    <Button busy={busy} type="submit">{({login:"Sign in",signup:"Register",forgot:"Send reset link",reset:"Save password",profile:"Complete student profile"} as Record<string,string>)[mode]}</Button>
    <div className="flex flex-wrap gap-3 text-sm text-brand">
      {credentials && Object.entries({login:"Sign in",signup:"Create account",forgot:"Forgot password?"}).map(([key,label]) =>
        key !== mode && <button key={key} type="button" onClick={() => {setMode(key); setMessage("");}}>{label}</button>)}
      {mode === "login" && <button type="button" onClick={async () => {
        const {error} = await identity().auth.signInWithOAuth({provider:"google",options:{redirectTo:location.origin+"/login"}});
        if (error) setMessage(error.message);
      }}>Continue with Google</button>}
      {!credentials && <button type="button" onClick={() => {logout(); setMode("login");}}>Sign out</button>}
    </div>
  </form>;
}
