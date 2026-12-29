/**
 * DETECT-02A.2 · Detection latency contract (agnobet-detection-latency-v1), browser side.
 *
 * Each stamp keeps two readings that are never subtracted from each other: a wall-clock UTC time and a
 * monotonic reading that is only comparable inside its own clock domain. The browser's monotonic clock
 * (performance.now) lives in its own domain per page, so it can never be compared with the server's.
 * These stamps measure; they change nothing that is shown or decided.
 *
 * DETECT-02A.3 (Ü2): the visible stamp also records the page's visibility. A hidden tab's timers and
 * polling are throttled by the browser, so a trace stamped while hidden, or after the tab was hidden
 * since the alert was stored, is not valid for end-to-end latency (decision K5). This records a fact for
 * the harness; it does not change what is shown.
 */
export const LATENCY_SCHEMA = "agnobet-detection-latency-v1";

export interface ClockStamp {
  stage: string;
  utc: string;
  utcDomain: string;
  monotonic: number;
  clockDomain: string;
  /** Server clock function (DETECT-02A.3: "perf_counter"). Resolution only, never accuracy. */
  clockSource?: string;
}

export interface AlertLatency {
  schema: typeof LATENCY_SCHEMA;
  packetWindowEndUtc: string;
  packetClock: string;
  decision: ClockStamp;
  persisted: ClockStamp;
}

export interface PageVisibility {
  /** document.visibilityState when the stamp was taken ("visible", "hidden", ...). */
  state: string;
  /** Browser UTC since when the page has been visible without interruption; null when not visible. */
  visibleSinceUtc: string | null;
}

export interface VisibleStamp extends ClockStamp {
  stage: "frontend_visible";
  utcDomain: "browser-utc";
  visibility: PageVisibility;
  /** The page's own server stamp, if the alert arrived in a stamped page. */
  served?: ClockStamp;
}

const isRec = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const UTC = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|\+00:00)$/;

/** Strict: a malformed stamp is dropped (undefined); the record that carries it is not rejected. */
export function parseStamp(v: unknown): ClockStamp | undefined {
  if (!isRec(v)) return undefined;
  const { stage, utc, utcDomain, monotonic, clockDomain, clockSource } = v;
  if (typeof stage !== "string" || typeof utc !== "string" || !UTC.test(utc) || typeof utcDomain !== "string"
    || typeof monotonic !== "number" || !Number.isFinite(monotonic) || typeof clockDomain !== "string" || !clockDomain) return undefined;
  return { stage, utc, utcDomain, monotonic, clockDomain, ...(typeof clockSource === "string" && clockSource ? { clockSource } : {}) };
}

export function parseAlertLatency(v: unknown): AlertLatency | undefined {
  if (!isRec(v) || v.schema !== LATENCY_SCHEMA || typeof v.packetWindowEndUtc !== "string"
    || typeof v.packetClock !== "string") return undefined;
  const decision = parseStamp(v.decision), persisted = parseStamp(v.persisted);
  if (!decision || !persisted || decision.stage !== "detector_decision" || persisted.stage !== "alert_persisted") return undefined;
  return { schema: LATENCY_SCHEMA, packetWindowEndUtc: v.packetWindowEndUtc, packetClock: v.packetClock, decision, persisted };
}

type VisibilityDoc = Pick<Document, "visibilityState" | "addEventListener">;

/** Follows the page's visibility from the moment it is created. One per page (see pageVisibility). */
export function visibilityTracker(doc: VisibilityDoc, startMs: number, now: () => number = Date.now): () => PageVisibility {
  let since: number | null = doc.visibilityState === "visible" ? startMs : null;
  doc.addEventListener("visibilitychange", () => {
    if (doc.visibilityState !== "visible") since = null;
    else if (since === null) since = now();
  });
  return () => ({ state: doc.visibilityState, visibleSinceUtc: since === null ? null : new Date(since).toISOString() });
}

let pageTracker: (() => PageVisibility) | undefined;
/** The page's visibility, tracked from first use (the alerts view imports this module at load). */
export function pageVisibility(): PageVisibility {
  if (typeof document === "undefined") return { state: "unknown", visibleSinceUtc: null };
  pageTracker ??= visibilityTracker(document, Math.round(performance.timeOrigin));
  return pageTracker();
}
if (typeof document !== "undefined") pageVisibility();

/** The moment an alert was first rendered in this page, on the browser's own clocks. */
export function visibleStamp(served?: ClockStamp | undefined, nowMs: number = Date.now(),
  perf: Pick<Performance, "now" | "timeOrigin"> = performance, visibility: PageVisibility = pageVisibility()): VisibleStamp {
  return {
    stage: "frontend_visible", utc: new Date(nowMs).toISOString(), utcDomain: "browser-utc",
    monotonic: Math.round(perf.now() * 1000) / 1e6, clockDomain: `browser/${Math.round(perf.timeOrigin)}`,
    visibility,
    ...(served ? { served } : {}),
  };
}

const firstStamps = new Map<string, VisibleStamp>();
const MAX_STAMPS = 1000;      // above the store's 500 alerts; oldest entries go first
/** The first stamp of an alert in this page. A later remount of the same row is not its first appearance. */
export function firstVisibleStamp(alertId: string, served?: ClockStamp): VisibleStamp {
  let s = firstStamps.get(alertId);
  if (!s) {
    s = visibleStamp(served);
    firstStamps.set(alertId, s);
    if (firstStamps.size > MAX_STAMPS) firstStamps.delete(firstStamps.keys().next().value as string);
  }
  return s;
}
