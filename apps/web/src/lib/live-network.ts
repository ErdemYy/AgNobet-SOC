/**
 * Live Network Studio client for the `agnobet.live.v1` contract (Phase 4K).
 *
 * The API decides everything that matters (mode, gates, role-based detail); this module only validates the shape
 * strictly and rejects anything else, so the UI never renders numbers it did not receive. The same contract is meant
 * for the later Android tablet client.
 */
import { isDemoProfile } from "./data-profile";
import { parseQuality, type Runtime } from "./runtime";
import { isRec } from "@/lib/validate";

export const LIVE_CONTRACT = "agnobet.live.v1";
export const LIVE_BASE = "/api/v1/live";
export type LiveMode = "idle" | "real_live" | "isolated_lab";
/** What the studio shows. `recorded_demo` is chosen in the UI and served by Demo Studio, never by the live API. */
export type ViewMode = LiveMode | "recorded_demo";
export type CaptureSource = "live" | "lab_live";

export type SeriesPoint = { t: number; offset?: number; measuredAt?: string; packets: number; bytes: number;
  /** Sent by and received by this computer; absent from servers before 2.0.0-rc.6 and from traffic inside the computer. */
  outboundBytes?: number; inboundBytes?: number };
type Accounting = { recordsObserved: number | null; packetsProcessed: number | null;
  physicalDropCounters: "unsupported"; telemetrySamplesLost: number | null };

// t is a monotonic bucket identifier, never a Unix timestamp. Old servers only
// support relative labels. A repeated bucket replaces itself, it is never added.
export function bucketLabel(point: SeriesPoint, locale: string, timeZone?: string) {
  if (!point.measuredAt) return point.offset === undefined ? "—" : `+${point.offset} ${locale === "tr" ? "sn" : "s"}`;
  return new Intl.DateTimeFormat(locale, { timeZone, hourCycle: "h23", hour: "2-digit",
    minute: "2-digit", second: "2-digit" }).format(new Date(point.measuredAt));
}

export function orderedSnapshot(previous: LiveSnapshot | null, next: LiveSnapshot) {
  if (!previous?.runtime || !next.runtime) return next;
  const start = Date.parse(next.runtime.startedAt ?? "");
  const prior = Date.parse(previous.runtime.startedAt ?? "");
  if (start < prior) return previous;
  if (start !== prior) return next;
  if (previous.session.captureSource !== next.session.captureSource ||
      (previous.mode === "idle" && next.mode !== "idle") ||
      next.session.packets < previous.session.packets ||
      Date.parse(next.runtime.sample?.measuredAt ?? "") < Date.parse(previous.runtime.sample?.measuredAt ?? "")) return previous;
  return next;
}

export function staleSample(snap: LiveSnapshot) {
  const sample = snap.runtime?.sample;
  return snap.mode !== "idle" && !!sample && Date.parse(snap.generatedAt) - Date.parse(sample.measuredAt) > 5000;
}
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
  runtime?: Runtime;
  contract: typeof LIVE_CONTRACT; schemaVersion: 1; generatedAt: string; mode: LiveMode;
  session: {
    state: string; reason: string | null; captureSource: CaptureSource | null; dependency: string;
    packets: number; bytes: number; elapsedSeconds: number | null; limitSeconds: number | null; maxPackets: number | null;
    selectedAdapter: { id: string; name: string; kind: "physical" | "isolated_lab" } | null;
    payloadRetention: "none"; snaplenBytes: number; rawPcap: "not_recorded" | "lab_spool";
  };
  traffic: { pps: number; bps: number; packets: number; bytes: number; series: SeriesPoint[]; seriesSeconds: number; accounting?: Accounting;
    /** Last completed second. Every second up to it was observed, so one without a row is a measured zero. */
    seriesThrough?: number | null; direction?: Record<"outbound" | "inbound" | "internal", { packets: number; bytes: number }> | null };
  protocols: ProtocolRow[];
  connections: { active: number; items: Connection[]; restricted: boolean; evicted: number };
  devices: { count: number; evicted: number; byClass: Record<string, number>; local: number; peer: number; restricted: boolean; items?: Device[];
    peerByClass?: Record<string, number>; unique?: number | null; capacity?: number };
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

/**
 * How many different addresses were seen. Entries that left a full table may return, so from then on the table's size
 * is only a lower bound: the total is unknown.
 */
export const endpointsCapped = (d: LiveSnapshot["devices"]) => d.evicted > 0;
/** The flow table drops idle flows by itself; only a full table that also evicted hides active ones. */
export const connectionsCapped = (s: LiveSnapshot) =>
  s.connections.evicted > 0 && typeof s.limits.maxFlows === "number" && s.connections.active >= s.limits.maxFlows;
/** A lower bound is written as one. */
export const atLeast = (n: number, capped: boolean, locale: string) => `${n.toLocaleString(locale)}${capped ? "+" : ""}`;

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
    || !t.series.every(p => isRec(p) && num(p.t) && num(p.packets) && num(p.bytes)
      && (p.outboundBytes === undefined || num(p.outboundBytes)) && (p.inboundBytes === undefined || num(p.inboundBytes)))) return null;
  if (!arr(raw.protocols) || !raw.protocols.every(p => isRec(p) && str(p.protocol) && num(p.packets) && num(p.share))) return null;
  if (!isRec(c) || !num(c.active) || !arr(c.items) || typeof c.restricted !== "boolean") return null;
  if (!isRec(d) || !num(d.count) || typeof d.restricted !== "boolean" || (d.items !== undefined && !arr(d.items))) return null;
  if (!arr(raw.pairs) || !isRec(e) || !arr(e.items) || !arr(e.liveDetectors) || !arr(raw.timeline)) return null;
  if (!e.items.every(x => isRec(x) && (x.source === "live" || x.source === "lab_live"))) return null;
  if (e.shadow !== undefined && (!arr(e.shadow)
    || !e.shadow.every(x => isRec(x) && str(x.detector) && (x.source === "live" || x.source === "lab_live")))) return null;
  if (!isRec(raw.engines) || !isRec(a) || (a.physicalLive !== "ACCEPTED" && a.physicalLive !== "BLOCKED") || a.autoStart !== false) return null;
  if (!arr(raw.adapters) || !raw.adapters.every(x => isRec(x) && str(x.id) && (x.kind === "physical" || x.kind === "isolated_lab"))) return null;
  if (t.seriesThrough !== undefined && t.seriesThrough !== null && !Number.isSafeInteger(t.seriesThrough)) return null;
  if (t.direction !== undefined && t.direction !== null) {
    const way = t.direction;
    if (!isRec(way) || !["outbound", "inbound", "internal"].every(k => { const v = way[k]; return isRec(v) && num(v.packets) && num(v.bytes); })) return null;
  }
  const snap = raw as unknown as LiveSnapshot;
  const accounting = t.accounting;
  const validCount = (v: unknown) => v === null || (num(v) && Number.isSafeInteger(v));
  if (accounting !== undefined && (!isRec(accounting) || accounting.physicalDropCounters !== "unsupported"
    || !validCount(accounting.recordsObserved) || !validCount(accounting.packetsProcessed)
    || !validCount(accounting.telemetrySamplesLost)
    || (accounting.packetsProcessed !== null && (accounting.packetsProcessed !== s.packets
      || !num(accounting.recordsObserved) || accounting.recordsObserved < s.packets)))) return null;
  const buckets = new Map<number, SeriesPoint>();
  for (const point of snap.traffic.series) {
    if (!Number.isSafeInteger(point.t) || (point.offset !== undefined && (!num(point.offset) || !Number.isSafeInteger(point.offset)))
      || (point.measuredAt !== undefined && (typeof point.measuredAt !== "string" ||
        !/^\d{4}-\d\d-\d\dT.*(?:Z|\+00:00)$/.test(point.measuredAt) || !Number.isFinite(Date.parse(point.measuredAt))))) return null;
    buckets.set(point.t, point);
  }
  const series = [...buckets.values()].sort((a, b) => a.t - b.t);
  return { ...snap, traffic: { ...snap.traffic, series } };
}

export const feedUrl = (kind: "snapshot" | "stream") =>
  `${LIVE_BASE}/${kind}${isDemoProfile() ? "" : "?view=runtime-v2"}`;

/** Legacy servers can ignore the query. Accept only explicit V1 there, with no quality claim. */
export function parseFeed(raw: unknown): LiveSnapshot | null {
  if (!isRec(raw)) return null;
  if (raw.contract === LIVE_CONTRACT) {
    if (isDemoProfile() ? raw.fixture !== "AGNOBET_TEST_FIXTURE" : "fixture" in raw) return null;
    if ("runtime" in raw) return null;
    const legacy = parseSnapshot(raw);
    if (legacy && ["stopped","failed"].includes(legacy.session.state)) return { ...legacy, mode: "idle" };
    return legacy;
  }
  if ("fixture" in raw || isDemoProfile() || raw.contract !== "agnobet.runtime.v2" || raw.schemaVersion !== 2
    || (raw.role !== "admin" && raw.role !== "analyst") || !isRec(raw.quality)
    || !isRec(raw.snapshot) || "fixture" in raw.snapshot) return null;
  const s = parseSnapshot(raw.snapshot);
  const runtime = parseQuality(raw.quality, raw.startedAt);
  if (!s || !runtime || s.authorization.canStart !== (raw.role === "admin")
    || !Number.isFinite(Date.parse(s.generatedAt))
    || (runtime.sample && runtime.startedAt && Date.parse(runtime.sample.measuredAt) < Date.parse(runtime.startedAt))
    || s.session.captureSource !== raw.quality.source || s.session.state !== runtime.phase
    || (s.mode !== "idle") !== ["starting","running","stopping"].includes(runtime.phase)
    || [...s.events.items, ...(s.events.shadow ?? [])].some(e => e.source !== s.session.captureSource)) return null;
  return { ...s, runtime };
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
 * Subscribe to the SSE stream and fall back to polling the snapshot once per second while there is none.
 *
 * A refused or broken stream (e.g. 429 stream_limit when other tabs hold the session's stream slots) never blanks the
 * screen: polling starts at once, and the stream is tried again next to it (after 2 s, then every `streamRetryMs`).
 * Only a failed poll means "unavailable". The server's per-session stream ceiling is unchanged.
 */
export function subscribeLive(options: {
  onSnapshot: (s: LiveSnapshot) => void;
  onState: (state: "stream" | "polling" | "unavailable" | "ended") => void;
  poll: () => Promise<LiveSnapshot | null>;
  eventSource?: typeof EventSource | undefined;
  intervalMs?: number;
  streamRetryMs?: number;
}): () => void {
  const { onSnapshot, onState, poll, intervalMs = 1000, streamRetryMs = 15_000 } = options;
  const Source = options.eventSource ?? (typeof EventSource === "undefined" ? undefined : EventSource);
  let stopped = false;
  let polling = false;
  let failures = 0;
  let source: EventSource | null = null;
  let watchdog: ReturnType<typeof setTimeout> | undefined;
  let pollTimer: ReturnType<typeof setTimeout> | undefined;
  let retryTimer: ReturnType<typeof setTimeout> | undefined;

  const startPolling = () => {
    if (stopped || polling) return;
    polling = true;
    const tick = async () => {
      const snap = await poll().catch(() => null);
      if (stopped || !polling) return;
      if (snap) { onState("polling"); onSnapshot(snap); }
      else onState("unavailable");
      pollTimer = setTimeout(() => void tick(), intervalMs);
    };
    void tick();
  };
  const stop = () => {
    stopped = true;
    polling = false;
    source?.close();
    source = null;
    for (const timer of [watchdog, pollTimer, retryTimer]) clearTimeout(timer);
  };
  const startStream = () => {
    if (stopped) return;
    if (!Source) return startPolling();
    const current = new Source(feedUrl("stream"));
    source = current;
    const fail = () => {
      if (stopped || source !== current) return;
      clearTimeout(watchdog);
      current.close();
      source = null;
      failures += 1;
      startPolling();
      retryTimer = setTimeout(startStream, failures >= 2 ? streamRetryMs : 2000);
    };
    const arm = () => { clearTimeout(watchdog); watchdog = setTimeout(fail, 6500); };
    arm();
    current.addEventListener("snapshot", (ev) => {
      if (stopped || source !== current) return;
      let data: unknown;
      try { data = JSON.parse((ev as MessageEvent<string>).data); } catch { data = null; }
      const snap = parseFeed(data);
      if (!snap) return fail();
      arm();
      failures = 0;
      polling = false;
      clearTimeout(pollTimer);
      onState("stream");
      onSnapshot(snap);
    });
    current.addEventListener("end", (ev) => {
      if (stopped || source !== current) return;
      clearTimeout(watchdog);
      let reason = "";
      try { reason = String((JSON.parse((ev as MessageEvent<string>).data) as {reason?: string}).reason ?? ""); } catch { /* ignore */ }
      if (reason === "session_ended") { stop(); onState("ended"); return; }
      if (reason !== "stream_lifetime") return fail();
      current.close();
      source = null;
      startStream();   // lifetime reached: reconnect
    });
    current.onerror = fail;
  };
  startStream();
  return stop;
}

/** Bits per second from bytes per second, for display only. */
export const toBits = (bytesPerSecond: number) => bytesPerSecond * 8;
