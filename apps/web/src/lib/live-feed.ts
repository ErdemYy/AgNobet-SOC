"use client";

import { useEffect, useSyncExternalStore } from "react";

import type { RequestFn } from "@/lib/api";
import { feedUrl, orderedSnapshot, parseFeed, subscribeLive, type LiveSnapshot } from "./live-network";

export type FeedState = "connecting" | "stream" | "polling" | "unavailable" | "ended" | "absent" | "restricted";
/** `epoch` grows each time the API answers again after it could not be read: other data must then be read again.
 * `readAt` is the browser time of the last good answer; it stays after the connection is lost. */
export interface Feed { snap: LiveSnapshot | null; state: FeedState; epoch: number; readAt: number | null }
type Access = { request: RequestFn; expire: () => void };

/** A hidden tab gives its stream slot back after this long and reconnects when it is shown again. */
export const HIDDEN_RELEASE_MS = 10_000;

const START: Feed = { snap: null, state: "connecting", epoch: 0, readAt: null };
const OFF: Feed = { snap: null, state: "absent", epoch: 0, readAt: null };

/**
 * One live subscription per browser tab, shared by every component that shows live data. The server allows two
 * streams per session, so a second connection from the same tab (or one held by a hidden tab) is waste.
 */
let feed: Feed = START;
let users = 0;
let access: Access | null = null;
let stop: (() => void) | null = null;
let hiddenTimer: ReturnType<typeof setTimeout> | undefined;
let hiddenAt: number | null = null;
const listeners = new Set<() => void>();

function set(next: Partial<Feed>) {
  feed = { ...feed, ...next };
  for (const notify of listeners) notify();
}

function connect() {
  if (!access || stop) return;
  const { request, expire } = access;
  let cancelled = false;
  let unsubscribe: (() => void) | undefined;
  stop = () => { cancelled = true; unsubscribe?.(); };
  const read = () => request(feedUrl("snapshot"), { parse: parseFeed });
  void read().then(first => {
    if (cancelled) return;
    if (first.ok) set({ snap: first.data, readAt: Date.now() });
    else if (first.failure.kind === "api" && first.failure.status === 404) return set({ state: "absent" });
    else if (first.failure.kind === "api" && first.failure.status === 403) return set({ state: "restricted" });
    unsubscribe = subscribeLive({
      onSnapshot: next => set({ snap: orderedSnapshot(feed.snap, next), readAt: Date.now() }),
      onState: state => {
        const lost = state === "unavailable" || state === "ended";
        if (state !== feed.state) set({ state, ...(lost ? { snap: null } : {}),
          epoch: feed.epoch + (feed.state === "unavailable" && !lost ? 1 : 0) });
        if (state === "ended") expire();
      },
      poll: async () => { const r = await read(); return r.ok ? r.data : null; },
    });
  });
}

function disconnect() {
  stop?.();
  stop = null;
}

function onVisibility() {
  clearTimeout(hiddenTimer);
  if (document.hidden) { hiddenAt = Date.now(); hiddenTimer = setTimeout(disconnect, HIDDEN_RELEASE_MS); return; }
  // A tablet freezes a hidden page together with its timers. The old numbers must not come back as current ones.
  if (hiddenAt !== null && Date.now() - hiddenAt >= HIDDEN_RELEASE_MS) disconnect();
  hiddenAt = null;
  if (!stop) { set({ snap: null, state: "connecting" }); connect(); }
}

function join(next: Access): () => void {
  if (users === 0 || access?.request !== next.request) {
    disconnect();
    access = next;
    set(START);
    connect();
  }
  if (users === 0) document.addEventListener("visibilitychange", onVisibility);
  users += 1;
  return () => {
    users -= 1;
    if (users > 0) return;
    document.removeEventListener("visibilitychange", onVisibility);
    clearTimeout(hiddenTimer);
    disconnect();
    access = null;
    for (const notify of listeners) notify();
  };
}

const subscribe = (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; };

/** Reads the state once more, so that an action shows its effect at once, to every component alike. */
export async function refreshLive() {
  const own = access;
  if (!own) return;
  const r = await own.request(feedUrl("snapshot"), { parse: parseFeed });
  if (!r.ok || access !== own || feed.state === "unavailable" || feed.state === "ended") return;
  if (!feed.snap || Date.parse(r.data.generatedAt) > Date.parse(feed.snap.generatedAt)) set({ snap: orderedSnapshot(feed.snap, r.data), readAt: Date.now() });
}

/** Joins (and, as the first user, opens) the tab's live subscription. */
export function useLiveFeed({ request, expire }: Access, enabled = true): Feed {
  const value = useSyncExternalStore(subscribe, () => feed, () => START);
  useEffect(() => (enabled ? join({ request, expire }) : undefined), [request, expire, enabled]);
  return enabled ? value : OFF;
}

/** The tab's subscription when a page already uses it; null otherwise. Never opens one. */
export const useOpenFeed = (): Feed | null => useSyncExternalStore(subscribe, () => (users > 0 ? feed : null), () => null);
