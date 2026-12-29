import { ignoreBody, type RequestFn } from "./api";
import { calmer } from "./resource-state";
import { sharedPoll } from "./shared-poll";
import { isRec } from "./validate";

/**
 * Client of `agnobet.inventory.v1` (docs/v2/MASTER_07_INVENTORY_API.md): what this computer has seen, never a list of
 * the network. An answer out of contract is rejected as a whole. `null` stays "not known"; it never becomes a zero.
 */
export const INVENTORY = "/api/v1/network/inventory";
export const DEVICE_STATES = ["connected_confirmed", "observed_recently", "cache_only", "historical", "unknown"] as const;
export type DeviceState = (typeof DEVICE_STATES)[number];
export const SOURCE_IDS = ["traffic", "windows_neighbors", "router_client_list"] as const;
export type SourceId = (typeof SOURCE_IDS)[number];
export type OptionalSource = Exclude<SourceId, "traffic">;
export const SECTION_IDS = ["networkDevices", "localEndpoints", "internetEndpoints", "otherNetworks"] as const;
export type SectionId = (typeof SECTION_IDS)[number];
export const ACKNOWLEDGEMENTS = ["ownOrPermittedNetwork", "householdInformed", "readOnlyNoScan"] as const;

export const DEVICE_KINDS = ["phone", "computer", "tablet", "tv", "printer", "router", "smart_home", "other"] as const;
export type DeviceKind = (typeof DEVICE_KINDS)[number];
export const KIND_BASES = ["person", "gateway", "windows_printer", "service", "client_list"] as const;
export type KindBasis = (typeof KIND_BASES)[number];
export const CONFIDENCES = ["certain", "strong", "probable"] as const;
export type Confidence = (typeof CONFIDENCES)[number];
export const MEDIA = ["wifi", "ethernet", "mobile", "bluetooth", "other"] as const;
export type Medium = (typeof MEDIA)[number];
/** One connection of this computer. `medium` is what Windows states; `hotspot` is only likely and names its ground. */
export interface NetworkLink { name: string | null; medium: Medium; hotspot: string | null; sharing: boolean; gateway: boolean; ipv4: boolean; ipv6: boolean; internet: boolean; watched: boolean }
export interface Environment {
  state: "ok" | "waiting" | "unavailable"; readAt: string | null; links: NetworkLink[] | null;
  /** `carries`: whether all internet traffic goes through a VPN, a part, or none was seen. Null: not read. */
  vpn: { carries: "all" | "part" | null } | null; changes: { at: string; what: string }[];
}

export interface Evidence { source: string; state: DeviceState; detail: string; observedAt: string | null; readAt: string; validUntil: string | null }
export interface DeviceRow {
  id: string; roles: string[]; addresses: { tag: string; version: number; scope: string }[];
  identity: { randomized: boolean | null; ambiguity: string | null; conflict: string | null };
  evidence: Evidence[]; /** `sent`: the part of `bytes` that the device sent to this computer. Null when it was not measured. */ traffic: { packets: number; bytes: number; sent: number | null } | null; state: DeviceState; lastObservedAt: string | null;
  /** Its IPv4 address changed during this session; the record is still one device. */
  addressChanged: boolean;
  /** Registered maker of a fixed hardware address; it says nothing sure about the kind of device. */
  maker: string | null; classification: Classification | null;
}
/** What the present evidence says about the kind of a device. A guess stands apart and is never the kind. */
export interface Classification { kind: DeviceKind | null; confidence: Confidence | null; basis: KindBasis[]; conflict: boolean; guess: DeviceKind | null }
export interface Section { listed: number; shown: number; left: number; items: DeviceRow[] | null; byState: Partial<Record<DeviceState, number>> }
export interface SourceHealth { state: string; reason: string | null; readAt: string | null; complete: boolean; listed: number | null }
export interface Inventory {
  state: "idle" | "waiting" | "unavailable" | "ready"; restricted: boolean; observedAt: string | null;
  session: { id: string; source: "live" | "lab_live" } | null;
  access: { enabled: boolean; sources: string[]; closedBy: string | null };
  limits: { itemsPerSection: number; recentSeconds: number };
  sources: Record<SourceId, SourceHealth> | null;
  /** `total` is a number only while a current and complete client list exists. */
  connected: { total: number | null; asOf: string | null };
  /** Devices by hardware address: one that shows up under two addresses counts once. `unclear`: on record, not seen just now. */
  counts: { confirmed: number; present: number; unclear: number; listed: number } | null;
  thisComputer: { addresses: DeviceRow["addresses"]; traffic: DeviceRow["traffic"]; inClientList: boolean } | null;
  sections: Record<SectionId, Section> | null;
  /** After several readings Windows knows nobody but the gateway. Null: too early or not known. */
  onlyGateway: boolean | null;
  environment: Environment | null;
}

const count = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const text = (v: unknown): v is string => typeof v === "string" && v.length > 0;
const when = (v: unknown): v is string => typeof v === "string" && Number.isFinite(Date.parse(v));
const whenOrNull = (v: unknown): v is string | null => v === null || when(v);
const state = (v: unknown): v is DeviceState => (DEVICE_STATES as readonly unknown[]).includes(v);

const parseTraffic = (v: unknown) => v === null ? null : isRec(v) && count(v.packets) && count(v.bytes) && (v.sentBytes === undefined || v.sentBytes === null || (count(v.sentBytes) && v.sentBytes <= v.bytes)) ? { packets: v.packets, bytes: v.bytes, sent: v.sentBytes ?? null } : undefined;
function parseAddresses(v: unknown): DeviceRow["addresses"] | undefined {
  if (!Array.isArray(v)) return undefined;
  const rows = v.map(a => isRec(a) && text(a.tag) && (a.version === 4 || a.version === 6) && text(a.scope) ? { tag: a.tag, version: a.version, scope: a.scope } : null);
  return rows.every(r => r !== null) ? rows : undefined;
}
const oneOf = <T extends string>(v: unknown, all: readonly T[]): v is T => (all as readonly unknown[]).includes(v);
function parseClassification(v: unknown): Classification | null | undefined {
  if (v === undefined || v === null) return null;
  if (!isRec(v) || typeof v.conflict !== "boolean" || !Array.isArray(v.basis) || !v.basis.every(b => oneOf(b, KIND_BASES))) return undefined;
  if ((v.kind !== null && !oneOf(v.kind, DEVICE_KINDS)) || (v.guess !== null && !oneOf(v.guess, DEVICE_KINDS)) || (v.confidence !== null && !oneOf(v.confidence, CONFIDENCES))) return undefined;
  // A kind always comes with its ground and how sure it is.
  if ((v.kind === null) !== (v.confidence === null) || (v.kind !== null && !v.basis.length)) return undefined;
  return { kind: v.kind, confidence: v.confidence, basis: v.basis, conflict: v.conflict, guess: v.guess };
}
function parseEnvironment(v: unknown): Environment | null | undefined {
  if (v === undefined || v === null) return null;
  if (!isRec(v) || !oneOf(v.state, ["ok", "waiting", "unavailable"] as const) || !whenOrNull(v.readAt) || !Array.isArray(v.changes)) return undefined;
  const changes = v.changes.map(c => isRec(c) && when(c.at) && text(c.what) ? { at: c.at, what: c.what } : null);
  const links = v.links === null ? null : Array.isArray(v.links) ? v.links.map(l => isRec(l) && oneOf(l.medium, MEDIA) && (l.hotspot === null || text(l.hotspot)) && [l.sharing, l.gateway, l.ipv4, l.ipv6, l.internet, l.watched].every(b => typeof b === "boolean")
    ? { name: text(l.name) ? l.name : null, medium: l.medium, hotspot: l.hotspot, sharing: l.sharing === true, gateway: l.gateway === true, ipv4: l.ipv4 === true, ipv6: l.ipv6 === true, internet: l.internet === true, watched: l.watched === true } : null) : undefined;
  const vpn = v.vpn === null ? null : isRec(v.vpn) && (v.vpn.carries === null || oneOf(v.vpn.carries, ["all", "part"] as const)) ? { carries: v.vpn.carries } : undefined;
  if (links === undefined || vpn === undefined || !changes.every(c => c !== null) || (links && !links.every(l => l !== null)) || (v.state === "ok") !== (links !== null)) return undefined;
  return { state: v.state, readAt: v.readAt, links: links as NetworkLink[] | null, vpn, changes };
}
function parseRow(v: unknown): DeviceRow | null {
  if (!isRec(v) || !text(v.id) || !Array.isArray(v.roles) || !v.roles.every(text) || !state(v.state) || !whenOrNull(v.lastObservedAt) || !isRec(v.identity) || !Array.isArray(v.evidence)) return null;
  const addresses = parseAddresses(v.addresses), traffic = parseTraffic(v.traffic), { randomized, ambiguity, conflict } = v.identity;
  if (!addresses || traffic === undefined || (randomized !== null && typeof randomized !== "boolean") || (ambiguity !== null && !text(ambiguity)) || (conflict !== null && !text(conflict))) return null;
  const evidence = v.evidence.map(e => isRec(e) && text(e.source) && state(e.state) && text(e.detail) && whenOrNull(e.observedAt) && when(e.readAt) && whenOrNull(e.validUntil)
    ? { source: e.source, state: e.state, detail: e.detail, observedAt: e.observedAt, readAt: e.readAt, validUntil: e.validUntil } : null);
  const classification = parseClassification(v.classification);
  if (!evidence.every(e => e !== null) || classification === undefined) return null;
  return { id: v.id, roles: v.roles, addresses, identity: { randomized, ambiguity, conflict }, evidence, traffic, state: v.state, lastObservedAt: v.lastObservedAt, addressChanged: v.addressChanged === true,
    maker: text(v.maker) ? v.maker : null, classification };
}
function parseSection(v: unknown, restricted: boolean): Section | null {
  if (!isRec(v) || !count(v.listed) || !count(v.shown) || !count(v.left) || !isRec(v.byState)) return null;
  const by = Object.entries(v.byState);
  if (!by.every(([k, n]) => state(k) && count(n))) return null;
  const items = v.items === null ? null : Array.isArray(v.items) ? v.items.map(parseRow) : undefined;
  if (items === undefined || (items === null) !== restricted || (items && (items.length !== v.shown || !items.every(i => i !== null)))) return null;
  return { listed: v.listed, shown: v.shown, left: v.left, items: items as DeviceRow[] | null, byState: Object.fromEntries(by) };
}

export function parseInventory(v: unknown): Inventory | null {
  if (!isRec(v) || v.contract !== "agnobet.inventory.v1" || v.schemaVersion !== 1 || typeof v.restricted !== "boolean" || !whenOrNull(v.observedAt)) return null;
  const { access: a, limits: l, connectedClients: c } = v;
  if (!isRec(a) || typeof a.enabled !== "boolean" || !Array.isArray(a.sources) || !a.sources.every(text) || (a.closedBy !== null && !text(a.closedBy))) return null;
  if (!isRec(l) || !count(l.itemsPerSection) || !count(l.recentSeconds)) return null;
  if (!isRec(c) || (c.total !== null && !count(c.total)) || (c.asOf !== undefined && !whenOrNull(c.asOf))) return null;
  const environment = parseEnvironment(v.environment);
  if (environment === undefined) return null;
  const base = {
    environment, onlyGateway: typeof v.onlyGateway === "boolean" ? v.onlyGateway : null,
    restricted: v.restricted, observedAt: v.observedAt, access: { enabled: a.enabled, sources: a.sources, closedBy: a.closedBy },
    limits: { itemsPerSection: l.itemsPerSection, recentSeconds: l.recentSeconds }, connected: { total: c.total, asOf: c.asOf ?? null },
  };
  if (v.state === "idle" || v.state === "waiting" || v.state === "unavailable") {
    // Without a snapshot there is no list and no number: an empty one would read as "no devices".
    return v.sections === null && c.total === null ? { ...base, state: v.state, session: null, sources: null, counts: null, thisComputer: null, sections: null } : null;
  }
  const { session: s, sources: from, sections: all, thisComputer: own } = v;
  if (v.state !== "ready" || !isRec(s) || !text(s.id) || (s.source !== "live" && s.source !== "lab_live") || !isRec(from) || !isRec(all)) return null;
  const sources = {} as Record<SourceId, SourceHealth>, sections = {} as Record<SectionId, Section>;
  for (const id of SOURCE_IDS) {
    const h = from[id];
    if (!isRec(h) || !text(h.state) || (h.reason !== null && !text(h.reason)) || (h.readAt !== undefined && !whenOrNull(h.readAt))) return null;
    sources[id] = { state: h.state, reason: h.reason, readAt: h.readAt ?? null, complete: h.complete === true, listed: count(h.listed) ? h.listed : null };
  }
  for (const id of SECTION_IDS) {
    const section = parseSection(all[id], v.restricted);
    if (!section) return null;
    sections[id] = section;
  }
  // A total needs its proof: a client list that is current and complete.
  if (c.total !== null && !(sources.router_client_list.state === "ok" && sources.router_client_list.complete)) return null;
  let thisComputer: Inventory["thisComputer"] = null;
  if (own !== null) {
    const addresses = isRec(own) ? parseAddresses(own.addresses) : undefined, traffic = isRec(own) ? parseTraffic(own.traffic) : undefined;
    if (!addresses || traffic === undefined) return null;
    thisComputer = { addresses, traffic, inClientList: isRec(own) && own.inClientList === true };
  }
  const n = v.counts ?? null;
  if (n !== null && (!isRec(n) || !count(n.confirmed) || !count(n.present) || !count(n.unclear) || !count(n.listed) || n.confirmed > n.present || n.present + n.unclear !== n.listed)) return null;
  const counts = n === null ? null : { confirmed: n.confirmed as number, present: n.present as number, unclear: n.unclear as number, listed: n.listed as number };
  return { ...base, state: "ready", session: { id: s.id, source: s.source }, sources, counts, thisComputer, sections };
}

/** The list changes at most every ten seconds; without a session it does not change at all. */
const inventory = sharedPoll<Inventory>((request, signal) => request(INVENTORY, { parse: parseInventory, signal }),
  s => calmer(s?.state === "ready" || s?.state === "waiting" ? 5_000 : 15_000));
export const useInventory = (request: RequestFn, enabled = true) => inventory.usePoll(request, enabled);
export const refreshInventory = inventory.refresh;

export const switchSources = (request: RequestFn, sources: OptionalSource[]) => request(`${INVENTORY}/switch`, { method: "POST", parse: ignoreBody,
  body: sources.length ? { enabled: true, sources, acknowledgements: Object.fromEntries(ACKNOWLEDGEMENTS.map(a => [a, true])) } : { enabled: false } });
export const sendClientList = (request: RequestFn, list: unknown) => request(`${INVENTORY}/client-list`, { method: "POST", parse: ignoreBody, body: list });
/** The server accepts 64 KB and 256 devices; a larger file is refused here with a reason. */
export const LIST_MAX_BYTES = 64 * 1024;

/** Device tags belong to one session and say nothing about the device: the first four signs are enough to tell rows apart. */
export const shortTag = (row: Pick<DeviceRow, "id">) => row.id.replace(/^[a-z]+-/, "").slice(0, 4).toUpperCase();
