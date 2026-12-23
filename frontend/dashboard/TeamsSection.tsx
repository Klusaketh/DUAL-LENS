"use client";

import { UserMinus, Users } from "lucide-react";
import { useState } from "react";
import { Dialog } from "@/components/Dialog";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Empty, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, label } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Hackathon, Team } from "@/types/api";

interface Removal {
  team: Team;
  userId: string;
  name: string;
}

/** All teams and their members. Before the registration deadline the organizer can remove a member. */
export function TeamsSection({ hackathon }: { hackathon: Hackathon }) {
  const { data: teams, failure, reload } = useApi<Team[]>(`/hackathons/${hackathon.id}/teams`);
  const { busy, error, run } = useAction();
  const [removal, setRemoval] = useState<Removal | null>(null);
  const people = teams?.reduce((sum, team) => sum + team.members.length, 0) ?? 0;

  const confirm = () =>
    removal && run(async () => {
      await api.delete(`/hackathons/${hackathon.id}/teams/${removal.team.id}/members/${removal.userId}`);
      setRemoval(null);
      await reload();
    });

  if (!teams) return failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={4} />;
  return (
    <Card
      title="Teams and participants"
      description={`${teams.length} ${teams.length === 1 ? "team" : "teams"}, ${people} ${people === 1 ? "participant" : "participants"}. ${
        hackathon.registration_open
          ? `Members can be removed until ${dateTime(hackathon.registration_deadline ?? hackathon.submission_deadline)}, except leaders and teams that have submitted.`
          : "Team registration is closed, so teams can no longer change."}`}
    >
      {teams.length === 0 && <Empty icon={Users}>No team has registered yet.</Empty>}
      <ul className="divide-y divide-line">
        {teams.map((team) => {
          const locked = !hackathon.registration_open || (team.submission_status != null && team.submission_status !== "draft");
          return (
            <li key={team.id} className="py-4 first:pt-0 last:pb-0">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-medium">{team.name}</h3>
                <Badge status={team.submission_status ?? "none"} text={team.submission_status ? undefined : "No project yet"} />
              </div>
              <ul className="mt-2 space-y-1.5 text-sm">
                {team.members.map((member) => (
                  <li key={member.user_id} className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="min-w-0 flex-1">
                      {member.full_name} <span className="text-xs text-muted">{label(member.member_role)}, {member.email}</span>
                    </span>
                    {!locked && member.member_role !== "leader" && (
                      <Button look="secondary" size="sm" onClick={() => setRemoval({ team, userId: member.user_id, name: member.full_name })}>
                        <UserMinus aria-hidden className="size-4" /> Remove
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            </li>
          );
        })}
      </ul>
      <Dialog open={removal !== null} title="Remove this member?" onClose={() => setRemoval(null)}
        description={removal ? `${removal.name} leaves team ${removal.team.name}. They can join another team before the registration deadline. This is recorded in the audit log.` : undefined}>
        <Alert>{error}</Alert>
        <div className="mt-4 flex justify-end gap-2">
          <Button look="secondary" onClick={() => setRemoval(null)}>Cancel</Button>
          <Button look="danger" busy={busy} onClick={() => void confirm()}>Remove member</Button>
        </div>
      </Dialog>
    </Card>
  );
}
