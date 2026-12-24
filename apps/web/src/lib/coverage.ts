import { COVERAGE_CLASSES, COVERAGE_STATES, type CoverageClass, type CoverageState } from "@/i18n/coverage";

import type { RequestFn } from "./api";
import { bool, isRec, oneOf, str } from "./validate";

export interface CoverageDetector { id: string; version: string; liveAlert: boolean }
export interface CoverageRow {
  id: CoverageClass; state: CoverageState; direct: CoverageDetector[]; indirect: CoverageDetector[]; sharesSignalWith: CoverageClass[];
}
export interface Coverage { profile: "windows_local"; classes: CoverageRow[]; counts: Record<CoverageState, number> }

function detector(v: unknown): CoverageDetector | null {
  if (!isRec(v)) return null;
  const id = str(v.id), version = str(v.version), liveAlert = bool(v.liveAlert);
  return id && version && liveAlert !== null ? { id, version, liveAlert } : null;
}

function all<T>(v: unknown, parse: (x: unknown) => T | null): T[] | null {
  if (!Array.isArray(v)) return null;
  const out = v.map(parse);
  return out.some((x) => x === null) ? null : (out as T[]);
}

function row(v: unknown): CoverageRow | null {
  // A measured rate has no approved source yet: a response that carries one is not shown as if it had.
  if (!isRec(v) || v.measuredRate !== null) return null;
  const id = oneOf(v.id, COVERAGE_CLASSES), state = oneOf(v.state, COVERAGE_STATES);
  const direct = all(v.direct, detector), indirect = all(v.indirect, detector);
  const shares = all(v.sharesSignalWith, (x) => oneOf(x, COVERAGE_CLASSES));
  if (!id || !state || !direct || !indirect || !shares) return null;
  if ((state === "supported" || state === "partial") && !direct.some((d) => d.liveAlert)) return null;
  return { id, state, direct, indirect, sharesSignalWith: shares };
}

export function parseCoverage(v: unknown): Coverage | null {
  if (!isRec(v) || v.schema !== "agnobet-threat-coverage-v1") return null;
  const profile = oneOf(v.profile, ["windows_local"] as const);
  const classes = all(v.classes, row);
  if (!profile || !classes || classes.length !== COVERAGE_CLASSES.length || new Set(classes.map((c) => c.id)).size !== classes.length) return null;
  const counts = Object.fromEntries(COVERAGE_STATES.map((s) => [s, classes.filter((c) => c.state === s).length])) as Record<CoverageState, number>;
  return { profile, classes, counts };
}

export const getCoverage = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/detections/coverage", { parse: parseCoverage, ...(signal ? { signal } : {}) });
