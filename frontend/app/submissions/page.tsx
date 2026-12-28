"use client";

import { ExternalLink, FileText, Trophy } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { FilterBar, FilterSelect, matches } from "@/components/FilterBar";
import { Menu } from "@/components/Menu";
import { Alert, Badge, Button, Card, Empty, linkStyle, Loading, PageHeader, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime, statusText } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { Page, Submission, SubmissionStatus } from "@/types/api";

const STATUSES: SubmissionStatus[] = [
  "draft", "awaiting_evaluations", "evaluating", "awaiting_verification", "auto_finalized",
  "manual_review_required", "manually_finalized", "failed",
];

export default function SubmissionsPage() {
  return (
    <RequireRole roles={["organizer", "evaluator", "admin"]}>
      <Submissions />
    </RequireRole>
  );
}

function Submissions() {
  const { user } = useAuth();
  const [items, setItems] = useState<Submission[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [hackathon, setHackathon] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("newest");
  const [since, setSince] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [selection, setSelection] = useState<string[]>([]);
  const canExport = user?.role === "admin" || user?.role === "organizer";
  const { busy, error, run } = useAction();
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search), 200);
    return () => clearTimeout(timer);
  }, [search]);
  useEffect(() => { setPage(0); setSelection([]); }, [sort, query, status, hackathon, since]);

  const load = useCallback((from: string | null) => run(async () => {
    const page = await api.get<Page<Submission>>(`/submissions?limit=100${from ? `&cursor=${from}` : ""}`);
    setItems((current) => (from ? [...(current ?? []), ...page.items] : page.items));
    setCursor(page.next_cursor);
  }), [run]);
  useEffect(() => { void load(null); }, [load]);

  const hackathons = [...new Map((items ?? []).map((item) => [item.hackathon_id, item.hackathon_title])).entries()];
  const shown = (items ?? []).filter((item) =>
    matches(query, item.project_title, item.team_name)
    && (!hackathon || item.hackathon_id === hackathon)
    && (!status || item.status === status)
    && (!since || (item.submitted_at && Date.parse(item.submitted_at) >= Date.parse(`${since}T00:00:00`))))
    .sort((a,b) => {
      if (sort === "title") return a.project_title.localeCompare(b.project_title);
      if (sort === "files") return b.files.length - a.files.length;
      if (!a.submitted_at || !b.submitted_at) return Number(!!b.submitted_at) - Number(!!a.submitted_at);
      return (Date.parse(b.submitted_at) - Date.parse(a.submitted_at)) * (sort === "oldest" ? -1 : 1);
    });
  const pageSize = 10;
  const pages = Math.ceil(shown.length / pageSize);
  const visible = shown.slice(page * pageSize, (page + 1) * pageSize);
  const chosen = visible.filter(item => selection.includes(item.id));
  const venues = new Set(chosen.map(item => item.hackathon_id));
  const all = chosen.length === visible.length;
  const checkbox = (item: Submission) => (
    <input className="size-4 shrink-0 accent-brand" type="checkbox" aria-label={`Select ${item.project_title}`}
      checked={selection.includes(item.id)} onChange={e => setSelection(e.target.checked
        ? [...selection, item.id] : selection.filter(id => id !== item.id))}/>
  );
  const changePage = (next: number) => { setPage(next); setSelection([]); };
  const exportChosen = () => run(async () => {
    if (!chosen.length || venues.size !== 1) return;
    const params = new URLSearchParams();
    chosen.forEach(item => params.append("project", item.id));
    await api.download(`/reports/hackathons/${chosen[0].hackathon_id}/export.csv?${params}`, "selected-projects.csv");
  });

  return (
    <>
      <PageHeader title="Submissions" description={user?.role === "evaluator"
        ? "All projects of the hackathons you are assigned to."
        : "Every project handed in to your hackathons, with its evaluation status."} />
      <Alert>{error}</Alert>
      <Card flush title={items ? `${shown.length} of ${items.length}${cursor ? " loaded" : ""} submissions` : "Submissions"}>
        <FilterBar search={search} onSearch={setSearch} placeholder="Search project or team">
          <FilterSelect label="Hackathon" value={hackathon} onChange={setHackathon}
            options={[{ value: "", text: "All hackathons" }, ...hackathons.map(([value, text]) => ({ value, text }))]} />
          <FilterSelect label="Status" value={status} onChange={setStatus}
            options={[{ value: "", text: "All statuses" }, ...STATUSES.map((value) => ({ value, text: statusText(value) }))]} />
          <FilterSelect label="Sort projects" value={sort} onChange={setSort} options={[
            {value: "newest", text: "Newest first"}, {value: "oldest", text: "Oldest first"},
            {value: "title", text: "Project A–Z"}, {value: "files", text: "Most documents"},
          ]} />
          <label className="flex min-w-0 flex-wrap items-center gap-2 text-sm text-soft max-sm:grow">From
            <input type="date" className="min-w-0 grow rounded-md border border-line bg-canvas px-2 py-1.5"
              value={since} onChange={event => setSince(event.target.value)} />
          </label>
          {(search || hackathon || status || since || sort !== "newest") && <Button look="secondary" size="sm"
            onClick={() => { setStatus(""); setSearch(""); setQuery(""); setHackathon(""); setSince(""); setSort("newest"); }}>
            Clear filters
          </Button>}
        </FilterBar>
        {canExport && visible.length > 0 &&
          <div className="flex flex-wrap items-center gap-4 border-t border-line px-5 py-3 text-sm">
            <label className="flex items-center gap-2 text-soft">
              <input type="checkbox" checked={all} className="size-4 accent-brand"
                onChange={() => setSelection(all ? [] : visible.map(item => item.id))}/> Select page
            </label>
            <span aria-live="polite" className="text-muted">{chosen.length} selected</span>
            {venues.size > 1 && <span className="text-warning-ink">Select projects from one hackathon to export.</span>}
            <Button size="sm" look="secondary" className="ml-auto" disabled={venues.size !== 1} busy={busy}
              onClick={exportChosen}>Export selected CSV</Button>
          </div>}
        <ul className="divide-y divide-line md:hidden">
          {visible.map(item => <li key={item.id} className="flex items-start gap-3 border-t border-line px-5 py-4">
            {canExport && checkbox(item)}
            <div className="min-w-0 space-y-2 break-words text-sm">
              <Link href={`/submissions/${item.id}`} className={linkStyle}>{item.project_title}</Link>
              <p className="text-soft">{item.team_name} · {item.hackathon_title}</p>
              <p className="text-xs text-muted">{item.submitted_at ? dateTime(item.submitted_at) : "Not yet submitted"} · {item.files.length} {item.files.length === 1 ? "file" : "files"}</p>
              <Badge status={item.status} />
            </div>
          </li>)}
        </ul>
        {!items && <div className="px-5 pb-5"><Loading /></div>}
        {items && shown.length === 0 && (
          <Empty icon={FileText} title={items.length ? "No submission matches" : "No submissions yet"}>
            {items.length ? "Change the search or the filters." : "Projects appear here when teams create them."}
          </Empty>
        )}
        {shown.length > 0 && (
          <Table className="hidden md:block" head={[...(canExport ? ["Select"] : []), "Project", "Hackathon", "Submitted", "Documents", "Status", ""]}>
            {visible.map((item) => (
              <tr key={item.id}>
                {canExport && <td>{checkbox(item)}</td>}
                <td className="min-w-52">
                  <Link href={`/submissions/${item.id}`} className={linkStyle}>{item.project_title}</Link>
                  <p className="text-xs text-muted">{item.team_name}</p>
                </td>
                <td className="min-w-40 text-soft">{item.hackathon_title}</td>
                <td className="whitespace-nowrap text-soft">{item.submitted_at ? dateTime(item.submitted_at) : "Not yet"}</td>
                <td className="tabular-nums text-soft">{item.files.length}</td>
                <td><Badge status={item.status} /></td>
                <td className="w-10 text-right">
                  <Menu label={`Actions for ${item.project_title}`} items={[
                    { text: "Open evaluation", href: `/submissions/${item.id}`, icon: <ExternalLink aria-hidden className="size-4 text-muted" /> },
                    ...(user?.role === "organizer"
                      ? [{ text: "Open hackathon", href: `/organizer/${item.hackathon_id}`, icon: <Trophy aria-hidden className="size-4 text-muted" /> }]
                      : []),
                  ]} />
                </td>
              </tr>
            ))}
          </Table>
        )}
        {pages > 1 && <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3">
          <Button look="secondary" size="sm" disabled={!page} onClick={() => changePage(page-1)}>Previous</Button>
          <span className="text-sm text-muted" aria-live="polite">Page {page+1} of {pages}</span>
          <Button look="secondary" size="sm" disabled={page+1 >= pages} onClick={() => changePage(page+1)}>Next</Button>
        </div>}
        {cursor && (
          <div className="border-t border-line px-5 py-3">
            <Button look="secondary" size="sm" busy={busy} onClick={() => load(cursor)}>Load more</Button>
          </div>
        )}
      </Card>
    </>
  );
}
