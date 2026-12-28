// The pages of every role. The sidebar and the command palette both read this list.

import {
  ChartColumn, ClipboardCheck, Columns2, FileText, LayoutDashboard, ListChecks, ScrollText, Settings, ShieldCheck, Trophy, Users,
  type LucideIcon,
} from "lucide-react";
import type { Role } from "@/types/api";

export interface NavItem {
  href: string;
  text: string;
  icon: LucideIcon;
  /** Other pages that belong to this item. */
  also?: string[];
  /** Extra words the command palette searches for. */
  keywords?: string;
}

export const SETTINGS: NavItem = { href: "/settings", text: "Settings", icon: Settings, keywords: "profile account name system status" };

/** Every role sees only the pages its permissions allow. The backend checks them again. */
export const NAV: Record<Role, NavItem[]> = {
  student: [{ href: "/student", text: "My hackathons", icon: Trophy, also: ["/student/"], keywords: "projects team submit result" }],
  organizer: [
    { href: "/organizer", text: "Dashboard", icon: LayoutDashboard, keywords: "home overview start" },
    { href: "/organizer/hackathons", text: "Hackathons", icon: Trophy, also: ["/organizer/"], keywords: "events" },
    { href: "/submissions", text: "Submissions", icon: FileText, also: ["/submissions/"], keywords: "projects teams" },
    { href: "/rubrics", text: "Rubrics", icon: ListChecks, keywords: "criteria scoring" },
    { href: "/evaluations", text: "Evaluations", icon: Columns2, keywords: "ai results compare models" },
    { href: "/reviews", text: "Judge decisions", icon: ClipboardCheck, also: ["/reviews/"], keywords: "human reviews manual evaluator" },
    { href: "/reports", text: "Reports", icon: ChartColumn, also: ["/reports/"], keywords: "statistics csv export similar plagiarism copies" },
  ],
  evaluator: [
    { href: "/evaluator", text: "My decisions", icon: ClipboardCheck, also: ["/reviews/"], keywords: "queue pending decisions home" },
    { href: "/submissions", text: "Submissions", icon: FileText, also: ["/submissions/"], keywords: "projects teams" },
    { href: "/rubrics", text: "Rubrics", icon: ListChecks, keywords: "criteria scoring" },
  ],
  admin: [
    { href: "/admin", text: "Dashboard", icon: LayoutDashboard, keywords: "home overview start" },
    { href: "/submissions", text: "Submissions", icon: FileText, also: ["/submissions/"], keywords: "projects teams" },
    { href: "/rubrics", text: "Rubrics", icon: ListChecks, keywords: "criteria scoring" },
    { href: "/evaluations", text: "Evaluations", icon: Columns2, keywords: "ai results compare models" },
    { href: "/reviews", text: "Judge decisions", icon: ClipboardCheck, also: ["/reviews/"], keywords: "human reviews manual evaluator" },
    { href: "/reports", text: "Reports", icon: ChartColumn, also: ["/reports/"], keywords: "statistics csv export similar plagiarism copies" },
    { href: "/admin/users", text: "Users", icon: Users, keywords: "roles people accounts" },
    { href: "/admin/security", text: "Security", icon: ShieldCheck, keywords: "events failed logins uploads worker backup health system" },
    { href: "/admin/audit", text: "Audit log", icon: ScrollText, keywords: "hash chain history" },
  ],
};

export const WORKSPACES: Record<Role, string> = {
  student: "Student workspace",
  organizer: "Organizer workspace",
  evaluator: "Judge workspace",
  admin: "Administration",
};

/** The public website, the login and the privacy notice have their own layout. */
export const PUBLIC_PAGES = ["/", "/login", "/privacy", "/presentation"];

export function activeItem(items: NavItem[], path: string): NavItem | undefined {
  return items.find((item) => item.href === path) ?? items.find((item) => item.also?.some((start) => path.startsWith(start)));
}
