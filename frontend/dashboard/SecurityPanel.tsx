"use client";

import { CircleX, FileX2, Gauge, KeyRound, RefreshCw, ShieldBan, TriangleAlert } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Empty, linkStyle, PageHeader, Skeleton, SlotMark, Stat, Table } from "@/components/ui";
import { dateTime, label, roleName, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { backupText, eventText, findingText, uploadReason, workerText } from "@/lib/security";
import type { SecurityOverview } from "@/types/api";

const REFRESH_MS = 30_000;

const TILES = [
  ["failed_logins", "Failed logins", KeyRound],
  ["refused_access", "Refused access", ShieldBan],
  ["refused_uploads", "Refused uploads", FileX2],
  ["limits_reached", "Limits reached", Gauge],
] as const;

/** What was refused, what failed and what is missing. It loads again every 30 seconds. */
export function SecurityPanel() {
  const { data, failure, reload } = useApi<SecurityOverview>("/security/overview", () => REFRESH_MS);
  return (
    <>
      <PageHeader title="Security" description="What was refused, what failed and what is missing. Numbers only: no names and no content."
        actions={<Button look="secondary" onClick={() => void reload()}><RefreshCw aria-hidden className="size-4" /> Refresh</Button>} />
      {failure && !data ? <ErrorState failure={failure} onRetry={reload} /> : null}
      {!data && !failure && <div role="status" className="space-y-6"><span className="sr-only">Loading…</span><Skeleton className="h-28" /><Skeleton className="h-64" /></div>}
      {data && (
        <>
          <Findings data={data} />
          <Events data={data} />
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
            <div className="space-y-6">
              <Evaluators data={data} />
              <RefusedUploads data={data} />
            </div>
            <div className="space-y-6">
              <System data={data} />
              <AdminActions data={data} />
            </div>
          </div>
          <p className="text-[0.8125rem] text-muted">As of {dateTime(data.generated_at)}. The page updates every 30 seconds.</p>
        </>
      )}
    </>
  );
}

function Findings({ data }: { data: SecurityOverview }) {
  if (data.findings.length === 0) return <Alert look="success">Nothing needs your attention right now.</Alert>;
  return (
    <Card title={data.findings.length === 1 ? "One point needs attention" : `${data.findings.length} points need attention`} flush>
      <ul className="divide-y divide-line border-t border-line">
        {data.findings.map(({ level, code }) => {
          const { title, advice } = findingText(code);
          const Icon = level === "problem" ? CircleX : TriangleAlert;
          return (
            <li key={code} className="flex gap-3 px-5 py-3.5 text-sm">
              <Icon aria-hidden className={`mt-0.5 size-4 shrink-0 ${level === "problem" ? "text-danger" : "text-warning"}`} />
              <div className="min-w-0">
                <p className="font-medium"><span className="sr-only">{level === "problem" ? "Problem: " : "Warning: "}</span>{title}</p>
                {advice && <p className="mt-0.5 text-[0.8125rem] text-muted">{advice}</p>}
              </div>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

function Events({ data }: { data: SecurityOverview }) {
  const numbers = Object.fromEntries(data.events.map((item) => [item.kind, item]));
  return (
    <section aria-label="Events of the last 24 hours">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-7 lg:grid-cols-4">
        {TILES.map(([kind, name, icon]) => (
          <Stat key={kind} label={name} icon={icon} {...eventText(numbers[kind], kind !== "failed_logins" || data.passwords_checked_here)} />
        ))}
      </dl>
      {!data.passwords_checked_here && (
        <p className="mt-3 text-[0.8125rem] text-muted">Wrong passwords are checked by Supabase and appear only in its own log.</p>
      )}
    </section>
  );
}

function Evaluators({ data }: { data: SecurityOverview }) {
  const { jobs, reviews } = data;
  return (
    <Card flush title="Evaluations of the last 7 days" description="An invalid or missing answer never becomes a score. A judge decides then.">
      <Table head={["Evaluator", "Valid", "Invalid", "Failed", "Last valid answer"]}>
        {data.evaluators.map((item) => (
          <tr key={item.slot}>
            <td>
              <span className="flex items-center gap-2.5 font-medium"><SlotMark slot={item.slot} />Evaluator {item.slot}</span>
              {Object.entries(item.errors).map(([code, count]) => <span key={code} className="mt-1 block text-xs text-muted">{label(code)}: {count}</span>)}
            </td>
            <td className="tabular-nums">{item.valid}</td>
            <td className="tabular-nums">{item.invalid}</td>
            <td className="tabular-nums">{item.failed}</td>
            <td className="whitespace-nowrap text-soft">{item.last_valid_at ? timeAgo(item.last_valid_at) : "None"}</td>
          </tr>
        ))}
      </Table>
      <Rows className="border-t border-line px-5 py-2" rows={[
        ["Waiting for the evaluators", jobs.waiting ? `${jobs.waiting}, the first since ${dateTime(jobs.waiting_since)}` : "None"],
        ["Running now", jobs.running || "None"],
        ["Interrupted, sent to a judge", jobs.interrupted || "None"],
        ["Waiting for a judge", reviews.waiting ? <Link key="r" href="/reviews" className={linkStyle}>{reviews.waiting}{reviews.because_of_security > 0 && `, ${reviews.because_of_security} for a security reason`}</Link> : "None"],
      ]} />
    </Card>
  );
}

function RefusedUploads({ data }: { data: SecurityOverview }) {
  const reasons = Object.entries(data.refused_uploads);
  return (
    <Card title="Refused uploads of the last 7 days" description="Refused files are never stored. The team saw the reason and could try again.">
      {reasons.length === 0
        ? <p className="text-sm text-soft">None.</p>
        : <Rows className="-my-2" rows={reasons.map(([code, count]) => [uploadReason(code), count])} />}
      {data.stopped_as_dangerous > 0 && <p className="mt-4 text-[0.8125rem] text-muted">{data.stopped_as_dangerous} of them were stopped as dangerous.</p>}
    </Card>
  );
}

const CHECKS: Record<string, string> = { database: "Database", storage: "File storage" };

function System({ data }: { data: SecurityOverview }) {
  const { system, worker, backup } = data;
  const state = workerText(worker.state);
  const rows: [string, ReactNode][] = [
    ...Object.entries(system.checks).map(([name, value]): [string, ReactNode] =>
      [CHECKS[name] ?? label(name), <Badge key={name} status={value === "ok" ? "valid" : value === "almost_full" ? "pending" : "failed"} text={value === "ok" ? "Works" : label(value)} />]),
    ["Evaluation worker", worker.needed
      ? <span key="w" className="text-right"><Badge status={state.status} text={state.text} />{worker.last_seen_at && <span className="mt-1 block text-xs text-muted">seen {timeAgo(worker.last_seen_at)}</span>}</span>
      : "Part of the server (demo)"],
    ["Evaluators", system.ai_mode === "real" ? "Real AI models" : "Scripted test answers"],
    ["Virus check of uploads", <Badge key="v" status={system.virus_check ? "valid" : "pending"} text={system.virus_check ? "On" : "Off"} />],
    ["Second login step", system.second_factor_roles.length ? system.second_factor_roles.map(roleName).join(", ") : <Badge key="f" status="pending" text="Off" />],
    ["Last tested backup", backup
      ? <span key="b" className="text-right">{dateTime(backup.tested_at)}<span className="mt-1 block text-xs text-muted">{backupText(backup)}</span></span>
      : "None"],
    ["Documents are deleted", system.retention_days ? `${system.retention_days} days after the results` : "Never"],
    ["Last deletion run", system.last_deletion_run_at ? dateTime(system.last_deletion_run_at) : "None"],
    ["Running since", dateTime(system.running_since)],
    ["Requests since then", `${system.requests}, ${system.server_errors} with a server error`],
    ["Slowest request", system.slowest_ms ? <span key="s" className="text-right">{(system.slowest_ms / 1000).toFixed(1)} s<span className="block break-all font-mono text-xs text-muted">{system.slowest_route}</span></span> : "None"],
    ["Your address, as the server sees it", <span key="a" className="font-mono text-xs">{system.your_address}</span>],
  ];
  return <Card title="System"><Rows className="-my-2" rows={rows} /></Card>;
}

function AdminActions({ data }: { data: SecurityOverview }) {
  return (
    <Card title="Latest actions of admins" actions={<Link href="/admin/audit" className={`${linkStyle} text-[0.8125rem]`}>Audit log</Link>}>
      {data.admin_actions.length === 0
        ? <Empty>No admin action yet.</Empty>
        : <Rows className="-my-2" rows={data.admin_actions.map((item) => [label(item.action), <span key={item.sequence_no} className="whitespace-nowrap text-muted">{dateTime(item.at)}</span>])} />}
    </Card>
  );
}

function Rows({ rows, className = "" }: { rows: [string, ReactNode][]; className?: string }) {
  return (
    <dl className={`divide-y divide-line text-sm ${className}`}>
      {rows.map(([name, value]) => (
        <div key={name} className="flex items-start justify-between gap-6 py-2.5"><dt className="text-soft">{name}</dt><dd className="text-right tabular-nums">{value}</dd></div>
      ))}
    </dl>
  );
}
