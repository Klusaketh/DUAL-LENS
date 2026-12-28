"use client";

import { ExternalLink, ListChecks, Plus, Trophy } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { Dialog } from "@/components/Dialog";
import { ErrorState } from "@/components/ErrorState";
import { Menu } from "@/components/Menu";
import { Alert, Badge, Button, Card, Empty, Field, inputStyle, linkStyle, Loading, PageHeader, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { RequireRole } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Hackathon, Page } from "@/types/api";

export default function HackathonsPage() {
  return (
    <RequireRole roles={["organizer"]}>
      <Suspense fallback={<Loading />}>
        <MyHackathons />
      </Suspense>
    </RequireRole>
  );
}

function MyHackathons() {
  const { data, failure, reload } = useApi<Page<Hackathon>>("/hackathons?limit=100");
  const router = useRouter();
  // The address says whether the dialog is open, so "Create a hackathon" works from every page, also this one.
  const creating = useSearchParams().has("new");
  const setCreating = (open: boolean) =>
    router.replace(open ? "/organizer/hackathons?new=1" : "/organizer/hackathons", { scroll: false });
  const newButton = <Button onClick={() => setCreating(true)}><Plus aria-hidden className="size-4" /> New hackathon</Button>;
  return (
    <>
      <PageHeader title="Hackathons" description="Everything you organize: deadlines, rubrics and the state of each event." actions={newButton} />
      <Dialog open={creating} title="New hackathon" description="You can open it for submissions after a rubric is approved." wide onClose={() => setCreating(false)}>
        <CreateForm onCancel={() => setCreating(false)} />
      </Dialog>
      <Card flush>
        {!data && (failure
          ? <ErrorState className="border-0 shadow-none" failure={failure} onRetry={reload} />
          : <div className="p-5"><Loading /></div>)}
        {data?.items.length === 0 && (
          <Empty icon={Trophy} title="No hackathon yet" action={newButton}>Create your first hackathon to collect submissions.</Empty>
        )}
        {data && data.items.length > 0 && (
          <Table className="[&_thead]:border-t-0 [&_thead]:rounded-t-xl" head={["Hackathon", "Status", "Submission deadline", "Rubric", ""]}>
            {data.items.map((hackathon) => (
              <tr key={hackathon.id}>
                <td className="min-w-60">
                  <Link className={linkStyle} href={`/organizer/${hackathon.id}`}>{hackathon.title}</Link>
                  {hackathon.description && <p className="line-clamp-1 text-xs text-muted">{hackathon.description}</p>}
                </td>
                <td><Badge status={hackathon.status} /></td>
                <td className="whitespace-nowrap text-soft">{dateTime(hackathon.submission_deadline)}</td>
                <td className="whitespace-nowrap text-soft">
                  {hackathon.active_rubric ? `Version ${hackathon.active_rubric.version} approved` : <span className="text-warning-ink">Not approved yet</span>}
                </td>
                <td className="w-10 text-right">
                  <Menu label={`Actions for ${hackathon.title}`} items={[
                    { text: "Open hackathon", href: `/organizer/${hackathon.id}`, icon: <ExternalLink aria-hidden className="size-4 text-muted" /> },
                    { text: "Edit rubric", href: `/organizer/${hackathon.id}?tab=rubric`, icon: <ListChecks aria-hidden className="size-4 text-muted" /> },
                  ]} />
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}

function CreateForm({ onCancel }: { onCancel: () => void }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [values, setValues] = useState({ title: "", description: "", problem_statement: "", deadline: "", registration: "" });
  const bind = (name: keyof typeof values) => ({
    className: inputStyle,
    value: values[name],
    onChange: (event: { target: { value: string } }) => setValues({ ...values, [name]: event.target.value }),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      const { deadline, registration, ...body } = values;
      const created = await api.post<Hackathon>("/hackathons", {
        ...body,
        submission_deadline: new Date(deadline).toISOString(), // local time -> UTC
        registration_deadline: registration ? new Date(registration).toISOString() : null,
      });
      router.push(`/organizer/${created.id}`);
    });
  }

  return (
    <form method="post" onSubmit={submit} className="space-y-4">
      <Field label="Title"><input {...bind("title")} required minLength={3} maxLength={200} autoFocus /></Field>
      <Field label="Short description (optional)"><input {...bind("description")} maxLength={5000} /></Field>
      <Field label="Problem statement" hint="Both AI evaluators read this text.">
        <textarea {...bind("problem_statement")} rows={4} required maxLength={20000} />
      </Field>
      <div className="grid gap-4 md:grid-cols-2">
        <Field label="Submission deadline" hint="In your local time.">
          <input {...bind("deadline")} type="datetime-local" required />
        </Field>
        <Field label="Team registration deadline (optional)" hint="Teams can form and change until then. Empty: until the submission deadline.">
          <input {...bind("registration")} type="datetime-local" max={values.deadline || undefined} />
        </Field>
      </div>
      <Alert>{error}</Alert>
      <div className="flex justify-end gap-2 border-t border-line pt-4">
        <Button look="secondary" onClick={onCancel}>Cancel</Button>
        <Button type="submit" busy={busy}>Create hackathon</Button>
      </div>
    </form>
  );
}
