"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, SESSION_RESTORED } from "@/lib/api";
import { logError } from "@/lib/errors";

export function messageOf(error: unknown): string {
  if (error instanceof ApiError) {
    const fields = error.fields.map((item) => `${item.field.replace(/^body\./, "")}: ${item.message}`);
    return [error.message, ...fields].join(" ");
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

const POLL_MS = 2000;
const MAX_RETRY_MS = 30_000;

/**
 * Runs `load` and keeps its result. With `pollWhile`, it loads again as long as the function
 * returns true (every 2 seconds) or a number of milliseconds.
 * `load` must be stable (useCallback), because a new function means "load again".
 *
 * Recovery: a failed poll is tried again with a growing pause (up to 30 s), so a short network
 * problem never stops a live view. Everything loads again when the connection or the login comes back.
 */
export function useLoad<T>(load: (() => Promise<T>) | null, pollWhile?: (data: T) => boolean | number) {
  const [data, setData] = useState<T | null>(null);
  const [failure, setFailure] = useState<unknown>(null);
  const [finished, setFinished] = useState(0); // counts finished loads, failed ones too
  const failures = useRef(0);
  const latest = useRef(0);
  const pollRef = useRef(pollWhile);
  useEffect(() => {
    pollRef.current = pollWhile;
  });

  const reload = useCallback(async () => {
    if (!load) return;
    const call = ++latest.current;
    try {
      const result = await load();
      if (call !== latest.current) return; // a newer load has started: this answer is out of date
      setData(result);
      setFailure(null);
      failures.current = 0;
    } catch (problem) {
      if (call !== latest.current) return;
      setFailure(problem);
      failures.current += 1;
      logError("Loading data", problem);
    } finally {
      if (call === latest.current) setFinished((count) => count + 1);
    }
  }, [load]);

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    const wanted = data ? pollRef.current?.(data) : false;
    if (!wanted) return;
    const pause = wanted === true ? POLL_MS : wanted;
    const delay = failures.current ? Math.min(MAX_RETRY_MS, pause * 2 ** failures.current) : pause;
    const timer = setTimeout(() => void reload(), delay);
    return () => clearTimeout(timer);
  }, [data, finished, reload]);

  useEffect(() => {
    if (!load) return;
    const again = () => void reload();
    window.addEventListener("online", again);
    window.addEventListener(SESSION_RESTORED, again);
    return () => {
      window.removeEventListener("online", again);
      window.removeEventListener(SESSION_RESTORED, again);
    };
  }, [load, reload]);

  return { data, error: failure ? messageOf(failure) : null, failure, reload };
}

/** Loads one API path. A path of null means: not needed yet. */
export function useApi<T>(path: string | null, pollWhile?: (data: T) => boolean | number, timeout?: number) {
  const load = useCallback(() => api.get<T>(path!, timeout), [path, timeout]);
  return useLoad<T>(path ? load : null, pollWhile);
}

/** Runs a button action: shows its error, and blocks double clicks while it is running. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = useCallback(async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      return true;
    } catch (problem) {
      setError(messageOf(problem));
      logError("Action", problem);
      return false;
    } finally {
      setBusy(false);
    }
  }, []);

  return { busy, error, run };
}
