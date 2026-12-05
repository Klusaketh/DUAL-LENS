"use client";

import { ClipboardCheck, CornerDownLeft, FileText, LoaderCircle, Search, SearchX, Trophy, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { useModal } from "@/components/Dialog";
import { NAV, SETTINGS } from "@/components/navigation";
import { Kbd } from "@/components/ui";
import { api } from "@/lib/api";
import { searchItems, type Searchable } from "@/lib/commands";
import { logError } from "@/lib/errors";
import { statusText } from "@/lib/format";
import type { Hackathon, Page, PendingReview, Role, Submission } from "@/types/api";

export interface Command extends Searchable {
  id: string;
  group: string;
  icon: LucideIcon;
  /** Short text on the right, for example a status. */
  hint?: string;
  /** A key that does the same outside the palette. */
  shortcut?: string;
  href?: string;
  run?: () => void;
}

const PER_GROUP = 6;
const FRESH_MS = 60_000;

/** The records a role may open. Each list comes from the same endpoint as its page, so the backend checks permissions. */
async function loadRecords(role: Role): Promise<{ records: Command[]; complete: boolean }> {
  const hackathons = (link: (item: Hackathon) => string) => async () =>
    (await api.get<Page<Hackathon>>("/hackathons?limit=100")).items.map((item): Command => ({
      id: `h-${item.id}`, group: "Hackathons", icon: Trophy, title: item.title, keywords: item.description ?? "",
      hint: statusText(item.status), href: link(item),
    }));
  const submissions = async () =>
    (await api.get<Page<Submission>>("/submissions?limit=100")).items.map((item): Command => ({
      id: `s-${item.id}`, group: "Submissions", icon: FileText, title: item.project_title,
      keywords: `${item.team_name} ${item.hackathon_title}`, hint: statusText(item.status), href: `/submissions/${item.id}`,
    }));
  const reviews = async () =>
    (await api.get<Page<PendingReview>>("/reviews/pending")).items.map((item): Command => ({
      id: `r-${item.review_id}`, group: "Waiting for your decision", icon: ClipboardCheck, title: item.project_title,
      keywords: item.hackathon_title, hint: "Review", href: `/reviews/${item.review_id}`,
    }));

  const sources: Record<Role, (() => Promise<Command[]>)[]> = {
    student: [hackathons((item) => `/student/${item.id}`)],
    organizer: [hackathons((item) => `/organizer/${item.id}`), submissions],
    evaluator: [reviews, submissions],
    admin: [submissions],
  };
  const results = await Promise.allSettled(sources[role].map((load) => load()));
  results.forEach((result) => result.status === "rejected" && logError("Command palette search", result.reason));
  return {
    records: results.flatMap((result) => (result.status === "fulfilled" ? result.value : [])),
    complete: results.every((result) => result.status === "fulfilled"),
  };
}

/** Records load when the palette opens, and again when they are older than a minute. */
function useRecords(role: Role, open: boolean) {
  const [state, setState] = useState<{ records: Command[] | null; complete: boolean }>({ records: null, complete: true });
  const loadedAt = useRef(0);
  useEffect(() => {
    if (!open || Date.now() - loadedAt.current < FRESH_MS) return;
    let current = true;
    void loadRecords(role).then((result) => {
      if (!current) return;
      setState(result);
      if (result.complete) loadedAt.current = Date.now();
    });
    return () => {
      current = false;
    };
  }, [open, role]);
  return state;
}

/** Ctrl+K / Cmd+K: go to any page, run an action, or find a hackathon, project or review by name. */
export function CommandPalette({ role, open, actions, onClose }: {
  role: Role;
  open: boolean;
  actions: Command[];
  onClose: () => void;
}) {
  const modal = useModal(open, onClose);
  const records = useRecords(role, open);

  return (
    <dialog
      {...modal}
      aria-label="Command palette"
      onClick={(event) => event.target === event.currentTarget && onClose()}
      className="mx-auto mb-auto mt-[8vh] w-[calc(100%-1.5rem)] max-w-xl overflow-hidden rounded-xl border border-line bg-surface p-0 text-ink shadow-popover sm:mt-[14vh]"
    >
      {open && <Palette role={role} actions={actions} records={records.records} complete={records.complete} onClose={onClose} />}
    </dialog>
  );
}

function Palette({ role, actions, records, complete, onClose }: {
  role: Role;
  actions: Command[];
  records: Command[] | null;
  complete: boolean;
  onClose: () => void;
}) {
  const router = useRouter();
  const id = useId();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);

  const pages = [...NAV[role], SETTINGS].map((item): Command => ({
    id: `p-${item.href}`, group: "Pages", icon: item.icon, title: item.text, keywords: item.keywords, href: item.href,
  }));
  const searching = query.trim().length > 0;
  const groups: { name: string; items: Command[] }[] = [
    { name: "Pages", items: searchItems(pages, query) },
    { name: "Actions", items: searchItems(actions, query) },
  ];
  if (searching && records) {
    for (const name of [...new Set(records.map((record) => record.group))]) {
      groups.push({ name, items: searchItems(records.filter((record) => record.group === name), query, PER_GROUP) });
    }
  }
  const shown = groups.filter((group) => group.items.length > 0);
  const flat = shown.flatMap((group) => group.items);
  const current = Math.min(active, Math.max(flat.length - 1, 0));
  const optionId = (index: number) => `${id}-option-${index}`;

  useEffect(() => {
    document.getElementById(optionId(current))?.scrollIntoView({ block: "nearest" });
  });

  function choose(command: Command) {
    onClose();
    if (command.href) router.push(command.href);
    else command.run?.();
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing || flat.length === 0) return;
    const move = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (move) {
      event.preventDefault();
      setActive((current + move + flat.length) % flat.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(flat[current]);
    }
  }

  return (
    <>
      <div className="flex items-center gap-3 border-b border-line px-4">
        <Search aria-hidden className="size-4 shrink-0 text-muted" />
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={flat.length ? optionId(current) : undefined}
          aria-label="Search pages, actions, hackathons and projects"
          placeholder="Search or jump to…"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
          className="h-12 min-w-0 flex-1 bg-transparent text-[0.9375rem] outline-none placeholder:text-muted"
        />
        <Kbd>Esc</Kbd>
      </div>

      <div id={`${id}-list`} role="listbox" aria-label="Results" className="max-h-[min(26rem,58vh)] overflow-y-auto p-2">
        {shown.map((group) => (
          <div key={group.name} role="group" aria-labelledby={`${id}-${group.name}`} className="pb-1">
            <p id={`${id}-${group.name}`} className="px-2.5 pb-1 pt-2 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-muted">
              {group.name}
            </p>
            {group.items.map((command) => {
              const index = flat.indexOf(command);
              const selected = index === current;
              return (
                <div
                  key={command.id}
                  id={optionId(index)}
                  role="option"
                  aria-selected={selected}
                  onMouseMove={() => index !== current && setActive(index)}
                  onClick={() => choose(command)}
                  className={`flex h-10 cursor-pointer items-center gap-3 rounded-lg px-2.5 text-sm ${selected ? "bg-subtle text-ink" : "text-soft"}`}
                >
                  <command.icon aria-hidden className={`size-4 shrink-0 ${selected ? "text-brand" : "text-muted"}`} strokeWidth={1.75} />
                  <span className="min-w-0 flex-1 truncate">{command.title}</span>
                  {command.hint && <span className="shrink-0 text-xs text-muted">{command.hint}</span>}
                  {command.shortcut && <Kbd>{command.shortcut}</Kbd>}
                  {selected && <CornerDownLeft aria-hidden className="size-3.5 shrink-0 text-muted" />}
                </div>
              );
            })}
          </div>
        ))}

        {searching && records === null && (
          <p role="status" className="flex items-center gap-2 px-2.5 py-3 text-sm text-muted">
            <LoaderCircle aria-hidden className="size-4 animate-spin" /> Searching hackathons and projects…
          </p>
        )}
        {searching && records !== null && !complete && (
          <p role="status" className="px-2.5 py-3 text-sm text-warning-ink">
            Some hackathons or projects could not be loaded. Pages and actions still work.
          </p>
        )}
        {searching && flat.length === 0 && records !== null && (
          <div role="status" className="flex flex-col items-center px-4 py-8 text-center">
            <SearchX aria-hidden className="mb-2 size-5 text-muted" />
            <p className="text-sm font-medium">No results for &ldquo;{query.trim()}&rdquo;</p>
            <p className="mt-1 max-w-xs text-sm text-muted">Try the name of a project, team or hackathon, or a page such as &ldquo;Reports&rdquo;.</p>
          </div>
        )}
      </div>

      <div className="hidden items-center gap-4 border-t border-line bg-canvas px-4 py-2 text-xs text-muted sm:flex">
        <span className="flex items-center gap-1.5"><Kbd>↑</Kbd><Kbd>↓</Kbd> to move</span>
        <span className="flex items-center gap-1.5"><Kbd>Enter</Kbd> to open</span>
        <span className="flex items-center gap-1.5"><Kbd>Esc</Kbd> to close</span>
      </div>
    </>
  );
}
