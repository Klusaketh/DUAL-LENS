"use client";

import {
  ChevronsUpDown, Keyboard, LogOut, Menu as MenuIcon, Moon, PanelLeftClose, PanelLeftOpen, Plus, Search, Settings, Sun, X,
} from "lucide-react";
import { MotionConfig } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { CommandPalette, type Command } from "@/components/CommandPalette";
import { Brand, LogoMark } from "@/components/Logo";
import { Menu } from "@/components/Menu";
import { activeItem, NAV, PUBLIC_PAGES, SETTINGS, WORKSPACES, type NavItem } from "@/components/navigation";
import { ConnectionBanner, SessionNotice } from "@/components/SessionNotices";
import { ShortcutsDialog } from "@/components/ShortcutsDialog";
import { HOME, useAuth } from "@/lib/auth";
import { initials, roleName } from "@/lib/format";
import { useMockMode } from "@/lib/health";
import { dialogOpen, isModKey, isTyping, useModLabel, usePreference } from "@/lib/keyboard";
import type { User } from "@/types/api";

export { PUBLIC_PAGES } from "@/components/navigation";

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
      {user && !path.startsWith("/certificates/") && !PUBLIC_PAGES.includes(path) ? <AppFrame user={user} path={path}>{children}</AppFrame> : children}
    </MotionConfig>
  );
}

function AppFrame({ user, path, children }: { user: User; path: string; children: ReactNode }) {
  const { logout, expired } = useAuth();
  const [collapsed, setCollapsed] = usePreference("dual-lens-sidebar-collapsed");
  const [dark, setDark] = usePreference("dual-lens-dark");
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
    { id: "a-theme", group: "Actions", icon: dark ? Sun : Moon, title: dark ? "Use the light theme" : "Use the dark theme", keywords: "dark light mode colour appearance", run: () => setDark(!dark) },
    { id: "a-logout", group: "Actions", icon: LogOut, title: "Log out", keywords: "sign out exit", run: logout },
  ];

  return (
    <div data-theme={dark ? "dark" : undefined}
      className={`framed min-h-dvh bg-canvas text-ink lg:transition-[padding] lg:duration-200 ease-out ${collapsed ? "lg:pl-16" : "lg:pl-60"}`}>
      <a href="#content" className="sr-only z-50 rounded-lg bg-action px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to the content
      </a>
      <aside id="sidebar" className={`frame fixed inset-y-0 left-0 z-30 hidden bg-frame text-frame-ink transition-[width] duration-200 ease-out lg:block ${collapsed ? "w-16" : "w-60"}`}>
        <Sidebar user={user} path={path} collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      </aside>
      <TopBar user={user} path={path} onSearch={searchable ? () => setPalette(true) : undefined} onHelp={() => setHelp(true)}
        dark={dark} onTheme={() => setDark(!dark)} />
      <div aria-hidden className="frame-corners top-14" />
      <aside aria-label="Mode of this server" className="lg:hidden"><MockBanner /></aside>
      <ConnectionBanner />
      <SessionNotice open={session} onOpenChange={setSession} />
      <main id="content" className="mx-auto max-w-[80rem] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</main>
      {searchable && (
        <CommandPalette key={user.id} role={user.role} open={palette} actions={actions} onClose={() => setPalette(false)} />
      )}
      <ShortcutsDialog open={help} palette={searchable} onClose={() => setHelp(false)} />
    </div>
  );
}

const MOCK_TEXT = "Demo mode · Scripted scores. No live AI calls.";

/** Says on every page that scores are not real. In the application the top bar shows it on large screens. */
export function MockBanner() {
  if (!useMockMode()) return null;
  return (
    <p className="border-b border-warning/25 bg-warning-bg px-4 py-2 text-center text-xs font-medium text-warning-ink sm:text-[0.8125rem]">
      {MOCK_TEXT}
    </p>
  );
}

function MockNotice() {
  if (!useMockMode()) return null;
  return (
    <p className="hidden min-w-0 items-center gap-2.5 text-[0.8125rem] text-[#f0c680] lg:flex">
      <span aria-hidden className="size-2 shrink-0 rounded-full bg-[#e0a23f]" />
      <span className="truncate" title={MOCK_TEXT}>{MOCK_TEXT}</span>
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
      className={`flex h-10 items-center gap-3 rounded-lg text-sm transition-colors ${collapsed ? "justify-center px-0" : "px-2.5"} ${item === active ? "bg-[#24417a] font-medium text-white" : "text-frame-soft hover:bg-frame-raised/60 hover:text-frame-ink"}`}
    >
      <item.icon aria-hidden className={`size-4 shrink-0 ${item === active ? "text-[#8da8ff]" : ""}`} strokeWidth={1.75} />
      <span className={collapsed ? "sr-only" : "truncate"}>{item.text}</span>
    </Link>
  );
  const ToggleIcon = collapsed ? PanelLeftOpen : PanelLeftClose;
  return (
    <div className="flex h-full flex-col">
      <Link href={HOME[user.role]} aria-label="Dual Lens, start page"
        className={`flex h-14 shrink-0 items-center ${collapsed ? "justify-center" : "px-4"}`}>
        {collapsed ? <LogoMark /> : <Brand compact />}
      </Link>
      <nav aria-label="Main" className={`flex flex-1 flex-col overflow-y-auto ${collapsed ? "p-2.5" : "p-3"}`}>
        <p className={collapsed ? "sr-only" : "px-2.5 pb-2.5 pt-1 text-xs text-frame-soft"}>
          {WORKSPACES[user.role]}
        </p>
        <div className="space-y-0.5">{items.map(link)}</div>
        <div className="mt-auto space-y-0.5 border-t border-frame-line pt-3">
          {link(SETTINGS)}
          {onToggle && (
            <button type="button" onClick={onToggle} aria-controls="sidebar" aria-expanded={!collapsed}
              aria-label={collapsed ? "Expand the sidebar" : "Collapse the sidebar"} title={collapsed ? "Expand the sidebar ( [ )" : undefined}
              className={`flex h-9 w-full items-center gap-3 rounded-lg text-sm text-frame-soft transition-colors hover:bg-frame-raised/60 hover:text-frame-ink ${collapsed ? "justify-center" : "px-2.5"}`}>
              <ToggleIcon aria-hidden className="size-4 shrink-0" strokeWidth={1.75} />
              {!collapsed && <span aria-hidden className="flex flex-1 items-center justify-between">Collapse <FrameKey>[</FrameKey></span>}
            </button>
          )}
        </div>
      </nav>
    </div>
  );
}

/** A key hint on the dark frame. */
function FrameKey({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded border border-frame-line bg-frame-raised px-1.5 font-mono text-[0.6875rem] leading-none text-frame-soft">
      {children}
    </kbd>
  );
}

/** Without `onSearch` the top bar has no search button (students). */
function TopBar({ user, path, onSearch, onHelp, dark, onTheme }: {
  user: User;
  path: string;
  onSearch?: () => void;
  onHelp: () => void;
  dark: boolean;
  onTheme: () => void;
}) {
  const { logout } = useAuth();
  const mod = useModLabel();
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => drawer.current?.close(), [path]);
  const ThemeIcon = dark ? Sun : Moon;
  return (
    <header className="dl-appbar frame sticky top-0 z-20 flex h-14 items-center justify-between gap-4 bg-frame px-4 text-frame-ink sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-2">
        <button type="button" aria-label="Open the menu" onClick={() => drawer.current?.showModal()}
          className="-ml-1.5 flex size-10 items-center justify-center rounded-lg text-frame-soft transition-colors hover:bg-frame-raised hover:text-frame-ink lg:hidden">
          <MenuIcon aria-hidden className="size-5" />
        </button>
        <Link href={HOME[user.role]} className="lg:hidden"><Brand compact /></Link>
        <MockNotice />
      </div>
      <div className="flex shrink-0 items-center gap-1 sm:gap-2">
        {onSearch && (
          <button type="button" onClick={onSearch} aria-keyshortcuts="Control+K Meta+K"
            className="flex size-10 items-center justify-center gap-2 rounded-lg text-frame-soft transition-colors hover:bg-frame-raised hover:text-frame-ink sm:h-9 sm:w-44 sm:justify-start sm:bg-frame-raised sm:px-3 xl:w-60">
            <Search aria-hidden className="size-4 shrink-0" />
            <span className="sr-only sm:not-sr-only sm:min-w-0 sm:flex-1 sm:text-left sm:text-sm">Search</span>
            <span aria-hidden className="hidden items-center gap-0.5 text-xs sm:flex">{mod} K</span>
          </button>
        )}
        <button type="button" onClick={onTheme} aria-pressed={dark} aria-label="Dark theme" title={dark ? "Use the light theme" : "Use the dark theme"}
          className="flex size-9 items-center justify-center rounded-lg text-frame-soft transition-colors hover:bg-frame-raised hover:text-frame-ink">
          <ThemeIcon aria-hidden className="size-4" />
        </button>
        <Menu
          label="Your account"
          trigger={
            <span className="flex items-center gap-2.5 rounded-lg p-1 transition-colors hover:bg-frame-raised sm:pr-2">
              <span aria-hidden className="flex size-8 items-center justify-center rounded-full bg-frame-raised text-xs font-semibold text-frame-ink">
                {initials(user.full_name)}
              </span>
              <span className="hidden text-left sm:block">
                <span className="block max-w-40 truncate text-sm font-medium leading-tight">{user.full_name}</span>
                <span className="block text-xs leading-tight text-frame-soft">{roleName(user.role)}</span>
              </span>
              <ChevronsUpDown aria-hidden className="hidden size-3.5 text-frame-soft sm:block" />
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
        className="drawer m-0 h-dvh max-h-none w-64 max-w-[85vw] bg-frame p-0 text-frame-ink"
      >
        <button type="button" aria-label="Close the menu" onClick={() => drawer.current?.close()}
          className="absolute right-3 top-3 z-10 flex size-8 items-center justify-center rounded-lg text-frame-soft hover:bg-frame-raised hover:text-frame-ink">
          <X aria-hidden className="size-4" />
        </button>
        <Sidebar user={user} path={path} />
      </dialog>
    </header>
  );
}
