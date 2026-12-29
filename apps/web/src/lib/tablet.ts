import type { RequestFn } from "./api";
import { bool, isRec, num, oneOf, str } from "./validate";

/** `PORT` in deploy/professional-live/tablet_link.py. The PC itself is always on loopback, so this address means a paired tablet. */
export const TABLET_PORT = "47643";
export const isTabletAddress = ({ protocol, port }: Pick<Location, "protocol" | "port">): boolean => protocol === "https:" && port === TABLET_PORT;

export const TABLET_STATES = ["none", "opening", "open", "tailscale_missing", "tailscale_off", "port_in_use"] as const;
export type TabletState = (typeof TABLET_STATES)[number];

export interface PairedTablet {
  id: string;
  /** Unix seconds. */
  pairedAt: number;
  lastSeen: number;
  online: boolean;
}

/** The link to the owner's tablets (GET /api/v1/admin/tablet). */
export interface TabletStatus {
  state: TabletState;
  tablets: PairedTablet[];
  /** `digits` are present only in the answer to "add"; later reads show only that a code is waiting. */
  code: { digits: string | null; expiresInSeconds: number } | null;
}

export type TabletAction = "add" | "cancel" | "remove";

function parseTablet(v: unknown): PairedTablet | null {
  if (!isRec(v)) return null;
  const id = str(v.id), pairedAt = num(v.pairedAt), lastSeen = num(v.lastSeen), online = bool(v.online);
  return id === null || pairedAt === null || lastSeen === null || online === null ? null : { id, pairedAt, lastSeen, online };
}

export function parseTabletStatus(v: unknown): TabletStatus | null {
  if (!isRec(v)) return null;
  const state = oneOf(v.state, TABLET_STATES);
  if (!state || !Array.isArray(v.tablets)) return null;
  const tablets = v.tablets.map(parseTablet).filter(t => t !== null);
  if (tablets.length !== v.tablets.length) return null;
  if (v.code === null) return { state, tablets, code: null };
  if (!isRec(v.code)) return null;
  const digits = v.code.digits === null ? null : str(v.code.digits), left = num(v.code.expiresInSeconds);
  if (left === null || (v.code.digits !== null && !/^\d{16}$/.test(digits ?? ""))) return null;
  return { state, tablets, code: { digits, expiresInSeconds: left } };
}

export const getTabletStatus = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/admin/tablet", signal ? { signal, parse: parseTabletStatus } : { parse: parseTabletStatus });

export const tabletAction = (request: RequestFn, action: TabletAction) =>
  request(`/api/v1/admin/tablet/${action}`, { method: "POST", body: {}, parse: parseTabletStatus });
