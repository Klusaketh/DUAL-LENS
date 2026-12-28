"use client";

import { PageHeader } from "@/components/ui";
import { UserTable } from "@/dashboard/UserTable";
import { OrganizerRequests } from "@/dashboard/Workspaces";
import { RequireRole } from "@/lib/auth";

export default function UsersPage() {
  return (
    <RequireRole roles={["admin"]}>
      <PageHeader title="Users" description="Find people, change their role or block an account. Your own account is not changeable here." />
      <OrganizerRequests />
      <UserTable />
    </RequireRole>
  );
}
