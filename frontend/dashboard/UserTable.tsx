"use client";

import { Users } from "lucide-react";
import { useState } from "react";
import { FilterBar } from "@/components/FilterBar";
import { Alert, Card, Empty, fieldBase, Loading, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { label } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Page, Role, User } from "@/types/api";

const ROLES: Role[] = ["student", "organizer", "evaluator", "admin"];

export function UserTable() {
  const { user: me } = useAuth();
  const [search, setSearch] = useState("");
  const { data, error, reload } = useApi<Page<User>>(`/users?limit=100&q=${encodeURIComponent(search)}`);
  const { busy, error: actionError, run } = useAction();

  return (
    <Card flush title={data ? `${data.items.length} users` : "Users"}>
      <FilterBar search={search} onSearch={setSearch} placeholder="Search by name or email" />
      <div className="px-5"><Alert>{error ?? actionError}</Alert></div>
      {!data && !error && <div className="px-5 pb-5"><Loading /></div>}
      {data?.items.length === 0 && <Empty icon={Users}>No user found.</Empty>}
      {data && data.items.length > 0 && (
        <Table head={["Name", "Email", "Role"]}>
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
                  disabled={busy || user.id === me?.id}
                  value={user.role}
                  onChange={(event) => run(async () => {
                    await api.patch(`/users/${user.id}/role`, { role: event.target.value });
                    await reload();
                  })}
                >
                  {ROLES.map((role) => <option key={role} value={role}>{label(role)}</option>)}
                </select>
              </td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}
