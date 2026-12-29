/** Constructed answers of `agnobet.devices.v1` for tests. No record describes a real device. */
import type { DeviceRecord } from "./device-memory";

const AT = "2026-12-24T10:00:00Z";
export const record = (id: string, over: Partial<DeviceRecord> = {}): DeviceRecord => ({
  id: `rec-${id}`, name: "", kind: null, kindBasis: null, kindConfidence: null, known: false, note: "", randomized: false, review: "known_before", firstSeenAt: "2026-12-20T08:00:00Z", lastSeenAt: AT,
  forgottenAfter: "2027-03-24T10:00:00Z", thisNetwork: true, present: true, current: null, ...(over.kindBasis === "person" || over.kindBasis === "gateway" ? { kindConfidence: "certain" as const } : {}), ...over });
export const network = (id: string, over: object = {}) => ({ id: `net-${id}`, name: "", place: null, medium: "wifi", firstSeenAt: "2026-12-20T08:00:00Z", lastSeenAt: AT, devices: 1, current: false, ...over });
export const news = (id: string, over: object = {}) => ({ id: `evt-${id}`, kind: "new_devices", network: "net-a", at: AT, lastAt: AT, count: 1, private: 0, devices: [], seenAt: null, told: true, ...over });
export const memoryOf = (items: DeviceRecord[], over: object = {}) => ({
  contract: "agnobet.devices.v1", schemaVersion: 1, generatedAt: AT, settings: { remember: true, notify: true }, damaged: false,
  policy: { keepDays: 90, keepRandomizedDays: 14, keepDescribedDays: 365, keepEventsDays: 90, maxDevices: 512, maxName: 40, maxNote: 500, acknowledgements: ["householdInformed", "storedOnThisComputer"] },
  network: { known: true, learning: false },
  counts: { remembered: items.length, seenBefore: items.filter(i => !i.present).length, new: items.filter(i => i.review === "new").length }, items, networks: [], events: [], ...over });
export const MEMORY_OFF = memoryOf([], { settings: { remember: false, notify: true }, network: null, counts: null });
