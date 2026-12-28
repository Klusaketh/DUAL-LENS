"use client";

import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

export interface Tab {
  key: string;
  text: string;
  /** A number beside the name, for example of open appeals. */
  count?: number;
  content: ReactNode;
}

/** One section at a time. The arrow keys move between the tabs. */
export function Tabs({ label, tabs, start }: { label: string; tabs: Tab[]; start: string }) {
  const id = useId();
  const list = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(tabs.some((tab) => tab.key === start) ? start : tabs[0].key);
  const index = tabs.findIndex((tab) => tab.key === active);

  function onKeyDown(event: KeyboardEvent) {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!move) return;
    const next = (index + move + tabs.length) % tabs.length;
    setActive(tabs[next].key);
    list.current?.querySelectorAll<HTMLElement>("[role=tab]")[next].focus();
  }

  return (
    <div className="space-y-6">
      <div ref={list} role="tablist" aria-label={label} onKeyDown={onKeyDown} className="flex gap-6 overflow-x-auto border-b border-line">
        {tabs.map((tab) => (
          <button
            key={tab.key} type="button" role="tab" id={`${id}-tab-${tab.key}`} aria-controls={`${id}-panel`}
            aria-selected={tab.key === active} tabIndex={tab.key === active ? 0 : -1} onClick={() => setActive(tab.key)}
            className={`-mb-px shrink-0 border-b-2 pb-2.5 pt-1 text-sm font-medium transition-colors focus-visible:-outline-offset-2 ${tab.key === active ? "border-ink text-ink" : "border-transparent text-muted hover:text-ink"}`}
          >
            {tab.text}
            {tab.count !== undefined && <span className="ml-1.5 rounded-full bg-subtle px-1.5 py-0.5 text-xs tabular-nums text-soft">{tab.count}</span>}
          </button>
        ))}
      </div>
      <div key={active} role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-tab-${active}`} className="animate-enter space-y-6">
        {tabs[index]?.content}
      </div>
    </div>
  );
}
