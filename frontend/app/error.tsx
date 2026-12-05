"use client";

import { LayoutDashboard, RefreshCw, TriangleAlert } from "lucide-react";
import { useEffect } from "react";
import { Button, ButtonLink } from "@/components/ui";
import { HOME, useAuth } from "@/lib/auth";
import { logError } from "@/lib/errors";

/**
 * Shown when a page fails while it is drawn (a bug, not a refused request). The rest of the
 * application keeps working, and data on the server is not affected.
 */
export default function PageError({ error, retry }: { error: unknown; retry: () => void }) {
  const { user } = useAuth();
  useEffect(() => logError("Page failed to render", error), [error]);
  const digest = error instanceof Error && "digest" in error ? String(error.digest) : null;

  return (
    <section role="alert" className="mx-auto flex min-h-[60dvh] max-w-lg flex-col items-center justify-center px-4 py-16 text-center">
      <span className="flex size-11 items-center justify-center rounded-full bg-danger-bg">
        <TriangleAlert aria-hidden className="size-5 text-danger" />
      </span>
      <h1 className="mt-5 text-xl font-semibold tracking-tight">This page could not be shown</h1>
      <p className="mt-2 text-sm leading-relaxed text-muted">
        Something went wrong in the browser. The problem was written to the console for the developers.
        Nothing on the server was changed, and no score was affected.
      </p>
      <div className="mt-7 flex flex-wrap justify-center gap-2">
        <Button onClick={retry}><RefreshCw aria-hidden className="size-4" /> Try again</Button>
        <ButtonLink href={user ? HOME[user.role] : "/"}><LayoutDashboard aria-hidden className="size-4" /> Go to the start page</ButtonLink>
      </div>
      {digest && <p className="mt-6 font-mono text-[0.6875rem] text-muted">Reference: {digest}</p>}
    </section>
  );
}
