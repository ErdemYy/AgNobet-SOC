"use client";

import { useEffect, useSyncExternalStore } from "react";

import { isSaving, subscribeResources } from "./resource-state";

/**
 * Decorative motion. What the user chose here wins; until then the system setting ("reduce motion") decides. It has
 * nothing to do with monitoring: pausing the animation stops no measurement and no request. While memory is short it
 * rests as well, unless the user has turned it on.
 */
export const MOTION_KEY = "agnobet.motion";
const REDUCED = "(prefers-reduced-motion: reduce)";
const listeners = new Set<() => void>();
const canMatch = () => typeof window !== "undefined" && typeof window.matchMedia === "function";

function read(): boolean {
  let choice: string | null = null;
  try { choice = window.localStorage.getItem(MOTION_KEY); } catch { /* private mode: the system setting decides */ }
  return choice === "on" || (choice !== "off" && !isSaving() && !(canMatch() && window.matchMedia(REDUCED).matches));
}

function subscribe(notify: () => void) {
  listeners.add(notify);
  window.addEventListener("storage", notify);
  const query = canMatch() ? window.matchMedia(REDUCED) : null;
  query?.addEventListener?.("change", notify);
  const leave = subscribeResources(notify);
  return () => { leave(); listeners.delete(notify); window.removeEventListener("storage", notify); query?.removeEventListener?.("change", notify); };
}

export function setMotion(on: boolean) {
  try { window.localStorage.setItem(MOTION_KEY, on ? "on" : "off"); } catch { /* this page only */ }
  for (const notify of listeners) notify();
}

/** Whether decorative motion runs. False on the server, so nothing moves before the choice is known. */
export function useMotion(): boolean {
  const moving = useSyncExternalStore(subscribe, read, () => false);
  useEffect(() => { document.documentElement.dataset.motion = moving ? "on" : "off"; }, [moving]);
  return moving;
}
