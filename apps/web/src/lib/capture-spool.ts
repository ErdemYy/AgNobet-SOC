/**
 * Capture pipeline status (`/api/v1/windows/ids/spool`).
 *
 * Raw PCAP to disk needs its own consent. Only the admin spool start (Phase 4C, gated by the lab_live publish
 * decision, which is closed by default) attaches a producer, so the normal state is "no consent, producer idle". Every counter comes from the metadata-only ledger. A payload
 * that claims persistent raw PCAP, packet bytes in the ledger or live publishing is rejected rather than shown.
 */
import type { RequestFn } from "./api";
import { isRec, num, str, strOrNull } from "./validate";

export const CHUNK_STATUSES = ["analysed", "partial", "duplicate", "failed"] as const;
export type ChunkStatus = (typeof CHUNK_STATUSES)[number];

export interface LastChunk {
  seq: number;
  sha256: string;
  status: ChunkStatus;
  runId: string | null;
  errorCode: string | null;
  at: string;
  engines: { suricata: string | null; zeek: string | null };
}
export interface SpoolStatus {
  consentGranted: boolean;
  activeConsents: number;
  producerState: string;
  stopReason: string | null;
  ledger: {
    sealed: number; analysed: number; partial: number; duplicates: number; failed: number;
    attemptFailures: number; quarantined: number; deleted: number; pending: number;
  };
  lastChunk: LastChunk | null;
  limits: { maxMinutes: number; maxQuotaMib: number; maxRetentionHours: number; chunkSeconds: number; chunkMaxMib: number };
}

const isTime = (v: unknown): v is string => typeof v === "string" && Number.isFinite(Date.parse(v));
const count = (v: unknown): number | null => { const n = num(v); return n !== null && Number.isInteger(n) && n >= 0 ? n : null; };

function engineStatus(v: unknown, name: string): string | null | undefined {
  if (v === undefined || v === null) return null;
  if (!isRec(v)) return undefined;
  const e = v[name];
  if (e === undefined) return null;
  return isRec(e) ? str(e.status) ?? undefined : undefined;
}

function parseLast(v: unknown): LastChunk | null | undefined {
  if (v === null) return null;
  if (!isRec(v)) return undefined;
  const seq = count(v.seq);
  const sha256 = str(v.sha256);
  const status = CHUNK_STATUSES.find((s) => s === v.status);
  const runId = strOrNull(v.run_id ?? null);
  const errorCode = strOrNull(v.error_code ?? null);
  const suricata = engineStatus(v.engines, "suricata");
  const zeek = engineStatus(v.engines, "zeek");
  if (seq === null || !sha256 || !/^[a-f0-9]{64}$/.test(sha256) || !status || !isTime(v.at)) return undefined;
  if (runId === undefined || errorCode === undefined || suricata === undefined || zeek === undefined) return undefined;
  return { seq, sha256, status, runId, errorCode, at: v.at, engines: { suricata, zeek } };
}

export function parseSpoolStatus(v: unknown): SpoolStatus | null {
  if (!isRec(v) || !isRec(v.raw_pcap_consent) || !isRec(v.producer) || !isRec(v.ledger) || !isRec(v.privacy)
    || !isRec(v.policy_limits)) return null;
  if (v.privacy.raw_pcap_persistent !== false || v.privacy.ledger_has_packet_bytes !== false) return null;
  if (v.live_capture !== "requires_separate_consent" || v.live_publish !== "blocked_until_live_acceptance") return null;
  const granted = v.raw_pcap_consent.granted;
  const active = count(v.raw_pcap_consent.active);
  const producerState = str(v.producer.state);
  const stopReason = strOrNull(v.producer.stop_reason ?? null);
  if (typeof granted !== "boolean" || active === null || !producerState || stopReason === undefined) return null;
  const keys = ["sealed", "analysed", "partial", "duplicates", "failed", "attempt_failures", "quarantined", "deleted", "pending"] as const;
  const ledger = v.ledger;
  const values = keys.map((k) => count(ledger[k]));
  if (values.some((x) => x === null)) return null;
  const [sealed, analysed, partial, duplicates, failed, attemptFailures, quarantined, deleted, pending] = values as number[];
  const lastChunk = parseLast(v.ledger.last_chunk ?? null);
  if (lastChunk === undefined) return null;
  const l = v.policy_limits;
  const limits = [l.max_minutes, l.max_quota_mib, l.max_retention_hours, l.chunk_seconds, l.chunk_max_mib].map(count);
  if (limits.some((x) => x === null)) return null;
  const [maxMinutes, maxQuotaMib, maxRetentionHours, chunkSeconds, chunkMaxMib] = limits as number[];
  return {
    consentGranted: granted, activeConsents: active, producerState, stopReason,
    ledger: { sealed: sealed!, analysed: analysed!, partial: partial!, duplicates: duplicates!, failed: failed!,
      attemptFailures: attemptFailures!, quarantined: quarantined!, deleted: deleted!, pending: pending! },
    lastChunk,
    limits: { maxMinutes: maxMinutes!, maxQuotaMib: maxQuotaMib!, maxRetentionHours: maxRetentionHours!,
      chunkSeconds: chunkSeconds!, chunkMaxMib: chunkMaxMib! },
  };
}

export const getSpoolStatus = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/windows/ids/spool", signal ? { parse: parseSpoolStatus, signal } : { parse: parseSpoolStatus });
