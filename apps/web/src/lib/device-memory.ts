import { ignoreBody, type RequestFn } from "./api";
import { CONFIDENCES, DEVICE_KINDS, KIND_BASES, MEDIA, type Confidence, type DeviceKind, type DeviceRow, type KindBasis, type Medium } from "./inventory";
import { sharedPoll } from "./shared-poll";
import { isRec } from "./validate";

/**
 * Client of `agnobet.devices.v1` (docs/v2/MASTER_12_DEVICE_INVENTORY.md): what an administrator lets AğNöbet remember
 * about the devices of a network. It is off until the person turns it on. A record says that something was seen before,
 * never that it is safe. An answer out of contract is rejected as a whole.
 */
export const DEVICES = "/api/v1/network/devices";
export { DEVICE_KINDS, type DeviceKind };
export const PLACES = ["home", "work", "hotspot", "public"] as const;
export type Place = (typeof PLACES)[number];
export const MEMORY_ACKNOWLEDGEMENTS = ["householdInformed", "storedOnThisComputer"] as const;
export const REVIEWS = ["new", "reviewed", "known_before"] as const;

export interface DeviceRecord {
  id: string; name: string; kind: DeviceKind | null; kindBasis: KindBasis | null; kindConfidence: Confidence | null; known: boolean; note: string; randomized: boolean;
  review: (typeof REVIEWS)[number]; firstSeenAt: string | null; lastSeenAt: string | null; forgottenAfter: string;
  /** Null while nothing is monitored: nobody can then say which network this is. */
  thisNetwork: boolean | null; present: boolean | null;
  /** The row of the running session that this record belongs to. */
  current: string | null;
}
/** A network on record. Its name is what the person wrote; the name in Windows is never read. */
export interface KnownNetwork { id: string; name: string; place: Place | null; medium: Medium | null; firstSeenAt: string | null; lastSeenAt: string | null; devices: number; current: boolean }
/** What was told, or would have been told, about a network. `devices` leaves out records that were deleted since. */
export interface MemoryEvent { id: string; kind: "new_devices" | "network_first"; network: string; at: string; count: number; private: number; devices: string[]; seenAt: string | null; told: boolean }
export interface DeviceMemory {
  settings: { remember: boolean; notify: boolean }; damaged: boolean;
  policy: { keepDays: number; keepRandomizedDays: number; keepDescribedDays: number; keepEventsDays: number; maxDevices: number; maxName: number; maxNote: number };
  network: { known: boolean; learning: boolean } | null;
  counts: { remembered: number; seenBefore: number; new: number } | null;
  items: DeviceRecord[]; networks: KnownNetwork[]; events: MemoryEvent[];
}

const count = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const when = (v: unknown): v is string => typeof v === "string" && Number.isFinite(Date.parse(v));
const whenOrNull = (v: unknown): v is string | null => v === null || when(v);
const boolOrNull = (v: unknown): v is boolean | null => v === null || typeof v === "boolean";
const among = <T extends string>(v: unknown, all: readonly T[]): v is T => (all as readonly unknown[]).includes(v);

function parseRecord(v: unknown): DeviceRecord | null {
  if (!isRec(v) || typeof v.id !== "string" || !v.id || typeof v.name !== "string" || typeof v.note !== "string" || typeof v.known !== "boolean" || typeof v.randomized !== "boolean") return null;
  if ((v.kind !== null && !among(v.kind, DEVICE_KINDS)) || (v.kindBasis !== null && !among(v.kindBasis, KIND_BASES)) || !among(v.review, REVIEWS)) return null;
  // A kind without somebody or something that says so would be a guess.
  if ((v.kind === null) !== (v.kindBasis === null) || (v.kindBasis === null ? v.kindConfidence !== null : !among(v.kindConfidence, CONFIDENCES))) return null;
  if (!whenOrNull(v.firstSeenAt) || !whenOrNull(v.lastSeenAt) || !when(v.forgottenAfter) || !boolOrNull(v.thisNetwork) || !boolOrNull(v.present) || (v.current !== null && typeof v.current !== "string")) return null;
  return { id: v.id, name: v.name, kind: v.kind, kindBasis: v.kindBasis, kindConfidence: v.kindConfidence as Confidence | null, known: v.known, note: v.note, randomized: v.randomized, review: v.review,
    firstSeenAt: v.firstSeenAt, lastSeenAt: v.lastSeenAt, forgottenAfter: v.forgottenAfter, thisNetwork: v.thisNetwork, present: v.present, current: v.current };
}

const parseNetwork = (v: unknown): KnownNetwork | null => isRec(v) && typeof v.id === "string" && typeof v.name === "string" && (v.place === null || among(v.place, PLACES)) && (v.medium === null || among(v.medium, MEDIA))
  && whenOrNull(v.firstSeenAt) && whenOrNull(v.lastSeenAt) && count(v.devices) && typeof v.current === "boolean"
  ? { id: v.id, name: v.name, place: v.place, medium: v.medium, firstSeenAt: v.firstSeenAt, lastSeenAt: v.lastSeenAt, devices: v.devices, current: v.current } : null;
const parseEvent = (v: unknown): MemoryEvent | null => isRec(v) && typeof v.id === "string" && among(v.kind, ["new_devices", "network_first"] as const) && typeof v.network === "string" && when(v.at) && count(v.count) && count(v.private)
  && Array.isArray(v.devices) && v.devices.every(d => typeof d === "string") && whenOrNull(v.seenAt) && typeof v.told === "boolean"
  ? { id: v.id, kind: v.kind, network: v.network, at: v.at, count: v.count, private: v.private, devices: v.devices, seenAt: v.seenAt, told: v.told } : null;

export function parseMemory(v: unknown): DeviceMemory | null {
  if (!isRec(v) || v.contract !== "agnobet.devices.v1" || v.schemaVersion !== 1 || typeof v.damaged !== "boolean" || !Array.isArray(v.items) || !Array.isArray(v.networks) || !Array.isArray(v.events)) return null;
  const { settings: s, policy: p, network: n, counts: c } = v;
  if (!isRec(s) || typeof s.remember !== "boolean" || typeof s.notify !== "boolean" || !isRec(p)) return null;
  const { keepDays, keepRandomizedDays, keepDescribedDays, keepEventsDays, maxDevices, maxName, maxNote } = p;
  if (!count(keepDays) || !count(keepRandomizedDays) || !count(keepDescribedDays) || !count(keepEventsDays) || !count(maxDevices) || !count(maxName) || !count(maxNote)) return null;
  if (n !== null && (!isRec(n) || typeof n.known !== "boolean" || typeof n.learning !== "boolean")) return null;
  if (c !== null && (!isRec(c) || !count(c.remembered) || !count(c.seenBefore) || !count(c.new))) return null;
  const items = v.items.map(parseRecord);
  const networks = v.networks.map(parseNetwork), events = v.events.map(parseEvent);
  if (!items.every(i => i !== null) || !networks.every(i => i !== null) || !events.every(i => i !== null)) return null;
  return {
    settings: { remember: s.remember, notify: s.notify }, damaged: v.damaged,
    policy: { keepDays, keepRandomizedDays, keepDescribedDays, keepEventsDays, maxDevices, maxName, maxNote },
    network: n === null ? null : { known: n.known as boolean, learning: n.learning as boolean },
    counts: c === null ? null : { remembered: c.remembered as number, seenBefore: c.seenBefore as number, new: c.new as number }, items, networks, events,
  };
}

/** The shell reads this on every page, so it asks seldom; while nothing is remembered there is hardly anything to ask. */
const memory = sharedPoll<DeviceMemory>((request, signal) => request(DEVICES, { parse: parseMemory, signal }), m => (m?.settings.remember ? 10_000 : 60_000));
export const useDeviceMemory = (request: RequestFn, enabled: boolean) => memory.usePoll(request, enabled);
export const refreshMemory = memory.refresh;

const post = (request: RequestFn, path: string, body: object) => request(`${DEVICES}/${path}`, { method: "POST", parse: ignoreBody, body });
export const setMemory = (request: RequestFn, remember: boolean, notify: boolean, starts: boolean) => post(request, "settings",
  { remember, notify, ...(starts ? { acknowledgements: Object.fromEntries(MEMORY_ACKNOWLEDGEMENTS.map(a => [a, true])) } : {}) });
export type Description = Pick<DeviceRecord, "name" | "kind" | "known" | "note">;
export const describeDevice = (request: RequestFn, id: string, change: Partial<Description>) => post(request, "describe", { id, ...change });
export const reviewDevices = (request: RequestFn, ids: string[]) => post(request, "review", { ids });
export const describeNetwork = (request: RequestFn, id: string, change: { name?: string; place?: Place | null }) => post(request, "network", { id, ...change });
export const forgetNetwork = (request: RequestFn, network: string) => post(request, "forget", { network });
export const forgetDevice = (request: RequestFn, id: string | null) => post(request, "forget", id === null ? { all: true } : { id });

/** The record behind a row of the running session. */
export const recordOf = (m: DeviceMemory | null, row: Pick<DeviceRow, "id">) => m?.items.find(i => i.current === row.id) ?? null;
/** Whether the person has written anything about it. */
export const isDescribed = (r: DeviceRecord) => !!(r.name || r.note || r.known || r.kindBasis === "person");
/** New devices of the network that is being watched. Whoever turned the notice off is not told about them. */
export const newDevices = (m: DeviceMemory | null): DeviceRecord[] => (m?.settings.remember && m.settings.notify ? m.items.filter(i => i.review === "new" && i.thisNetwork) : []);

/**
 * How well a row can be told from other devices. `hardware`: a fixed hardware address stands behind it. `changing`: the
 * device picks its hardware address itself and can come back under another. `unclear`: the sources contradict each other.
 * `address`: only an IP address is known, which can pass to another device.
 */
export type Reliability = "hardware" | "changing" | "unclear" | "address";
export const reliabilityOf = (row: DeviceRow): Reliability =>
  row.identity.ambiguity !== null || row.identity.conflict !== null || row.state === "unknown" ? "unclear"
    : row.identity.randomized === true ? "changing"
    : row.evidence.some(e => e.source === "windows_neighbors" || e.source === "router_client_list") && row.identity.randomized === false ? "hardware" : "address";
