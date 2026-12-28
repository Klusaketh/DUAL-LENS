"use client";

import { Plus, UserPlus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, Field, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { label } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { Hackathon, Team } from "@/types/api";

/** Create a team, see its members, and (as leader) add more. */
export function TeamSection({ hackathon, team, onChange }: {
  hackathon: Hackathon;
  team: Team | undefined;
  onChange: () => Promise<void>;
}) {
  const { user } = useAuth();
  const { busy, error, run } = useAction();
  const [text, setText] = useState("");
  const isLeader = team?.members.some((member) => member.user_id === user?.id && member.member_role === "leader");

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      if (team) await api.post(`/teams/${team.id}/members`, { email: text });
      else await api.post(`/hackathons/${hackathon.id}/teams`, { name: text });
      setText("");
      await onChange();
    });
  }

  return (
    <Card title={team ? `Team ${team.name}` : "Create your team"} description={team ? `${team.members.length} ${team.members.length === 1 ? "member" : "members"}` : "You become the team leader and can add members."}>
      {team && (
        <ul className="space-y-3 text-sm">
          {team.members.map((member) => (
            <li key={member.user_id} className="flex items-center gap-3">
              <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-semibold text-brand">
                {member.full_name.split(" ").map((part) => part[0]).slice(0, 2).join("")}
              </span>
              <span className="min-w-0">
                <span className="block font-medium">{member.full_name}</span>
                <span className="block truncate text-xs text-muted">{label(member.member_role)}, {member.email}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
      {hackathon.registration_open && (!team || isLeader) && (
        <form method="post" onSubmit={submit} className={`space-y-3 ${team ? "mt-4 border-t border-line pt-4" : ""}`}>
          <Field label={team ? "Add a student by email" : "Team name"}>
            <input className={inputStyle} type={team ? "email" : "text"} required minLength={2} value={text}
              onChange={(event) => setText(event.target.value)} />
          </Field>
          <Button type="submit" look={team ? "secondary" : "primary"} busy={busy}>
            {team ? <UserPlus aria-hidden className="size-4" /> : <Plus aria-hidden className="size-4" />}
            {team ? "Add member" : "Create team"}
          </Button>
        </form>
      )}
      {!hackathon.registration_open && (!team || hackathon.submissions_open) && (
        <Alert look="info">
          {team ? "Team registration has closed, so the team can no longer change." : "Team registration is closed for this hackathon."}
        </Alert>
      )}
      <div className="mt-3"><Alert>{error}</Alert></div>
    </Card>
  );
}
