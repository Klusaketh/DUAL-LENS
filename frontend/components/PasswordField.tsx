"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { Field, fieldBase } from "@/components/ui";

/** A password with a button to show it. */
export function PasswordField({ label, autoComplete, minLength, hint, invalid = false }: {
  label: string;
  autoComplete: "current-password" | "new-password";
  minLength?: number;
  hint?: string;
  invalid?: boolean;
}) {
  const [shown, setShown] = useState(false);
  const EyeIcon = shown ? EyeOff : Eye;
  return (
    <div className="relative">
      <Field label={label} hint={hint}>
        <input name="password" type={shown ? "text" : "password"} autoComplete={autoComplete} required minLength={minLength}
          aria-invalid={invalid} className={`${fieldBase} mt-1.5 h-10 w-full pl-3 pr-11`} />
      </Field>
      <button type="button" aria-label={shown ? "Hide password" : "Show password"} aria-pressed={shown} onClick={() => setShown(!shown)}
        className="absolute right-0.5 top-[1.6875rem] flex size-9 items-center justify-center rounded-md text-muted transition-colors hover:text-ink">
        <EyeIcon aria-hidden className="size-4" />
      </button>
    </div>
  );
}
