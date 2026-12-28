"use client";

import {
  ArrowLeft, Clock, Lock, RefreshCw, SearchX, ServerCrash, TriangleAlert, Unplug, WifiOff, type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { Button, ButtonLink, type Crumb } from "@/components/ui";
import { describeProblem, type ProblemKind } from "@/lib/errors";

const ICONS: Partial<Record<ProblemKind, LucideIcon>> = {
  offline: WifiOff, unreachable: Unplug, timeout: Clock, server: ServerCrash,
  forbidden: Lock, session: Lock, not_found: SearchX,
};

/**
 * Shown instead of a page or a section whose data could not be loaded: what happened,
 * what to do, a retry when it can help, and a way back.
 */
export function ErrorState({ failure, onRetry, back, className = "" }: {
  failure: unknown;
  onRetry?: () => Promise<void> | void;
  back?: Crumb;
  className?: string;
}) {
  const problem = describeProblem(failure);
  const [retrying, setRetrying] = useState(false);
  const Icon = ICONS[problem.kind] ?? TriangleAlert;
  const Heading = back ? "h1" : "h2"; // with a way back it stands for the whole page

  async function retry() {
    setRetrying(true);
    try {
      await onRetry?.();
    } finally {
      setRetrying(false);
    }
  }

  return (
    <div role="alert" className={`flex animate-enter flex-col items-center rounded-xl border border-line bg-surface px-6 py-10 text-center shadow-card ${className}`}>
      <span className="mb-4 flex size-10 items-center justify-center rounded-full bg-danger-bg">
        <Icon aria-hidden className="size-5 text-danger" />
      </span>
      <Heading className="text-[0.9375rem] font-semibold">{problem.title}</Heading>
      <p className="mt-1 max-w-md text-sm text-muted">{problem.message}</p>
      {(problem.retry && onRetry || back) && (
        <div className="mt-5 flex flex-wrap justify-center gap-2">
          {problem.retry && onRetry && (
            <Button busy={retrying} onClick={() => void retry()}>
              {!retrying && <RefreshCw aria-hidden className="size-4" />} Try again
            </Button>
          )}
          {back && (
            <ButtonLink href={back.href}><ArrowLeft aria-hidden className="size-4" /> {back.text}</ButtonLink>
          )}
        </div>
      )}
      {problem.reference && (
        <p className="mt-5 font-mono text-[0.6875rem] text-muted">Reference: {problem.reference}</p>
      )}
    </div>
  );
}
