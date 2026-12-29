/**
 * Command Center view logic (pure, unit-tested). It only reshapes values that the API returned: ranking, time-range
 * filtering, a deterministic topology layout and a merged timeline. It never fills gaps with invented numbers.
 */
import { alertTitle } from "@/i18n/alert-names";
import { isDemoProfile } from "./data-profile";
import type { Severity, SignalItem } from "./detections";
import type { RecentChange } from "./incidents";
import type { LiveSnapshot, Pair, TimelineItem } from "./live-network";

export const TIME_RANGES = ["1h", "24h", "7d", "all"] as const;
export type TimeRange = (typeof TIME_RANGES)[number];
export const isTimeRange = (v: unknown): v is TimeRange => typeof v === "string" && (TIME_RANGES as readonly string[]).includes(v);

const RANGE_MS: Record<Exclude<TimeRange, "all">, number> = { "1h": 3_600_000, "24h": 86_400_000, "7d": 604_800_000 };

/** Start of the range, or null for "all". */
export function rangeStart(range: TimeRange, now: number): number | null {
  return range === "all" ? null : now - RANGE_MS[range];
}

/** True when the timestamp parses and falls inside the range. Unparseable timestamps are excluded, not guessed. */
export function inRange(iso: string | null | undefined, range: TimeRange, now: number): boolean {
  if (range === "all") return true;
  if (!iso) return false;
  const t = Date.parse(iso);
  return Number.isFinite(t) && t >= (rangeStart(range, now) as number) && t <= now + 60_000;
}

/** `datetime-local` (UTC) value for the signal list's `since` filter. */
export function sinceFilter(range: TimeRange, now: number): string {
  const start = rangeStart(range, now);
  return start === null ? "" : new Date(start).toISOString().slice(0, 16);
}

export const SEVERITY_ORDER: readonly Severity[] = ["critical", "high", "medium", "low", "info"];
export const severityRank = (s: string): number => {
  const i = SEVERITY_ORDER.indexOf(s as Severity);
  return i === -1 ? SEVERITY_ORDER.length : i;
};

/** Priority order: severity, then confidence, then most recent detection. Stable for equal keys. */
export function rankThreats<T extends Pick<SignalItem, "severity" | "confidence" | "detected_at" | "id">>(items: readonly T[]): T[] {
  return [...items].sort((a, b) =>
    severityRank(a.severity) - severityRank(b.severity)
    || b.confidence - a.confidence
    || (Date.parse(b.detected_at) || 0) - (Date.parse(a.detected_at) || 0)
    || a.id.localeCompare(b.id));
}

/** Where the numbers on screen come from. */
export type DataSource = "real_live" | "isolated_lab" | "idle" | "demo" | "historical" | "checking" | "unknown";

/**
 * `historical`: the deployment has no live API (404); `unknown`: it could not be read (error, 401/403/429/5xx).
 * A snapshot always decides by its own mode, which the parser has already cross-checked with the capture source.
 */
export function resolveSource(snapshot: LiveSnapshot | null, failure: "absent" | "error" | null): DataSource {
  // A fixture snapshot mimics the live contract; the DEMO build never calls that live monitoring.
  if (snapshot && isDemoProfile()) return "demo";
  if (snapshot) return snapshot.mode;
  if (failure === "absent") return "historical";
  return "unknown";
}

/** What the API really says about an endpoint: this computer's own address, or an address class. Never a device type. */
export const ENDPOINT_KINDS = ["self", "private", "link_local", "loopback", "internet", "multicast", "unknown"] as const;
export type EndpointKind = (typeof ENDPOINT_KINDS)[number];
export interface TreeNode {
  id: string; kind: EndpointKind; role: "local" | "peer" | null; addressClass: string; packets: number; connections: number;
  /** Live alerts whose source endpoint is this node (from the snapshot's own events). */
  alerts: number;
}
export interface TreeEdge { target: string; packets: number; connections: number; suspicious: boolean }
export interface Tree { hub: TreeNode; leaves: TreeNode[]; edges: TreeEdge[]; omitted: number }

/** "IPv4 peer · 1a2b3c4d" -> its parts. An analyst gets the role only, so the code is null. */
export function endpointParts(tag: string): { code: string | null; role: "local" | "peer" | null; family: string | null } {
  const [head = "", code] = tag.split(" · ");
  return { code: code ?? (/^IPv[46]( (local|peer))?$/.test(head) ? null : head), role: /\blocal\b/.test(head) ? "local" : /\bpeer\b/.test(head) ? "peer" : null,
    family: /^IPv[46]/.exec(head)?.[0] ?? null };
}

export const LOCAL_ROLE = { tr: "bu bilgisayar", en: "this computer" } as const;
/**
 * The one written name of a masked endpoint: its code, plus the role for the monitored computer, e.g. "1a2b3c4d (bu
 * bilgisayar)". Every page uses it, so the same endpoint has the same name everywhere. A real address is returned as is.
 */
export function endpointName(tag: string, locale: string): string {
  if (!/^IPv[46] (local|peer)( · [0-9a-f]+)?$/.test(tag)) return tag;
  const { code, role, family } = endpointParts(tag);
  const own = LOCAL_ROLE[locale === "en" ? "en" : "tr"];
  return code ? (role === "local" ? `${code} (${own})` : code) : role === "local" ? own : `${locale === "en" ? "Other end" : "Karşı uç"} ${family}`;
}

/** Line weight of a link, 1 to 4, by its share of the packets counted on the links shown. */
export const linkLevel = (packets: number, total: number): 1 | 2 | 3 | 4 => {
  const share = total > 0 ? packets / total : 0;
  return share >= 0.5 ? 4 : share >= 0.2 ? 3 : share >= 0.05 ? 2 : 1;
};

/**
 * Hub-and-leaves view of the live endpoint pairs (masked tags only). The hub is the busiest local endpoint (the
 * monitored host sees its own pairs); leaves are the endpoints it talks to, by packet volume. A connection is
 * suspicious only when the snapshot carries a live alert whose source is the endpoint at its far end. An alert of the
 * hub itself marks the hub: the API does not say which of its links the alert belongs to. Endpoints beyond `maxLeaves` are counted, not dropped silently.
 */
export function buildTree(pairs: readonly Pair[], devices: readonly { tag: string; role: "local" | "peer"; addressClass?: string; packets: number }[],
  alertSources: readonly (string | null)[], maxLeaves: number): Tree | null {
  const device = new Map(devices.map(d => [d.tag, d]));
  const alerts = new Map<string, number>();
  for (const a of alertSources) if (a) alerts.set(a, (alerts.get(a) ?? 0) + 1);
  const totals = new Map<string, number>();
  for (const p of pairs) {
    if (p.source === p.destination) continue;
    totals.set(p.source, (totals.get(p.source) ?? 0) + p.packets);
    totals.set(p.destination, (totals.get(p.destination) ?? 0) + p.packets);
  }
  if (!totals.size) return null;
  const ranked = [...totals.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const hubId = (ranked.find(([tag]) => (device.get(tag)?.role ?? endpointParts(tag).role) === "local") ?? ranked[0]!)[0];
  const links = new Map<string, { packets: number; connections: number }>();
  for (const p of pairs) {
    if (p.source === p.destination || (p.source !== hubId && p.destination !== hubId)) continue;
    const other = p.source === hubId ? p.destination : p.source;
    const l = links.get(other) ?? { packets: 0, connections: 0 };
    l.packets += p.packets; l.connections += p.connections; links.set(other, l);
  }
  const node = (tag: string, packets: number, connections: number): TreeNode => {
    const d = device.get(tag);
    const cls = d?.addressClass ?? "unknown";
    const role = d?.role ?? endpointParts(tag).role;
    const kind: EndpointKind = cls === "loopback" || cls === "link_local" || cls === "multicast" ? cls
      : role === "local" ? "self" : cls === "public" ? "internet" : cls === "private" ? "private" : "unknown";
    return { id: tag, kind, role, addressClass: cls, packets, connections, alerts: alerts.get(tag) ?? 0 };
  };
  const ordered = [...links.entries()].sort((a, b) => b[1].packets - a[1].packets || a[0].localeCompare(b[0]));
  const keep = Math.max(0, maxLeaves);
  const leaves = ordered.slice(0, keep).map(([tag, l]) => node(tag, l.packets, l.connections));
  const hubLinks = [...links.values()].reduce((a, l) => a + l.connections, 0);
  return {
    hub: node(hubId, totals.get(hubId) ?? 0, hubLinks),
    leaves,
    edges: leaves.map(l => ({ target: l.id, packets: l.packets, connections: l.connections, suspicious: l.alerts > 0 })),
    // Every other endpoint seen in the pairs, whether or not it talks to the hub.
    omitted: totals.size - 1 - leaves.length,
  };
}

export type TimelineEntry =
  | { kind: "signal"; at: string; signalId: string; title: string; severity: string; source: string }
  | { kind: "incident"; at: string; incidentId: string; title: string; action: string; actor: string }
  | { kind: "live"; at: string; event: TimelineItem["kind"]; source: string | null; detector?: string; severity?: string | null; incidentId?: string | null };

/** Detection signals, incident changes and live session records, newest first, limited to the range. */
export function mergeTimeline(changes: readonly RecentChange[], live: readonly TimelineItem[], range: TimeRange, now: number,
  locale: string, limit = 12, signals: readonly SignalItem[] = []): TimelineEntry[] {
  const out: TimelineEntry[] = [];
  for (const s of signals) {
    if (inRange(s.detected_at, range, now)) out.push({ kind: "signal", at: s.detected_at, signalId: s.id,
      title: alertTitle(locale === "en" ? s.title_en : s.title_tr, locale), severity: s.severity, source: s.src_ip });
  }
  for (const c of changes) {
    if (inRange(c.occurred_at, range, now)) out.push({ kind: "incident", at: c.occurred_at, incidentId: c.incident_id,
      title: alertTitle(locale === "en" ? c.title_en : c.title_tr, locale), action: c.action, actor: c.actor_type });
  }
  for (const l of live) {
    if (inRange(l.at, range, now)) out.push({ kind: "live", at: l.at, event: l.kind, source: l.source ?? null,
      ...(l.detector !== undefined ? { detector: l.detector } : {}),
      ...(l.severity !== undefined ? { severity: l.severity } : {}),
      ...(l.incidentId !== undefined ? { incidentId: l.incidentId } : {}) });
  }
  return out.sort((a, b) => (Date.parse(b.at) || 0) - (Date.parse(a.at) || 0)).slice(0, limit);
}

/** Byte counts in SI units; bits per second from bytes per second. Display only. */
export function formatBytes(v: number, locale: string, unit = "B"): string {
  const units = ["", "k", "M", "G", "T"];
  let i = 0;
  while (v >= 1000 && i < units.length - 1) { v /= 1000; i += 1; }
  return `${v.toLocaleString(locale, { maximumFractionDigits: i ? 1 : 0 })} ${units[i]}${unit}`;
}
export const formatBits = (bytesPerSecond: number, locale: string) => `${formatBytes(bytesPerSecond * 8, locale, "b")}/s`;

/** Axis ticks from 0 to `max` (inclusive), `count` intervals. */
export const axisTicks = (max: number, count = 4): number[] => Array.from({ length: count + 1 }, (_, i) => (max * i) / count);

/** Series as an SVG polyline path in a width×height box (oldest left). Empty for fewer than two points. */
export function seriesPath(values: readonly number[], width: number, height: number, max?: number): string {
  if (values.length < 2) return "";
  const top = Math.max(max ?? Math.max(...values), 1);
  const step = width / (values.length - 1);
  return values.map((v, i) => `${i ? "L" : "M"}${(i * step).toFixed(1)},${(height - (v / top) * height).toFixed(1)}`).join("");
}

/** A rounded upper bound for a chart axis (1, 2, 5 × 10^n). */
export function niceMax(v: number): number {
  if (v <= 0) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  return ([1, 2, 5, 10].find(m => m * p >= v) ?? 10) * p;
}
