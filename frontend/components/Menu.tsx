"use client";

import { EllipsisVertical } from "lucide-react";
import Link from "next/link";
import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";

export interface MenuItem {
  text: string;
  icon?: ReactNode;
  href?: string;
  onSelect?: () => void;
  danger?: boolean;
}

/**
 * A small dropdown. It uses the browser's popover, so it closes on Escape and on a click outside,
 * and a table around it can never cut it off. The arrow keys move between the entries.
 */
export function Menu({ label, items, trigger, align = "end" }: {
  label: string;
  items: MenuItem[];
  trigger?: ReactNode;
  align?: "start" | "end";
}) {
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);

  /** Places the panel under the button, inside the window. */
  function place() {
    const box = button.current?.getBoundingClientRect();
    const menu = panel.current;
    if (!box || !menu) return;
    const width = menu.offsetWidth;
    const left = align === "end" ? box.right - width : box.left;
    menu.style.left = `${Math.max(8, Math.min(left, window.innerWidth - width - 8))}px`;
    const below = box.bottom + 6;
    menu.style.top = `${below + menu.offsetHeight > window.innerHeight - 8 ? box.top - menu.offsetHeight - 6 : below}px`;
  }

  const entries = () => [...(panel.current?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])];
  const close = () => panel.current?.hidePopover();

  function onToggle(event: Event) {
    if ((event as ToggleEvent).newState !== "open") return;
    place();
    entries()[0]?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const list = entries();
    const index = list.indexOf(document.activeElement as HTMLElement);
    const next = {
      ArrowDown: (index + 1) % list.length,
      ArrowUp: (index - 1 + list.length) % list.length,
      Home: 0,
      End: list.length - 1,
    }[event.key];
    if (next !== undefined) {
      event.preventDefault();
      list[next]?.focus();
    } else if (event.key === "Tab") {
      close(); // the focus leaves the menu, so the menu goes away
    }
  }

  return (
    <>
      <button
        ref={button} type="button" popoverTarget={id} aria-label={trigger ? undefined : label} aria-haspopup="menu"
        className={trigger ? "rounded-lg" : "flex size-8 items-center justify-center rounded-lg text-muted transition-colors hover:bg-subtle hover:text-ink"}
      >
        {trigger ?? <EllipsisVertical aria-hidden className="size-4" />}
      </button>
      <div
        ref={panel} id={id} popover="auto" role="menu" aria-label={label}
        onToggle={(event) => onToggle(event as unknown as Event)}
        onKeyDown={onKeyDown}
        className="fixed min-w-44 rounded-lg border border-line bg-surface p-1 text-sm text-ink shadow-popover"
      >
        {items.map((item) => {
          const style = `flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left transition-colors hover:bg-subtle focus-visible:bg-subtle focus-visible:outline-none ${item.danger ? "text-danger-ink" : ""}`;
          return item.href ? (
            <Link key={item.text} role="menuitem" tabIndex={-1} href={item.href} className={style} onClick={close}>{item.icon}{item.text}</Link>
          ) : (
            <button key={item.text} role="menuitem" tabIndex={-1} type="button" className={style} onClick={() => { close(); item.onSelect?.(); }}>
              {item.icon}{item.text}
            </button>
          );
        })}
      </div>
    </>
  );
}
