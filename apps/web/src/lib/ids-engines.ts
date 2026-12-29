/**
 * Offline IDS engine client (`/api/v1/windows/ids/engines`, `/unified`).
 *
 * Two real engines analyse recorded PCAPs only: native Windows Suricata 8.0.8 and Zeek 9.0.2 in its WSL2
 * sandbox. Readiness comes from read-only probes on the API side; a version is shown only when a verified run
 * produced it. Records, signals and incidents are separate counters: 24 telemetry records are not 24 alerts.
 * Malformed payloads, or any live origin, are rejected instead of being displayed.
 */
import type { RequestFn } from "./api";
import { parseSourceHealth, type SourceHealth } from "./sensors";
import { isRec, num, oneOf, str, strOrNull } from "./validate";

export const ENGINE_STATES = ["ready", "unavailable", "blocked", "unknown"] as const;
export const ENGINE_NAMES = ["suricata", "zeek"] as const;
export const OFFLINE_ORIGINS = ["lab_simulation", "pcap_replay"] as const;
export const RUN_STATUSES = ["succeeded", "failed", "not_run"] as const;

export type EngineState = (typeof ENGINE_STATES)[number];
export type EngineName = (typeof ENGINE_NAMES)[number];

export interface EngineHealth {
  engine: EngineName;
  state: EngineState;
  reason: string | null;
  expectedVersion: string;
  platform: string;
  live: "blocked";
  memoryMib: number;
  timeoutS: number;
  limitMechanism: string;
}
export interface EngineRun {
  runId: string;
  analyzedAt: string;
  status: string;
  version: string | null;
  errorCode: string | null;
}
export interface EngineSensor {
  sensorId: string;
  name: string;
  kind: EngineName;
  /** Only from a verified, succeeded run. */
  engineVersion: string | null;
  observationCount: number;
  lastRun: EngineRun | null;
  sourceHealth: SourceHealth | null;
}
export interface EnginesStatus {
  engines: Record<EngineName, EngineHealth>;
  sensors: EngineSensor[];
  checkedAt: string;
}
export interface UnifiedRun {
  runId: string;
  analyzedAt: string;
  origin: (typeof OFFLINE_ORIGINS)[number];
  pcapSha256: string | null;
  engines: Record<EngineName, { version: string | null; status: string; platform: string | null }>;
  records: { total: number; suricata: number; zeek: number };
  suricataAlertRecords: number;
  sharedFlows: number;
  signals: number;
  incidents: number;
  evidenceChainsComplete: number;
  duplicateEventIds: number;
}
export interface UnifiedSummary {
  runs: UnifiedRun[];
  engineAnalyses: number;
}
export interface AnalyzeResult {
  runId: string;
  duplicate: boolean;
  addedEvents: number;
  origin: "lab_simulation";
  liveCounted: false;
}

const isTime = (v: unknown): v is string => typeof v === "string" && Number.isFinite(Date.parse(v));

function parseHealth(v: unknown, engine: EngineName): EngineHealth | null {
  if (!isRec(v) || v.engine !== engine || !isRec(v.limits)) return null;
  const state = oneOf(v.state, ENGINE_STATES);
  const reason = strOrNull(v.reason);
  const expectedVersion = str(v.expected_version);
  const platform = str(v.platform);
  const memoryMib = num(v.limits.memory_mib);
  const timeoutS = num(v.limits.timeout_s);
  const limitMechanism = str(v.limits.mechanism);
  if (!state || reason === undefined || !expectedVersion || !platform || v.live !== "blocked") return null;
  if (memoryMib === null || timeoutS === null || !limitMechanism) return null;
  if ((state === "ready") !== (reason === null)) return null;
  return { engine, state, reason, expectedVersion, platform, live: "blocked", memoryMib, timeoutS, limitMechanism };
}

function parseRun(v: unknown): EngineRun | null | undefined {
  if (v === null) return null;
  if (!isRec(v)) return undefined;
  const runId = str(v.run_id);
  const status = str(v.status);
  const version = strOrNull(v.version);
  const errorCode = strOrNull(v.error_code);
  if (!runId || !status || !isTime(v.analyzed_at) || version === undefined || errorCode === undefined) return undefined;
  if (!oneOf(v.origin, OFFLINE_ORIGINS)) return undefined;
  return { runId, analyzedAt: v.analyzed_at, status, version, errorCode };
}

export function parseEnginesStatus(v: unknown): EnginesStatus | null {
  if (!isRec(v) || !isRec(v.engines) || !Array.isArray(v.sensors) || !isTime(v.checked_at)) return null;
  if (v.auto_install !== false || v.auto_start !== false) return null;
  const suricata = parseHealth(v.engines.suricata, "suricata");
  const zeek = parseHealth(v.engines.zeek, "zeek");
  if (!suricata || !zeek) return null;
  const sensors: EngineSensor[] = [];
  for (const s of v.sensors) {
    if (!isRec(s)) return null;
    const kind = oneOf(s.kind, ENGINE_NAMES);
    const sensorId = str(s.sensor_id);
    const name = str(s.name);
    const engineVersion = strOrNull(s.engine_version);
    const observationCount = num(s.observation_count);
    const lastRun = parseRun(s.last_run ?? null);
    const sourceHealth = parseSourceHealth(s.source_health);
    if (!kind || !sensorId || !name || engineVersion === undefined || observationCount === null || lastRun === undefined || sourceHealth === undefined) return null;
    sensors.push({ sensorId, name, kind, engineVersion, observationCount, lastRun, sourceHealth });
  }
  return { engines: { suricata, zeek }, sensors, checkedAt: v.checked_at };
}

export function parseUnifiedSummary(v: unknown): UnifiedSummary | null {
  if (!isRec(v) || !Array.isArray(v.runs) || !isRec(v.audit)) return null;
  const engineAnalyses = num(v.audit.engine_analyses);
  if (engineAnalyses === null) return null;
  const runs: UnifiedRun[] = [];
  for (const r of v.runs) {
    if (!isRec(r) || !isRec(r.engines) || !isRec(r.records) || !isRec(r.signals)) return null;
    const origin = oneOf(r.origin, OFFLINE_ORIGINS);
    // A live record in an offline run would be a labelling fault: refuse the payload rather than show it.
    if (!origin || r.live_origin_records !== 0) return null;
    const runId = str(r.run_id);
    const pcapSha256 = strOrNull(r.pcap_sha256);
    const counts = [r.records.total, r.records.suricata, r.records.zeek, r.suricata_ids_alert_records, r.shared_flows,
      r.signals.total, r.incidents, r.evidence_chains_complete, r.duplicate_event_ids].map(num);
    if (!runId || !isTime(r.analyzed_at) || pcapSha256 === undefined || counts.some((c) => c === null || c < 0)) return null;
    const [total, suri, zk, alerts, shared, signals, incidents, chains, dups] = counts as number[];
    if (total !== suri! + zk!) return null;
    const engines = {} as UnifiedRun["engines"];
    for (const name of ENGINE_NAMES) {
      const e = r.engines[name];
      if (!isRec(e)) return null;
      const version = strOrNull(e.version);
      const status = str(e.status);
      const platform = strOrNull(e.platform);
      if (version === undefined || !status || platform === undefined) return null;
      engines[name] = { version, status, platform };
    }
    runs.push({
      runId, analyzedAt: r.analyzed_at, origin, pcapSha256, engines,
      records: { total: total!, suricata: suri!, zeek: zk! }, suricataAlertRecords: alerts!, sharedFlows: shared!,
      signals: signals!, incidents: incidents!, evidenceChainsComplete: chains!, duplicateEventIds: dups!,
    });
  }
  return { runs, engineAnalyses };
}

export function parseAnalyzeResult(v: unknown): AnalyzeResult | null {
  if (!isRec(v) || v.origin !== "lab_simulation" || v.liveCounted !== false) return null;
  const runId = str(v.run_id);
  const addedEvents = num(v.added_events);
  if (!runId || typeof v.duplicate !== "boolean" || addedEvents === null) return null;
  return { runId, duplicate: v.duplicate, addedEvents, origin: "lab_simulation", liveCounted: false };
}

/** The run that both engines analysed most recently, if any (a Suricata-only run is not a unified run). */
export const latestUnifiedRun = (summary: UnifiedSummary): UnifiedRun | null =>
  summary.runs.find((r) => r.engines.suricata.status === "succeeded" && r.engines.zeek.status === "succeeded"
    && r.engines.zeek.platform === "wsl2-linux") ?? null;

export const getEnginesStatus = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/windows/ids/engines", signal ? { parse: parseEnginesStatus, signal } : { parse: parseEnginesStatus });
export const getUnifiedSummary = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/windows/ids/unified", signal ? { parse: parseUnifiedSummary, signal } : { parse: parseUnifiedSummary });
export const analyzeLabFixture = (request: RequestFn) =>
  request("/api/v1/windows/ids/engines/analyze", { method: "POST", body: { case: "lab_fixture" }, parse: parseAnalyzeResult });
