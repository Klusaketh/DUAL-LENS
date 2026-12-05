"use client";

import type { ReactNode } from "react";
import { Dialog } from "@/components/Dialog";
import { Kbd } from "@/components/ui";
import { useModLabel } from "@/lib/keyboard";

/** Every shortcut that works in the application. Only shortcuts that exist are listed here. */
export function ShortcutsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const mod = useModLabel();
  const sections: { title: string; rows: [ReactNode, string][] }[] = [
    {
      title: "Anywhere",
      rows: [
        [<><Kbd>{mod}</Kbd><Kbd>K</Kbd></>, "Open the command palette"],
        [<Kbd key="q">?</Kbd>, "Show these shortcuts"],
        [<Kbd key="s">/</Kbd>, "Jump to the search field of the page"],
        [<Kbd key="b">[</Kbd>, "Collapse or expand the sidebar (large screens)"],
        [<Kbd key="e">Esc</Kbd>, "Close a dialog, a menu or the palette"],
      ],
    },
    {
      title: "In the palette and in menus",
      rows: [
        [<><Kbd>↑</Kbd><Kbd>↓</Kbd></>, "Move to the previous or next entry"],
        [<><Kbd>Home</Kbd><Kbd>End</Kbd></>, "First or last menu entry"],
        [<Kbd key="enter">Enter</Kbd>, "Open or confirm the selected entry"],
      ],
    },
    {
      title: "In tabs",
      rows: [[<><Kbd>←</Kbd><Kbd>→</Kbd></>, "Switch to the previous or next tab"]],
    },
  ];

  return (
    <Dialog open={open} title="Keyboard shortcuts" description="Single keys do nothing while you type in a field." onClose={onClose}>
      <div className="space-y-5">
        {sections.map((section) => (
          <section key={section.title}>
            <h3 className="mb-1.5 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-muted">{section.title}</h3>
            <dl className="divide-y divide-line text-sm">
              {section.rows.map(([keys, text]) => (
                <div key={text} className="flex items-center justify-between gap-4 py-2">
                  <dt className="text-soft">{text}</dt>
                  <dd className="flex shrink-0 items-center gap-1">{keys}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </Dialog>
  );
}
