"use client";

import { Users } from "lucide-react";
import { useState } from "react";
import { ConfirmDialog } from "@/components/Dialog";
import { FilterBar } from "@/components/FilterBar";
import { Alert, Badge, Button, Card, Empty, fieldBase, Loading, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { roleName } from "@/lib/format";
import { useSecondFactorOffered } from "@/lib/health";
import { useAction, useApi } from "@/lib/hooks";
import type { Page, Role, User } from "@/types/api";

const ROLES: Role[] = ["student", "organizer", "evaluator", "admin"];

export function UserTable() {
  const { user: me } = useAuth();
  const [search, setSearch] = useState("");
  const { data, error, reload } = useApi<Page<User>>(`/users?limit=100&q=${encodeURIComponent(search)}`);
  const { busy, error: actionError, run } = useAction();
  const [blocking, setBlocking] = useState<User | null>(null);
  const [resetting, setResetting] = useState<User | null>(null);
  const secondFactor = useSecondFactorOffered();

  const setActive = (user: User, isActive: boolean) => run(async () => {
    await api.patch(`/users/${user.id}/status`, { is_active: isActive });
    await reload();
    setBlocking(null);
  });

  const resetFactor = (user: User) => run(async () => {
    await api.delete(`/users/${user.id}/second-factor`);
    setResetting(null);
  });

  return (
    <Card flush title={data ? `${data.items.length} users` : "Users"}>
      <FilterBar search={search} onSearch={setSearch} placeholder="Search by name or email" />
      <div className="px-5"><Alert>{error ?? (blocking || resetting ? null : actionError)}</Alert></div>
      {!data && !error && <div className="px-5 pb-5"><Loading /></div>}
      {data?.items.length === 0 && <Empty icon={Users}>No user found.</Empty>}
      {data && data.items.length > 0 && (
        <Table head={["Name", "Email", "Role", "Account"]}>
          {data.items.map((user) => (
            <tr key={user.id}>
              <td className="whitespace-nowrap font-medium">
                {user.full_name}{user.id === me?.id && <span className="ml-2 text-xs font-normal text-muted">(you)</span>}
              </td>
              <td className="text-soft">{user.email}</td>
              <td className="w-44">
                <select
                  aria-label={`Role of ${user.full_name}`}
                  className={`${fieldBase} h-8 w-full px-2`}
                  disabled={busy || !user.is_active || user.id === me?.id}
                  value={user.role}
                  onChange={(event) => run(async () => {
                    await api.patch(`/users/${user.id}/role`, { role: event.target.value });
                    await reload();
                  })}
                >
                  {ROLES.map((role) => <option key={role} value={role}>{roleName(role)}</option>)}
                </select>
              </td>
              <td className={secondFactor ? "w-72" : "w-44"}>
                <span className="flex items-center justify-between gap-3">
                  <Badge status={user.is_active ? "valid" : "failed"} text={user.is_active ? "Active" : "Blocked"} />
                  {secondFactor && user.id !== me?.id && (
                    <Button look="ghost" size="sm" disabled={busy} aria-label={`Reset the second login step of ${user.full_name}`} onClick={() => setResetting(user)}>Reset step 2</Button>
                  )}
                  {user.id !== me?.id && (user.is_active
                    ? <Button look="ghost" size="sm" disabled={busy} aria-label={`Block ${user.full_name}`} onClick={() => setBlocking(user)}>Block</Button>
                    : <Button look="ghost" size="sm" disabled={busy} aria-label={`Unblock ${user.full_name}`} onClick={() => setActive(user, true)}>Unblock</Button>)}
                </span>
              </td>
            </tr>
          ))}
        </Table>
      )}
      <ConfirmDialog open={blocking !== null} title={`Block ${blocking?.full_name}?`} action="Block the account" busy={busy}
        error={actionError} onConfirm={() => blocking && void setActive(blocking, false)} onClose={() => setBlocking(null)}>
        <p>All logins of this person end immediately, and a new login is refused. Projects, scores and decisions stay. You can unblock the account at any time.</p>
      </ConfirmDialog>
      <ConfirmDialog open={resetting !== null} title={`Reset the second login step of ${resetting?.full_name}?`} action="Reset the second step" busy={busy}
        error={actionError} onConfirm={() => resetting && void resetFactor(resetting)} onClose={() => setResetting(null)}>
        <p>Do this only when you are sure who asks, for example in person or on the phone. A stranger with the password could ask for it too.</p>
        <p>The connected apps stop working and all logins of this person end. The next login asks for a new app when the role needs one.</p>
      </ConfirmDialog>
    </Card>
  );
}
