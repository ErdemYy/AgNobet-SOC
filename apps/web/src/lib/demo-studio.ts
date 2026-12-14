/**
 * Demo Studio API (`/api/v1/demo/*`). Every status shown in the UI comes from here; a payload that claims an
 * offline analysis was live, or that lacks the fields the UI relies on, is rejected rather than shown.
 */
import { isRec } from "./validate";

export type ScenarioStatus = "ready" | "limited" | "blocked" | "not_run" | "needs_memory";
export type Scenario = {
  id: string; key: string; kind: "signals" | "normal" | "soc" | "shadow" | "live"; category: string; engine: string;
  rules: string[]; recording: string | null; source: string; status: ScenarioStatus; reasons: string[];
  verified: Record<string, unknown>; mitre: string[]; links: string[];
};
export type Recording = {
  id: string; file: string; sha256: string; size: number; packets: number; origin: string; classification: string;
  synthetic: boolean; source: string; license: string; engines: string[]; available: boolean; integrity: string; inSoc: boolean;
  /** Phase 4J-R: "not_distributed" recordings (CIC-IDS2017 excerpts) are catalogued but never shipped. */
  distribution?: "packaged" | "not_distributed"; required?: boolean;
};
export type Catalog = { scenarios: Scenario[]; recordings: Recording[]; internetRequired: false; maxUploadBytes: number };
export type Condition = { id: string; ok: boolean; detail?: unknown; optional?: boolean };
export type LiveLab = { conditions: Condition[]; startEnabled: boolean; requiresAdmin: boolean; requiresExplicitConsent: boolean; armed: boolean; pipelineState: string | null };
export type Health = { checks: Condition[]; liveLab: LiveLab; fallbackAvailable: boolean; analysisAvailable: boolean };
export type RunSummary = { runId: string; origin: string; classification: string; pcapSha256: string; events: number;
  eventKinds: Record<string, number>; engines: Record<string, { version: string | null; status: string | null; logFiles: Record<string, number> }> };
export type RecordedSignal = { detector: string; rule: string; severity: string; mitre: string[]; detectedAt: string; evidence: number };
export type Recorded = { label: "recorded"; integrity: "verified"; recordedAt: string; runs: Record<string, RunSummary & { signals: RecordedSignal[]; manifestSha256: string }>;
  incidents: { severity: string; rules: string[]; signals: number; mitre: string[]; detectors?: string[]; titleTr?: string; titleEn?: string }[]; udpIcmpShadow: { total: Record<string, number> } };
export type AnalysisResult = { run: RunSummary; duplicate: boolean; sha256: string; displayName: string; recording: string | null;
  publishedToSoc: boolean; socReason: string | null; addedEvents: number; elapsedMs: number; liveCounted: false; label: "analysed_now";
  signals: { id: string; detector: string; rule: string; severity: string; mitre: string[] }[];
  comparison: { recordedRunId: string; eventKindsMatch: boolean; suricataLogsMatch: boolean; recordedSignals: number } | null;
  inspection?: { format: string; linktype: string; packets: number } };

const STATUSES = new Set(["ready", "limited", "blocked", "not_run", "needs_memory"]);
const strs = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === "string");
const cond = (v: unknown): v is Condition => isRec(v) && typeof v.id === "string" && typeof v.ok === "boolean";

export function parseCatalog(v: unknown): Catalog | null {
  if (!isRec(v) || v.internetRequired !== false || !Array.isArray(v.scenarios) || !Array.isArray(v.recordings)) return null;
  const scenarios = v.scenarios.every(s => isRec(s) && typeof s.id === "string" && typeof s.key === "string" &&
    typeof s.status === "string" && STATUSES.has(s.status) && strs(s.reasons) && strs(s.mitre) && strs(s.rules) && strs(s.links) &&
    isRec(s.verified) && typeof s.source === "string" && s.source !== "live");
  const recordings = v.recordings.every(r => isRec(r) && typeof r.id === "string" && typeof r.sha256 === "string" &&
    /^[0-9a-f]{64}$/.test(r.sha256) && typeof r.available === "boolean" && typeof r.synthetic === "boolean" && r.origin !== "live" &&
    (r.distribution === undefined || r.distribution === "packaged" || r.distribution === "not_distributed"));
  return scenarios && recordings ? v as unknown as Catalog : null;
}

export function parseLiveLab(v: unknown): LiveLab | null {
  return isRec(v) && Array.isArray(v.conditions) && v.conditions.every(cond) && typeof v.startEnabled === "boolean" &&
    v.requiresExplicitConsent === true ? v as unknown as LiveLab : null;
}

export function parseHealth(v: unknown): Health | null {
  return isRec(v) && Array.isArray(v.checks) && v.checks.every(cond) && parseLiveLab(v.liveLab) !== null &&
    typeof v.fallbackAvailable === "boolean" && typeof v.analysisAvailable === "boolean" ? v as unknown as Health : null;
}

export function parseRecorded(v: unknown): Recorded | null {
  return isRec(v) && v.label === "recorded" && v.integrity === "verified" && isRec(v.runs) && Array.isArray(v.incidents)
    ? v as unknown as Recorded : null;
}

export function parseAnalysis(v: unknown): AnalysisResult | null {
  if (!isRec(v) || v.liveCounted !== false || v.label !== "analysed_now" || !isRec(v.run) || !Array.isArray(v.signals)) return null;
  const origin = v.run.origin;
  return origin === "lab_simulation" || origin === "pcap_replay" ? v as unknown as AnalysisResult : null;
}

export const shortSha = (sha: string) => `${sha.slice(0, 12)}…${sha.slice(-6)}`;
export function formatBytes(n: number, locale: string) {
  const units = ["B", "KiB", "MiB", "GiB"];
  let i = 0, x = n;
  while (x >= 1024 && i < units.length - 1) { x /= 1024; i++; }
  return `${x.toLocaleString(locale, { maximumFractionDigits: i ? 1 : 0 })} ${units[i]}`;
}

/** Live lab start through the existing Phase 4C APIs: lab consent, raw-PCAP consent, then the single start. */
export const LAB_INTERFACE = "AGNOBET-VIRTUAL-LAB-LOOPBACK";
export const labConsentBody = { interface: LAB_INTERFACE, purpose: "virtual_lab_portscan", durationMinutes: 10, condition: null,
  scope: "Demo Studio · isolated loopback lab 127.77.0.0/24 only", noRawPcap: true };
export const spoolConsentBody = { interface: LAB_INTERFACE, durationMinutes: 10, scope: "Demo Studio isolated lab acceptance",
  rawPcapToDisk: true, quotaMiB: 64, retentionHours: 1, snaplen: 512, acknowledgement: "raw-pcap-to-disk" };
