"use client";

import { useSyncExternalStore } from "react";

/**
 * How much room the computer has, as the server reports it with its readiness (MASTER-18). In every step but
 * `normal` the pages ask less often and leave decoration out. Alerts are asked for as often as before.
 */
export const RESOURCE_STEPS = ["normal", "saving", "critical"] as const;
export type ResourceStep = (typeof RESOURCE_STEPS)[number];
export interface ResourceState { state: ResourceStep; reason: string | null }

const NORMAL: ResourceState = { state: "normal", reason: null };
let current: ResourceState = NORMAL;
const listeners = new Set<() => void>();

export function setResourceState(next: ResourceState | undefined) {
  const value = next ?? NORMAL;
  if (value.state === current.state && value.reason === current.reason) return;
  current = value;
  for (const notify of listeners) notify();
}

export const subscribeResources = (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; };
export const isSaving = () => current.state !== "normal";
/** The interval of a display that may be slower while memory is short. Never used for alerts. */
export const calmer = (ms: number) => (isSaving() ? ms * 3 : ms);
export const useResources = (): ResourceState => useSyncExternalStore(subscribeResources, () => current, () => NORMAL);
