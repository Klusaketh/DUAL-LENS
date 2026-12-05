"use client";

import { Dashboard } from "@/dashboard/Dashboard";
import { RequireRole } from "@/lib/auth";

export default function AdminDashboardPage() {
  return (
    <RequireRole roles={["admin"]}>
      <Dashboard role="admin" />
    </RequireRole>
  );
}
