"use client";

import { useEffect, useSyncExternalStore } from "react";

import type { ApiResult, RequestFn } from "./api";

/** `readAt` is the browser time of the last good answer. `stale`: the shown answer is older than it should be. */
export interface Poll<T> { data: T | null; failed: boolean; stale: boolean; readAt: number | null }

const EMPTY: Poll<never> = { data: null, failed: false, stale: false, readAt: null };
/** An answer this many intervals late is no longer called current. */
const LATE = 3;

/** Waits until the next multiple of the interval, so two windows of the same browser read at the same moments. */
export const untilNext = (every: number, now: number) => {
  const wait = every - (now % every);
  return wait < every / 4 ? wait + every : wait;
};

/**
 * One polling loop per browser tab, shared by every component that shows the same status: they can never show two
 * different answers, and a second component costs no request. A hidden tab does not ask; it asks at once when shown.
 */
export function sharedPoll<T>(read: (request: RequestFn, signal: AbortSignal) => Promise<ApiResult<T>>, every: (data: T | null) => number) {
  let value: Poll<T> = EMPTY;
  let users = 0;
  let access: RequestFn | null = null;
  let running: AbortController | null = null;
  let next: ReturnType<typeof setTimeout> | undefined;
  let late: ReturnType<typeof setTimeout> | undefined;
  const listeners = new Set<() => void>();

  const set = (change: Partial<Poll<T>>) => {
    value = { ...value, ...change };
    for (const notify of listeners) notify();
  };
  const halt = () => { running?.abort(); running = null; clearTimeout(next); clearTimeout(late); };

  async function ask() {
    halt();
    if (!access || document.hidden) return;
    const own = new AbortController();
    running = own;
    const answered = value.readAt;
    late = setTimeout(() => { if (answered !== null) set({ stale: true }); }, every(value.data) * LATE);
    const r = await read(access, own.signal);
    if (own.signal.aborted) return;
    running = null;
    clearTimeout(late);
    if (r.ok) set({ data: r.data, failed: false, stale: false, readAt: Date.now() });
    else set({ failed: true });
    next = setTimeout(() => void ask(), untilNext(every(value.data), Date.now()));
  }

  /** Reads again now. A read that is still under way is dropped: it may be older than the change that asks for this. */
  const refresh = () => { if (users > 0) void ask(); };

  function onVisibility() {
    if (document.hidden) return halt();
    if (value.readAt !== null && Date.now() - value.readAt > every(value.data) * LATE) set({ stale: true });
    void ask();
  }

  function join(request: RequestFn) {
    // Another session never sees an earlier one's answer. The same session keeps it when it moves between pages.
    const kept = access === request && value.readAt !== null && Date.now() - value.readAt <= every(value.data) * LATE;
    if (users === 0 || access !== request) {
      access = request;
      if (!kept) set(EMPTY);
      void ask();
    }
    if (users === 0) document.addEventListener("visibilitychange", onVisibility);
    users += 1;
    return () => {
      users -= 1;
      if (users > 0) return;
      document.removeEventListener("visibilitychange", onVisibility);
      halt();
    };
  }

  const subscribe = (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; };
  function usePoll(request: RequestFn, enabled = true): Poll<T> {
    const shown = useSyncExternalStore(subscribe, () => value, () => EMPTY as Poll<T>);
    useEffect(() => (enabled ? join(request) : undefined), [request, enabled]);
    return enabled ? shown : EMPTY;
  }
  /** The answer that some component already keeps current; asks for nothing itself. */
  const usePassive = (): Poll<T> => {
    const shown = useSyncExternalStore(subscribe, () => value, () => EMPTY as Poll<T>);
    return users > 0 ? shown : EMPTY;
  };
  return { usePoll, usePassive, refresh };
}
