"use client";

import { ListChecks, Lock, Pencil } from "lucide-react";
import { useCallback } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Badge, ButtonLink, Card, Empty, Loading, PageHeader } from "@/components/ui";
import { RubricTable } from "@/dashboard/RubricTable";
import { api } from "@/lib/api";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Hackathon, Page, Rubric } from "@/types/api";

export default function RubricsPage() {
  return (
    <RequireRole roles={["organizer", "evaluator", "admin"]}>
      <Rubrics />
    </RequireRole>
  );
}

/** The rubric of every visible hackathon: the approved version, or the newest draft. */
function Rubrics() {
  const { user } = useAuth();
  const load = useCallback(async () => {
    const { items } = await api.get<Page<Hackathon>>("/hackathons?limit=100");
    const rubrics = await Promise.all(items.map((item) => api.get<Rubric[]>(`/hackathons/${item.id}/rubrics`)));
    return items.map((hackathon, index) => ({ hackathon, rubrics: rubrics[index] }));
  }, []);
  const { data, failure, reload } = useLoad(load);
  const organizer = user?.role === "organizer";

  return (
    <>
      <PageHeader title="Rubrics" description="Both AI evaluators and every human evaluator score with exactly these criteria. An approved rubric can never change." />
      {!data && (failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={6} />)}
      {data?.length === 0 && <Card><Empty icon={ListChecks} title="No hackathon yet">Rubrics belong to a hackathon.</Empty></Card>}
      {data?.map(({ hackathon, rubrics }) => {
        const shown = rubrics.find((item) => item.id === hackathon.active_rubric?.id) ?? rubrics[0];
        const older = rubrics.length - 1;
        return (
          <Card key={hackathon.id} flush
            title={hackathon.title}
            description={shown
              ? <>Version {shown.version}: {shown.title}{shown.approved_at && ` · approved ${dateTime(shown.approved_at)}`}{older > 0 && ` · ${older} other ${older === 1 ? "version" : "versions"}`}</>
              : "No rubric yet. Evaluation needs an approved rubric."}
            actions={
              <>
                {shown && <Badge status={shown.status} />}
                {organizer && (
                  <ButtonLink size="sm" href={`/organizer/${hackathon.id}?tab=rubric`}>
                    {shown?.status === "approved" ? <Lock aria-hidden className="size-3.5" /> : <Pencil aria-hidden className="size-3.5" />}
                    {shown ? "Manage versions" : "Create rubric"}
                  </ButtonLink>
                )}
              </>
            }
          >
            {shown && <RubricTable rubric={shown} />}
          </Card>
        );
      })}
    </>
  );
}
