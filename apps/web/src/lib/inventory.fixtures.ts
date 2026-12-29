/** Constructed answers of `agnobet.inventory.v1` for tests. No row describes a real device. */
import type { DeviceState } from "./inventory";

const AT = "2026-12-24T10:00:00Z";
export const deviceRow = (id: string, state: DeviceState = "observed_recently", over: object = {}) => ({
  id, roles: [], addresses: [{ tag: `IPv4 local · ${id.slice(-4)}`, version: 4, scope: "private" }], identity: { randomized: null, ambiguity: null, conflict: null },
  evidence: [{ source: "traffic", state, detail: "packets_seen", observedAt: AT, readAt: AT, validUntil: null }], traffic: { packets: 12, bytes: 3400 }, state, lastObservedAt: AT, ...over });
export const section = (items: object[], left = 0, byState: object = {}) => ({ listed: items.length + left, shown: items.length, left, items, byState });
export const NO_INVENTORY = {
  contract: "agnobet.inventory.v1", schemaVersion: 1, state: "idle", restricted: false, observedAt: null, session: null, access: { enabled: false, sources: [], closedBy: null },
  limits: { itemsPerSection: 256, recentSeconds: 60 }, sources: null, connectedClients: { total: null }, thisComputer: null, sections: null };
export const inventoryOf = (devices: object[], over: object = {}) => ({
  ...NO_INVENTORY, state: "ready", observedAt: AT, session: { id: "s-1", source: "live" },
  sources: { traffic: { state: "ok", reason: null, readAt: AT }, windows_neighbors: { state: "off", reason: null }, router_client_list: { state: "off", reason: null } },
  thisComputer: { addresses: [{ tag: "IPv4 local · self", version: 4, scope: "private" }], traffic: { packets: 40, bytes: 9000 } },
  sections: { networkDevices: section(devices), localEndpoints: section([]), internetEndpoints: section([]), otherNetworks: section([]) }, ...over });

export const linkOf = (over: object = {}) => ({ name: "Wi-Fi", medium: "wifi", mediumBasis: "stated", hotspot: null, sharing: false, gateway: true, ipv4: true, ipv6: false, internet: true, watched: true, ...over });
export const environmentOf = (over: object = {}) => ({ state: "ok", reason: null, readAt: AT, links: [linkOf()], vpn: { seen: false, carries: null }, changes: [], ...over });
