"use client";

import { useCallback, useEffect, useSyncExternalStore } from "react";

import { apiFailureCode, ignoreBody, type RequestFn } from "./api";
import { ATTACK_LAB, refreshLab } from "./attack-lab";
import { refreshIds } from "./ids-feed";
import { LIVE_BASE } from "./live-network";

export type StopTarget = "lab" | "capture";
/** `stopping` lasts until the server's own status says that nothing runs any more; the reply to the request is not enough. */
export type StopPhase = "idle" | "stopping" | "stopped" | "refused" | "lost" | "timeout";
/** `at`: browser time at which the phase began. */
export interface StopState { phase: StopPhase; code: string; at: number }

/** The server needs up to 5 s to close a capture and some seconds more to evaluate a stopped lab run. */
export const CONFIRM_MS = 30_000;
/** The confirmation stays readable for this long. */
export const DONE_MS = 8_000;
const PATHS: Record<StopTarget, string> = { lab: `${ATTACK_LAB}/stop`, capture: `${LIVE_BASE}/session/stop` };

const IDLE: StopState = { phase: "idle", code: "", at: 0 };
const states: Record<StopTarget, StopState> = { lab: IDLE, capture: IDLE };
const timers: Partial<Record<StopTarget, ReturnType<typeof setTimeout>>> = {};
const listeners = new Set<() => void>();
let owner: RequestFn | null = null;

function set(target: StopTarget, phase: StopPhase, code = "") {
  if (phase !== "stopping") clearTimeout(timers[target]);
  if (states[target].phase === phase && states[target].code === code) return;
  states[target] = { phase, code, at: Date.now() };
  if (phase === "stopped") timers[target] = setTimeout(() => set(target, "idle"), DONE_MS);
  for (const notify of listeners) notify();
}

async function stop(target: StopTarget, request: RequestFn) {
  if (states[target].phase === "stopping") return;   // one request at a time, however many buttons there are
  set(target, "stopping");
  clearTimeout(timers[target]);
  timers[target] = setTimeout(() => set(target, "timeout"), CONFIRM_MS);
  const waiting = () => states[target].phase === "stopping";   // may have been confirmed or given up meanwhile
  const r = await request(PATHS[target], { method: "POST", parse: ignoreBody, body: {} });
  if (!r.ok && waiting())
    set(target, r.failure.kind === "network" ? "lost" : "refused", apiFailureCode(r.failure));
  refreshLab();
  refreshIds();
}

const subscribe = (notify: () => void) => { listeners.add(notify); return () => { listeners.delete(notify); }; };

/**
 * One stop state per target, shared by every stop button of the tab. `active` is what the server reports: true while it
 * runs, false once it has ended, null when that is not known (no answer, lost connection).
 */
export function useStop(target: StopTarget, request: RequestFn, active: boolean | null) {
  const state = useSyncExternalStore(subscribe, () => states[target], () => IDLE);
  useEffect(() => {
    if (owner !== request) { owner = request; set("lab", "idle"); set("capture", "idle"); }
  }, [request]);
  useEffect(() => {
    if (active === false && !["idle", "stopped"].includes(state.phase)) set(target, "stopped");
    else if (active === true && state.phase === "stopped") set(target, "idle");   // a new session has begun
  }, [active, state.phase, target]);
  return { ...state, stop: useCallback(() => stop(target, request), [target, request]) };
}
