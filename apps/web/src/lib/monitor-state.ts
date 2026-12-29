import type { Feed } from "./live-feed";
import { staleSample, type LiveSnapshot, type SeriesPoint } from "./live-network";
import type { StopPhase } from "./stop-session";

/**
 * What the main screen may claim. `lost` is not `off`: without an answer nobody knows whether the capture still runs, so
 * no new session is offered. `test` is a session whose traffic never leaves this computer.
 */
export type MonitorPhase = "connecting" | "lost" | "off" | "starting" | "on" | "test" | "stopping";

export function monitorPhase({ snap, state }: Pick<Feed, "snap" | "state">, stop: StopPhase): MonitorPhase {
  if (!snap) return state === "connecting" || state === "stream" || state === "polling" ? "connecting" : "lost";
  const session = snap.session.state;
  if (session === "stopping" || (stop === "stopping" && session !== "idle")) return "stopping";
  if (session === "starting") return "starting";
  if (session === "running") return snap.mode === "isolated_lab" ? "test" : "on";
  return "off";
}
export const isRunning = (p: MonitorPhase) => p === "on" || p === "test";

/** 768 → "00:12:48". */
export function clockTime(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(v => String(v).padStart(2, "0")).join(":");
}

/** The first seconds of a session, before a packet was counted. Later the same number means "no traffic seen". */
export const FIRST_SECONDS = 10;
export type Reading = "first" | "quiet" | "stale" | "partial" | "loss" | "ok";
export function readingState(snap: LiveSnapshot): Reading {
  if (staleSample(snap)) return "stale";
  if (snap.session.packets === 0) return (snap.session.elapsedSeconds ?? 0) < FIRST_SECONDS ? "first" : "quiet";
  const health = snap.runtime?.health;
  // "partial" on the server only means that Windows did not give every counter; "degraded" means that packets were lost.
  return health === "degraded" || health === "failed" || health === "unavailable" ? "loss" : health === "partial" ? "partial" : "ok";
}

/** Mean of the last completed seconds, in and out. Null when the server does not say which way the traffic went. */
export const RATE_SECONDS = 5;
export function wayRates(snap: LiveSnapshot): { inbound: number; outbound: number } | null {
  const inside = snap.traffic.direction;
  if (inside && inside.internal.packets > 0 && inside.inbound.packets + inside.outbound.packets === 0) return null;   // it never left the computer
  const points = snap.traffic.series, last = points.at(-1);
  if (!last) return snap.traffic.direction ? { inbound: 0, outbound: 0 } : null;
  if (last.inboundBytes === undefined || last.outboundBytes === undefined) return null;
  // Seconds without a row up to `seriesThrough` were observed and quiet: they count as zero.
  const end = Math.max(last.t, snap.traffic.seriesThrough ?? last.t);
  const recent = points.filter((p: SeriesPoint) => p.t > end - RATE_SECONDS);
  const first = points[0]!;
  const seconds = Math.min(RATE_SECONDS, Math.max(1, end - (first.offset === undefined ? first.t : first.t - first.offset) + 1));
  const sum = (key: "inboundBytes" | "outboundBytes") => recent.reduce((n, p) => n + (p[key] ?? 0), 0) / seconds;
  return { inbound: sum("inboundBytes"), outbound: sum("outboundBytes") };
}

/** How strongly the ring of the start page moves, 0 to 1: from about 1 kB up to 10 MB in a second, on the scale of powers of ten. */
export const flowOf = (bytesPerSecond: number) => Math.min(1, Math.max(0, (Math.log10(Math.max(1, bytesPerSecond)) - 3) / 4));

/** 1240000 → { value: 1.2, unit: "MB" }; decimal units, as network speeds are given. */
export function byteParts(bytes: number, locale: string): { value: string; unit: string } {
  const units = ["B", "kB", "MB", "GB", "TB"];
  let v = Math.max(0, bytes), i = 0;
  while (v >= 1000 && i < units.length - 1) { v /= 1000; i += 1; }
  return { value: v.toLocaleString(locale, { maximumFractionDigits: i === 0 || v >= 100 ? 0 : 1 }), unit: units[i]! };
}
