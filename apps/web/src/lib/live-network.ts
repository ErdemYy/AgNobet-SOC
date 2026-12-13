/**
 * Live Network Studio client for the `agnobet.live.v1` contract (Phase 4K).
 *
 * The API decides everything that matters (mode, gates, role-based detail); this module only validates the shape
 * strictly and rejects anything else, so the UI never renders numbers it did not receive. The same contract is meant
 * for the later Android tablet client.
 */
import { isRec } from "@/lib/validate";

export const LIVE_CONTRACT = "agnobet.live.v1";
export const LIVE_BASE = "/api/v1/live";
export type LiveMode = "idle" | "real_live" | "isolated_lab";
/** What the studio shows. `recorded_demo` is chosen in the UI and served by Demo Studio, never by the live API. */
export type ViewMode = LiveMode | "recorded_demo";
export type CaptureSource = "live" | "lab_live";

export type SeriesPoint = { t: number; offset?: number; packets: number; bytes: number };
export type ProtocolRow = { protocol: string; packets: number; share: number };
export type Connection = {
  protocol: string; sourcePort: number | null; destinationPort: number | null; packets: number; bytes: number;
  durationSeconds: number | null; lastSeen: string; source: string; destination: string;
};
export type Device = { tag: string; role: "local" | "peer"; addressClass: string; version: number; packets: number; bytes: number; lastSeen: string };
export type Pair = { source: string; destination: string; connections: number; packets: number };
export type LiveEvent = {
  id: string; source: CaptureSource; detector: string; severity: string | null; status: string | null;
  attackType: string | null; rule: string | null; mitre: string[]; firstSeen: string | null; lastSeen: string | null;
  occurrences: number; incidentId: string | null; destinationPort: number | null; sourceEndpoint: string | null;
};
/** Watched by a detector whose gate is below live: shown apart, never an alert. */
export type ShadowObservation = {
  id: string; source: CaptureSource; detector: string; gate: string | null; attackType: string | null; severity: string | null;
  confidence: number | null; firstSeen: string | null; lastSeen: string | null; occurrences: number; sourceEndpoint: string | null;
};
export type TimelineItem = {
  at: string; kind: "session_started" | "session_stopped" | "alert"; source?: string | null; reason?: string | null;
  purpose?: string | null; detector?: string; severity?: string | null; incidentId?: string | null;
};
export type Decision = { allowed: boolean; reasons: string[]; kind: "physical" | "isolated_lab"; physicalLive?: string };
export type AdapterRow = {
  id: string; name: string; kind: "physical" | "isolated_lab"; ready: boolean;
  network?: { category: string; tag: string | null }; decision?: Decision;
};
export type EngineRow = { state: string | null; expectedVersion: string | null; mode: string | null; live: string };

export type LiveSnapshot = {
  contract: typeof LIVE_CONTRACT; schemaVersion: 1; generatedAt: string; mode: LiveMode;
  session: {
    state: string; reason: string | null; captureSource: CaptureSource | null; dependency: string;
    packets: number; bytes: number; elapsedSeconds: number | null; limitSeconds: number | null; maxPackets: number | null;
    selectedAdapter: { id: string; name: string; kind: "physical" | "isolated_lab" } | null;
    payloadRetention: "none"; snaplenBytes: number; rawPcap: "not_recorded" | "lab_spool";
  };
  traffic: { pps: number; bps: number; packets: number; bytes: number; series: SeriesPoint[]; seriesSeconds: number };
  protocols: ProtocolRow[];
  connections: { active: number; items: Connection[]; restricted: boolean; evicted: number };
  devices: { count: number; evicted: number; byClass: Record<string, number>; local: number; peer: number; restricted: boolean; items?: Device[] };
  pairs: Pair[];
  events: {
    items: LiveEvent[]; liveDetectors: { id: string; gate: string; liveAlert: boolean }[]; counts: Record<string, number>;
    shadow?: ShadowObservation[];
  };
  timeline: TimelineItem[];
  engines: Record<string, EngineRow>;
  authorization: {
    physicalLive: "ACCEPTED" | "BLOCKED"; npcap: string | null; canStart: boolean; canStop: boolean; autoStart: false;
    /** Administrator only: active network authorizations (masked network tag, never the network itself). */
    authorizations?: AuthorizationRow[];
  };
  adapters: AdapterRow[];
  limits: Record<string, number>;
};

const num = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v >= 0;
const str = (v: unknown): v is string => typeof v === "string";
const arr = (v: unknown): v is unknown[] => Array.isArray(v);

/** Strict parser: any field out of contract rejects the whole snapshot (rendered as "unavailable", never guessed). */
export function parseSnapshot(raw: unknown): LiveSnapshot | null {
  if (!isRec(raw) || raw.contract !== LIVE_CONTRACT || raw.schemaVersion !== 1) return null;
  if (!["idle", "real_live", "isolated_lab"].includes(raw.mode as string)) return null;
  const { session: s, traffic: t, connections: c, devices: d, events: e, authorization: a } = raw;
  if (!isRec(s) || !str(s.state) || !num(s.packets) || !num(s.bytes) || s.payloadRetention !== "none") return null;
  if (s.captureSource !== null && s.captureSource !== "live" && s.captureSource !== "lab_live") return null;
  // A mode must agree with the capture source: an isolated lab can never be presented as real live, or the reverse.
  if (raw.mode === "isolated_lab" && s.captureSource !== "lab_live") return null;
  if (raw.mode === "real_live" && s.captureSource !== "live") return null;
  if (!isRec(t) || !num(t.pps) || !num(t.bps) || !arr(t.series)
    || !t.series.every(p => isRec(p) && num(p.t) && num(p.packets) && num(p.bytes))) return null;
  if (!arr(raw.protocols) || !raw.protocols.every(p => isRec(p) && str(p.protocol) && num(p.packets) && num(p.share))) return null;
  if (!isRec(c) || !num(c.active) || !arr(c.items) || typeof c.restricted !== "boolean") return null;
  if (!isRec(d) || !num(d.count) || typeof d.restricted !== "boolean" || (d.items !== undefined && !arr(d.items))) return null;
  if (!arr(raw.pairs) || !isRec(e) || !arr(e.items) || !arr(e.liveDetectors) || !arr(raw.timeline)) return null;
  if (!e.items.every(x => isRec(x) && (x.source === "live" || x.source === "lab_live"))) return null;
  if (e.shadow !== undefined && (!arr(e.shadow)
    || !e.shadow.every(x => isRec(x) && str(x.detector) && (x.source === "live" || x.source === "lab_live")))) return null;
  if (!isRec(raw.engines) || !isRec(a) || (a.physicalLive !== "ACCEPTED" && a.physicalLive !== "BLOCKED") || a.autoStart !== false) return null;
  if (!arr(raw.adapters) || !raw.adapters.every(x => isRec(x) && str(x.id) && (x.kind === "physical" || x.kind === "isolated_lab"))) return null;
  return raw as unknown as LiveSnapshot;
}

/** The six separate statements of the network authorization wizard (all required, server-checked). */
export const ATTESTATIONS = ["networkOwnerOrAdministrator", "ownTrustedPrivateNetwork", "householdInformed",
  "passiveMetadataOnly", "noContentInspection", "revocableAnyTime"] as const;
export type Attestation = (typeof ATTESTATIONS)[number];
/** What enabling physical live monitoring acknowledges (product setting, default off). */
export const SETTING_ACKNOWLEDGEMENTS = ["passiveMetadataOnly", "ownAuthorizedNetworksOnly", "perSessionAuthorizationRequired"] as const;
export const AUTH_DEFAULT_MINUTES = 5;
export const AUTH_MAX_MINUTES = 30;

export type AuthorizationBody = {
  interface: string; scopeKind: "own_home_network" | "own_lab_network" | "written_permission"; scope: string;
  attestations: Record<Attestation, true>; durationMinutes: number;
};
export type AuthorizationRow = {
  id: string; interface?: string; state: string; expiresAt: string; networkTag: string; networkCategory: string; used: boolean;
};

/**
 * Subscribe to the SSE stream; after two stream failures (or when EventSource is unavailable) fall back to polling
 * the snapshot once per second. Returns an unsubscribe function.
 */
export function subscribeLive(options: {
  onSnapshot: (s: LiveSnapshot) => void;
  onState: (state: "stream" | "polling" | "unavailable" | "ended") => void;
  poll: () => Promise<LiveSnapshot | null>;
  eventSource?: typeof EventSource | undefined;
  intervalMs?: number;
  streamRetryMs?: number;
}): () => void {
  // A refused or broken stream (e.g. a transient 429 stream_limit while a previous page's stream is still being
  // released) falls back to polling, and polling hands back to the stream after `streamRetryMs`: one attempt each
  // time, never a tight loop, and the server's per-session stream ceiling is unchanged.
  const { onSnapshot, onState, poll, intervalMs = 1000, streamRetryMs = 15_000 } = options;
  const Source = options.eventSource ?? (typeof EventSource === "undefined" ? undefined : EventSource);
  let stopped = false;
  let failures = 0;
  let source: EventSource | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const startPolling = () => {
    onState("polling");
    const retryAt = Date.now() + streamRetryMs;
    const tick = async () => {
      if (stopped) return;
      if (Source && Date.now() >= retryAt) { failures = 0; startStream(); return; }
      const snap = await poll();
      if (stopped) return;
      if (snap) onSnapshot(snap);
      else onState("unavailable");
      timer = setTimeout(() => void tick(), intervalMs);
    };
    void tick();
  };
  const startStream = () => {
    if (!Source) return startPolling();
    source = new Source(`${LIVE_BASE}/stream`);
    source.addEventListener("snapshot", (ev) => {
      let data: unknown;
      try { data = JSON.parse((ev as MessageEvent<string>).data); } catch { data = null; }
      const snap = parseSnapshot(data);
      if (snap) { failures = 0; onState("stream"); onSnapshot(snap); }
    });
    source.addEventListener("end", (ev) => {
      let reason = "";
      try { reason = String((JSON.parse((ev as MessageEvent<string>).data) as {reason?: string}).reason ?? ""); } catch { /* ignore */ }
      source?.close();
      if (reason === "session_ended") { onState("ended"); return; }
      if (!stopped) startStream();   // lifetime reached: reconnect
    });
    source.onerror = () => {
      source?.close();
      failures += 1;
      if (stopped) return;
      if (failures >= 2) startPolling();
      else timer = setTimeout(startStream, 2000);
    };
  };
  startStream();
  return () => { stopped = true; source?.close(); clearTimeout(timer); };
}

/** Bits per second from bytes per second, for display only. */
export const toBits = (bytesPerSecond: number) => bytesPerSecond * 8;
