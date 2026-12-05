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
  const { busy, error, run } = useAction();

  const load = useCallback((from: string | null) => run(async () => {
    const page = await api.get<Page<Submission>>(`/submissions?limit=100${from ? `&cursor=${from}` : ""}`);
    setItems((current) => (from ? [...(current ?? []), ...page.items] : page.items));
    setCursor(page.next_cursor);
  }), [run]);
  useEffect(() => { void load(null); }, [load]);

  const hackathons = [...new Map((items ?? []).map((item) => [item.hackathon_id, item.hackathon_title])).entries()];
  const shown = (items ?? []).filter((item) =>
    matches(search, item.project_title, item.team_name)
    && (!hackathon || item.hackathon_id === hackathon)
    && (!status || item.status === status));

  return (
    <>
      <PageHeader title="Submissions" description={user?.role === "evaluator"
        ? "All projects of the hackathons you are assigned to."
        : "Every project handed in to your hackathons, with its evaluation status."} />
      <Alert>{error}</Alert>
      <Card flush title={items ? `${shown.length} of ${items.length} submissions` : "Submissions"}>
        <FilterBar search={search} onSearch={setSearch} placeholder="Search project or team">
          <FilterSelect label="Hackathon" value={hackathon} onChange={setHackathon}
            options={[{ value: "", text: "All hackathons" }, ...hackathons.map(([value, text]) => ({ value, text }))]} />
          <FilterSelect label="Status" value={status} onChange={setStatus}
            options={[{ value: "", text: "All statuses" }, ...STATUSES.map((value) => ({ value, text: statusText(value) }))]} />
        </FilterBar>
        {!items && <div className="px-5 pb-5"><Loading /></div>}
        {items && shown.length === 0 && (
          <Empty icon={FileText} title={items.length ? "No submission matches" : "No submissions yet"}>
            {items.length ? "Change the search or the filters." : "Projects appear here when teams create them."}
          </Empty>
        )}
        {shown.length > 0 && (
          <Table head={["Project", "Hackathon", "Submitted", "Documents", "Status", ""]}>
            {shown.map((item) => (
              <tr key={item.id}>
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
        {cursor && (
          <div className="border-t border-line px-5 py-3">
            <Button look="secondary" size="sm" busy={busy} onClick={() => load(cursor)}>Load more</Button>
          </div>
        )}
      </Card>
    </>
  );
}
