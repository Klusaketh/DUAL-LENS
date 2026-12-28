import { ChevronRight, CircleCheck, CircleX, Info, LoaderCircle, TriangleAlert, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ComponentProps, CSSProperties, ReactNode } from "react";
import { statusText } from "@/lib/format";

// --- Buttons and links ---------------------------------------------------------------------

const BUTTON_BASE =
  "inline-flex items-center justify-center gap-2 rounded-lg font-medium whitespace-nowrap transition-colors duration-150 " +
  "active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50 disabled:active:translate-y-0";

const BUTTON_SIZES = { sm: "h-8 px-3 text-[0.8125rem]", md: "h-9 px-3.5 text-sm" };

const BUTTON_LOOKS = {
  primary: "bg-action text-white shadow-card hover:bg-action-hover",
  secondary: "border border-line bg-surface text-ink shadow-card hover:border-line-strong hover:bg-subtle",
  ghost: "text-soft hover:bg-subtle hover:text-ink",
  danger: "text-danger-ink hover:bg-danger-bg",
};

type ButtonLook = keyof typeof BUTTON_LOOKS;

export function buttonStyle(look: ButtonLook = "primary", size: keyof typeof BUTTON_SIZES = "md") {
  return `${BUTTON_BASE} ${BUTTON_SIZES[size]} ${BUTTON_LOOKS[look]}`;
}

export function Button({ look = "primary", size = "md", busy = false, className = "", children, disabled, ...props }:
  ComponentProps<"button"> & { look?: ButtonLook; size?: keyof typeof BUTTON_SIZES; busy?: boolean }) {
  return (
    <button type="button" disabled={disabled || busy} className={`${buttonStyle(look, size)} ${className}`} {...props}>
      {busy && <LoaderCircle aria-hidden className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

export function ButtonLink({ look = "secondary", size = "md", className = "", ...props }: ComponentProps<typeof Link> & {
  look?: ButtonLook;
  size?: keyof typeof BUTTON_SIZES;
}) {
  return <Link className={`${buttonStyle(look, size)} ${className}`} {...props} />;
}

export const linkStyle = "font-medium text-ink underline-offset-4 transition-colors hover:text-brand hover:underline";

// --- Page structure ------------------------------------------------------------------------

export interface Crumb {
  href: string;
  text: string;
}

export function PageHeader({ title, description, breadcrumbs, actions }: {
  title: string;
  description?: ReactNode;
  breadcrumbs?: Crumb[];
  actions?: ReactNode;
}) {
  return (
    <header className="space-y-2">
      {breadcrumbs && breadcrumbs.length > 0 && (
        <nav aria-label="Breadcrumb">
          <ol className="flex flex-wrap items-center gap-1 text-[0.8125rem] text-muted">
            {breadcrumbs.map((crumb) => (
              <li key={crumb.href} className="flex items-center gap-1">
                <Link href={crumb.href} className="transition-colors hover:text-ink">{crumb.text}</Link>
                <ChevronRight aria-hidden className="size-3.5 text-line-strong" />
              </li>
            ))}
          </ol>
        </nav>
      )}
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h1 className="text-balance break-words text-[1.75rem] font-semibold leading-tight tracking-tight">{title}</h1>
          {description && <div className="mt-1 text-sm text-muted">{description}</div>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </header>
  );
}

/** A white box. With `flush`, a table inside reaches the edges. */
export function Card({ title, description, actions, flush = false, className = "", style, children }: {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  flush?: boolean;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
}) {
  return (
    <section style={style} className={`min-w-0 rounded-xl border border-line bg-surface shadow-card ${className}`}>
      {(title || actions) && (
        <div className={`flex flex-wrap items-start justify-between gap-3 px-5 pt-4 ${flush ? "pb-4" : "pb-0"}`}>
          <div className="min-w-0">
            {title && <h2 className="text-[0.9375rem] font-semibold">{title}</h2>}
            {description && <p className="mt-0.5 text-[0.8125rem] text-muted">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={flush ? "" : "p-5"}>{children}</div>
    </section>
  );
}

/** A dashboard summary with a label, value and optional context. */
export function Stat({ label: name, value, note, icon: Icon }: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <div className="dl-stat rounded-2xl border border-line bg-surface p-4 shadow-card sm:p-5">
      <dt className="flex items-center justify-between gap-2 text-[0.8125rem] font-medium text-soft">
        {name}
        {Icon && <Icon aria-hidden className="size-7 shrink-0 rounded-lg bg-accent p-1.5 text-brand" />}
      </dt>
      <dd className="mt-2.5 text-[2.125rem] font-semibold leading-none tracking-[-0.03em] tabular-nums">{value}</dd>
      {note && <dd className="mt-2 text-xs text-muted">{note}</dd>}
    </div>
  );
}

// --- Forms ---------------------------------------------------------------------------------

/** Border, colours and focus of every field, without size or spacing, so a field can set its own. */
export const fieldBase =
  "block rounded-lg border border-line-strong bg-surface text-sm text-ink shadow-card transition " +
  "placeholder:text-muted hover:border-muted focus:border-brand focus:outline-none focus:ring-3 focus:ring-brand/15 " +
  "aria-invalid:border-danger disabled:cursor-not-allowed disabled:bg-subtle disabled:text-muted";

/** A full-width field under its label. */
export const inputStyle = `mt-1.5 w-full px-3 py-2 ${fieldBase}`;

export function Field({ label: text, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="block text-sm font-medium text-ink">
      {text}
      {children}
      {hint && <span className="mt-1.5 block text-xs font-normal text-muted">{hint}</span>}
    </label>
  );
}

// --- Messages ------------------------------------------------------------------------------

const ALERTS: Record<"error" | "warning" | "success" | "info", { icon: LucideIcon; box: string; mark: string }> = {
  error: { icon: CircleX, box: "border-danger/25 bg-danger-bg text-danger-ink", mark: "text-danger" },
  warning: { icon: TriangleAlert, box: "border-warning/30 bg-warning-bg text-warning-ink", mark: "text-warning" },
  success: { icon: CircleCheck, box: "border-success/25 bg-success-bg text-success-ink", mark: "text-success" },
  info: { icon: Info, box: "border-brand/15 bg-accent text-brand-ink", mark: "text-brand" },
};

export function Alert({ look = "error", children }: { look?: keyof typeof ALERTS; children: ReactNode }) {
  if (!children) return null;
  const { icon: Icon, box, mark } = ALERTS[look];
  return (
    <div role={look === "error" ? "alert" : "status"} className={`flex animate-enter gap-2.5 rounded-lg border px-3.5 py-2.5 text-sm ${box}`}>
      <Icon aria-hidden className={`mt-0.5 size-4 shrink-0 ${mark}`} />
      <div className="min-w-0 break-words">{children}</div>
    </div>
  );
}

/** A key on the keyboard, for example in a shortcut hint. */
export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded border border-line bg-surface px-1.5 font-mono text-[0.6875rem] font-medium leading-none text-soft shadow-[0_1px_0_var(--color-line)]">
      {children}
    </kbd>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={`animate-shimmer rounded-lg bg-[linear-gradient(90deg,var(--color-subtle)_0%,var(--color-line)_40%,var(--color-subtle)_80%)] bg-[length:200%_100%] ${className}`}
    />
  );
}

export function Loading({ lines = 3 }: { lines?: number }) {
  return (
    <div role="status" className="space-y-3">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: lines }, (_, index) => <Skeleton key={index} className="h-11" />)}
    </div>
  );
}

export function Empty({ icon: Icon, title, children, action }: {
  icon?: LucideIcon;
  title?: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-4 py-10 text-center">
      {Icon && (
        <span className="mb-3 flex size-10 items-center justify-center rounded-full bg-subtle">
          <Icon aria-hidden className="size-5 text-muted" />
        </span>
      )}
      {title && <p className="text-sm font-medium">{title}</p>}
      {children && <p className="mt-1 max-w-sm text-sm text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

// --- Status --------------------------------------------------------------------------------

const TONES = {
  good: "bg-success-bg text-success-ink",
  busy: "bg-accent text-brand-ink",
  wait: "bg-warning-bg text-warning-ink",
  bad: "bg-danger-bg text-danger-ink",
  calm: "bg-subtle text-soft",
};

const DOTS = { good: "bg-success", busy: "bg-brand", wait: "bg-warning", bad: "bg-danger", calm: "bg-muted" };

const BADGE_TONES: Record<string, keyof typeof TONES> = {
  open: "good", approved: "good", valid: "good", extracted: "good", auto_finalized: "good", manually_finalized: "good",
  completed: "good", released: "good", accepted: "good", clean: "good", evaluating: "busy", running: "busy", queued: "busy", awaiting_verification: "busy",
  manual_review_required: "wait", needs_ocr: "wait", empty: "wait", pending: "wait",
  validation_failed: "bad", failed: "bad",
};

export function Badge({ status, text }: { status: string; text?: string }) {
  const tone = BADGE_TONES[status] ?? "calm";
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${TONES[tone]}`}>
      <span aria-hidden className={`size-1.5 rounded-full ${DOTS[tone]} ${tone === "busy" ? "animate-pulse" : ""}`} />
      {text ?? statusText(status)}
    </span>
  );
}

const SLOT_LOOKS = { A: "bg-eval-a-bg text-eval-a-ink", B: "bg-eval-b-bg text-eval-b-ink" };

/** The A or B mark, so an evaluator is never shown by colour alone. */
export function SlotMark({ slot, className = "size-6 text-xs" }: { slot: "A" | "B"; className?: string }) {
  return (
    <span className={`inline-flex shrink-0 items-center justify-center rounded-md font-semibold ${SLOT_LOOKS[slot]} ${className}`}>
      {slot}
    </span>
  );
}

// --- Tables --------------------------------------------------------------------------------

/** Wide tables scroll inside their own box on small screens, never the page. */
export function Table({ head, children, className = "" }: { head: ReactNode[]; children: ReactNode; className?: string }) {
  return (
    // On a phone the table scrolls sideways. With a tab stop this also works with the keyboard.
    <div role="group" aria-label="Table" tabIndex={0} className={`relative overflow-x-auto ${className}`}>
      <table className="w-full text-left text-sm">
        <thead className="border-y border-line bg-canvas text-xs text-muted">
          <tr>
            {head.map((text, index) => (
              <th key={index} scope="col" className="whitespace-nowrap px-5 py-2.5 font-medium first:pl-5 [&:not(:first-child)]:pl-0">
                {text || <span className="sr-only">Actions</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line [&_td]:py-3 [&_td]:pr-5 [&_td:first-child]:pl-5 [&_tr]:transition-colors [&_tr:hover]:bg-canvas/70">
          {children}
        </tbody>
      </table>
    </div>
  );
}
