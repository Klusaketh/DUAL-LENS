"use client";

import { useCallback, useSyncExternalStore } from "react";

/** True while the user writes in a field. Single-key shortcuts must not fire then. */
export function isTyping(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  if (target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) return true;
  if (target instanceof HTMLInputElement) return !["checkbox", "radio", "button", "submit", "reset", "range"].includes(target.type);
  return false;
}

/** True while a dialog (also the command palette) is open. Page shortcuts wait until it is closed. */
export const dialogOpen = () => document.querySelector("dialog[open]") !== null;

/** Ctrl+key on Windows and Linux, Cmd+key on a Mac. */
export function isModKey(event: KeyboardEvent, key: string): boolean {
  return (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.key.toLowerCase() === key;
}

const noSubscribe = () => () => undefined;

/** "⌘" on a Mac, "Ctrl" elsewhere. The server does not know, so it renders "Ctrl". */
export function useModLabel(): string {
  return useSyncExternalStore(
    noSubscribe,
    () => (/Mac|iPhone|iPad/.test(navigator.userAgent) ? "⌘" : "Ctrl"),
    () => "Ctrl",
  );
}

const CHANGED = "dual-lens:preference";

/** A yes/no setting that is kept in this browser, for example whether the sidebar is collapsed. */
export function usePreference(key: string): [boolean, (value: boolean) => void] {
  const subscribe = useCallback((notify: () => void) => {
    const onStorage = (event: Event) => {
      if (!(event instanceof StorageEvent) || event.key === key) notify();
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener(CHANGED, onStorage);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener(CHANGED, onStorage);
    };
  }, [key]);
  const value = useSyncExternalStore(subscribe, () => localStorage.getItem(key) === "1", () => false);
  const set = useCallback((next: boolean) => {
    if (next) localStorage.setItem(key, "1");
    else localStorage.removeItem(key);
    window.dispatchEvent(new Event(CHANGED));
  }, [key]);
  return [value, set];
}
