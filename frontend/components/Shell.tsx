"use client";

import {
  ChevronsUpDown, FlaskConical, Keyboard, LogOut, Menu as MenuIcon, PanelLeftClose, PanelLeftOpen, Plus, Search,
  Settings, X,
} from "lucide-react";
import { MotionConfig } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { CommandPalette, type Command } from "@/components/CommandPalette";
import { Logo, LogoMark } from "@/components/Logo";
import { Menu } from "@/components/Menu";
import { activeItem, NAV, PUBLIC_PAGES, SETTINGS, WORKSPACES, type NavItem } from "@/components/navigation";
import { ConnectionBanner, SessionNotice } from "@/components/SessionNotices";
import { ShortcutsDialog } from "@/components/ShortcutsDialog";
import { Kbd } from "@/components/ui";
import { HOME, useAuth } from "@/lib/auth";
import { label } from "@/lib/format";
import { useMockMode } from "@/lib/health";
import { dialogOpen, isModKey, isTyping, useModLabel, usePreference } from "@/lib/keyboard";
import type { User } from "@/types/api";

export { PUBLIC_PAGES } from "@/components/navigation";

const initials = (name: string) => name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase();

const DESKTOP = "(min-width: 1024px)";
function useDesktop(): boolean {
  return useSyncExternalStore(
    (notify) => {
      const query = window.matchMedia(DESKTOP);
      query.addEventListener("change", notify);
      return () => query.removeEventListener("change", notify);
    },
    () => window.matchMedia(DESKTOP).matches,
    () => true,
  );
}

/** Navigation, mode banner and page width for every application page. */
export function Shell({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const path = usePathname();
  return (
    <MotionConfig reducedMotion="user">
      {user && !path.startsWith("/certificates/") && !PUBLIC_PAGES.includes(path) ? <AppFrame user={user} path={path}>{children}</AppFrame> : <main>{children}</main>}
    </MotionConfig>
  );
}

function AppFrame({ user, path, children }: { user: User; path: string; children: ReactNode }) {
  const { logout, expired } = useAuth();
  const [collapsed, setCollapsed] = usePreference("dual-lens-sidebar-collapsed");
  const [palette, setPalette] = useState(false);
  const [help, setHelp] = useState(false);
  const [session, setSession] = useState(false);
  const desktop = useDesktop();
  // A student has two pages and nothing to search, so students get no search bar and no palette.
  const searchable = user.role !== "student";

  // The session dialog opens by itself once, when the server ends the login.
  useEffect(() => {
    if (expired) setSession(true);
  }, [expired]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (searchable && isModKey(event, "k")) {
        event.preventDefault(); // the browser would focus its own address bar
        setPalette((open) => !open);
        return;
      }
      if (event.ctrlKey || event.metaKey || event.altKey || isTyping(event.target) || dialogOpen()) return;
      if (event.key === "?") {
        event.preventDefault();
        setHelp(true);
      } else if (event.key === "/") {
        const search = document.querySelector<HTMLInputElement>("[data-page-search]");
        if (search) {
          event.preventDefault();
          search.focus();
        }
      } else if (event.key === "[" && window.matchMedia(DESKTOP).matches) {
        setCollapsed(!collapsed);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [collapsed, setCollapsed, searchable]);

  const actions: Command[] = [
    ...(user.role === "organizer"
      ? [{ id: "a-new", group: "Actions", icon: Plus, title: "Create a hackathon", keywords: "new event add", href: "/organizer/hackathons?new=1" }]
      : []),
    { id: "a-keys", group: "Actions", icon: Keyboard, title: "Keyboard shortcuts", keywords: "keys help", shortcut: "?", run: () => setHelp(true) },
    ...(desktop
      ? [{
        id: "a-sidebar", group: "Actions", icon: collapsed ? PanelLeftOpen : PanelLeftClose, shortcut: "[",
        title: collapsed ? "Expand the sidebar" : "Collapse the sidebar", keywords: "navigation menu", run: () => setCollapsed(!collapsed),
      }]
      : []),
    { id: "a-logout", group: "Actions", icon: LogOut, title: "Log out", keywords: "sign out exit", run: logout },
  ];

  return (
    <div className={`transition-[padding] duration-200 ease-out ${collapsed ? "lg:pl-16" : "lg:pl-60"}`}>
      <a href="#content" className="sr-only z-50 rounded-lg bg-brand px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to the content
      </a>
      <aside id="sidebar" className={`fixed inset-y-0 left-0 z-30 hidden border-r border-line bg-canvas transition-[width] duration-200 ease-out lg:block ${collapsed ? "w-16" : "w-60"}`}>
        <Sidebar user={user} path={path} collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      </aside>
      <MockBanner />
      <ConnectionBanner />
      <SessionNotice open={session} onOpenChange={setSession} />
      <TopBar user={user} path={path} onSearch={searchable ? () => setPalette(true) : undefined} onHelp={() => setHelp(true)} />
      <main id="content" className="mx-auto max-w-[80rem] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</main>
      {searchable && (
        <CommandPalette key={user.id} role={user.role} open={palette} actions={actions} onClose={() => setPalette(false)} />
      )}
      <ShortcutsDialog open={help} palette={searchable} onClose={() => setHelp(false)} />
    </div>
  );
}

export function MockBanner() {
  if (!useMockMode()) return null;
  return (
    <p className="flex items-center justify-center gap-2 border-b border-warning/25 bg-warning-bg px-4 py-2 text-center text-xs font-medium text-warning-ink sm:text-[0.8125rem]">
      <FlaskConical aria-hidden className="size-4 shrink-0 text-warning" />
      Mock mode: all scores are scripted test answers. No AI model reads the submissions.
    </p>
  );
}

function Sidebar({ user, path, collapsed = false, onToggle }: {
  user: User;
  path: string;
  collapsed?: boolean;
  onToggle?: () => void;
}) {
  const items = NAV[user.role];
  const active = activeItem([...items, SETTINGS], path);
  const link = (item: NavItem) => (
    <Link
      key={item.href}
      href={item.href}
      title={collapsed ? item.text : undefined}
      aria-current={item === active ? "page" : undefined}
      className={`flex h-9 items-center gap-3 rounded-lg text-sm transition-colors ${collapsed ? "justify-center px-0" : "px-2.5"} ${item === active ? "bg-surface font-medium text-ink shadow-[0_1px_2px_rgb(23_25_29/0.06)] ring-1 ring-line" : "text-soft hover:bg-subtle/70 hover:text-ink"}`}
    >
      <item.icon aria-hidden className={`size-4 shrink-0 ${item === active ? "text-brand" : "text-muted"}`} strokeWidth={1.75} />
      <span className={collapsed ? "sr-only" : "truncate"}>{item.text}</span>
    </Link>
  );
  const ToggleIcon = collapsed ? PanelLeftOpen : PanelLeftClose;
  return (
    <div className="flex h-full flex-col">
      <Link href={HOME[user.role]} aria-label="Dual Lens, start page"
        className={`flex h-14 shrink-0 items-center border-b border-line ${collapsed ? "justify-center" : "px-5"}`}>
        {collapsed ? <LogoMark /> : <Logo />}
      </Link>
      <nav aria-label="Main" className={`flex flex-1 flex-col overflow-y-auto ${collapsed ? "p-2.5" : "p-3"}`}>
        <p className={collapsed ? "sr-only" : "px-2.5 pb-2.5 pt-1 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-muted"}>
          {WORKSPACES[user.role]}
        </p>
        <div className="space-y-0.5">{items.map(link)}</div>
        <div className="mt-auto space-y-0.5 border-t border-line pt-3">
          {link(SETTINGS)}
          {onToggle && (
            <button type="button" onClick={onToggle} aria-controls="sidebar" aria-expanded={!collapsed}
              aria-label={collapsed ? "Expand the sidebar" : "Collapse the sidebar"} title={collapsed ? "Expand the sidebar ( [ )" : undefined}
              className={`flex h-9 w-full items-center gap-3 rounded-lg text-sm text-muted transition-colors hover:bg-subtle/70 hover:text-ink ${collapsed ? "justify-center" : "px-2.5"}`}>
              <ToggleIcon aria-hidden className="size-4 shrink-0" strokeWidth={1.75} />
              {!collapsed && <span aria-hidden className="flex flex-1 items-center justify-between">Collapse <Kbd>[</Kbd></span>}
            </button>
          )}
        </div>
      </nav>
    </div>
  );
}

/** Without `onSearch` the top bar has no search button (students). */
function TopBar({ user, path, onSearch, onHelp }: { user: User; path: string; onSearch?: () => void; onHelp: () => void }) {
  const { logout } = useAuth();
  const mod = useModLabel();
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => drawer.current?.close(), [path]);
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-line bg-canvas/85 px-4 backdrop-blur sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-2">
        <button type="button" aria-label="Open the menu" onClick={() => drawer.current?.showModal()}
          className="-ml-1.5 flex size-10 items-center justify-center rounded-lg text-soft transition-colors hover:bg-subtle lg:hidden">
          <MenuIcon aria-hidden className="size-5" />
        </button>
        <Link href={HOME[user.role]} className="lg:hidden"><Logo /></Link>
        <p className="hidden truncate text-sm text-muted lg:block">{WORKSPACES[user.role]}</p>
      </div>
      <div className="flex items-center gap-1.5 sm:gap-3">
        {onSearch && (
          <button type="button" onClick={onSearch} aria-label="Search and jump to pages"
            className="flex size-10 items-center justify-center gap-2 rounded-lg text-soft transition-colors hover:bg-subtle sm:h-9 sm:w-48 sm:justify-start sm:border sm:border-line sm:bg-surface sm:px-3 sm:text-muted sm:shadow-card sm:hover:border-line-strong sm:hover:bg-surface lg:w-72">
            <Search aria-hidden className="size-4 shrink-0" />
            <span className="hidden min-w-0 flex-1 whitespace-nowrap text-left text-sm sm:block lg:hidden">Search…</span>
            <span className="hidden min-w-0 flex-1 whitespace-nowrap text-left text-sm lg:block">Search or jump to…</span>
            <span className="hidden items-center gap-0.5 sm:flex"><Kbd>{mod}</Kbd><Kbd>K</Kbd></span>
          </button>
        )}
        <Menu
          label="Your account"
          trigger={
            <span className="flex items-center gap-2.5 rounded-lg py-1 pl-1 pr-2 transition-colors hover:bg-subtle">
              <span aria-hidden className="flex size-8 items-center justify-center rounded-full bg-accent text-xs font-semibold text-brand">
                {initials(user.full_name)}
              </span>
              <span className="hidden text-left sm:block">
                <span className="block text-sm font-medium leading-tight">{user.full_name}</span>
                <span className="block text-xs leading-tight text-muted">{label(user.role)}</span>
              </span>
              <ChevronsUpDown aria-hidden className="size-3.5 text-muted" />
              <span className="sr-only">Open the account menu of {user.full_name}</span>
            </span>
          }
          items={[
            { text: "Settings", href: "/settings", icon: <Settings aria-hidden className="size-4 text-muted" /> },
            { text: "Keyboard shortcuts", onSelect: onHelp, icon: <Keyboard aria-hidden className="size-4 text-muted" /> },
            { text: "Log out", onSelect: logout, icon: <LogOut aria-hidden className="size-4 text-muted" /> },
          ]}
        />
      </div>
      <dialog
        ref={drawer}
        aria-label="Menu"
        onClick={(event) => event.target === event.currentTarget && drawer.current?.close()}
        className="drawer m-0 h-dvh max-h-none w-64 max-w-[85vw] border-r border-line bg-canvas p-0 text-ink"
      >
        <button type="button" aria-label="Close the menu" onClick={() => drawer.current?.close()}
          className="absolute right-3 top-3 z-10 flex size-8 items-center justify-center rounded-lg text-muted hover:bg-subtle hover:text-ink">
          <X aria-hidden className="size-4" />
        </button>
        <Sidebar user={user} path={path} />
      </dialog>
    </header>
  );
}
