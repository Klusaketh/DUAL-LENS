"use client";

import { PageHeader } from "@/components/ui";
import { UserTable } from "@/dashboard/UserTable";
import { RequireRole } from "@/lib/auth";

export default function UsersPage() {
  return (
    <RequireRole roles={["admin"]}>
      <PageHeader title="Users" description="Find people and change their role. You cannot change your own role." />
      <UserTable />
    </RequireRole>
  );
}
