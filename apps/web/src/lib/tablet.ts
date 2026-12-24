import type { RequestFn } from "./api";
import { bool, isRec, num, str } from "./validate";

/** `PORT` in deploy/professional-live/tablet_bridge.py. The PC itself is always on loopback, so this address means a paired tablet. */
export const TABLET_PORT = "47643";
export const isTabletAddress = ({ protocol, port }: Pick<Location, "protocol" | "port">): boolean => protocol === "https:" && port === TABLET_PORT;

/** Status of the read-only tablet bridge (GET /api/v1/admin/tablet). */
export interface TabletStatus {
  running: boolean;
  port: number;
  pairedDevices: number;
  address: string | null;
  certificate: string | null;
  stoppedReason: string | null;
  /** `code` is present only in the answer to "new pairing code"; later reads show only the countdown. */
  pairing: { code: string | null; expiresInSeconds: number } | null;
}

export type TabletAction = "start" | "stop" | "pair" | "revoke";

const CERT = /^[0-9A-F]{4}(?:-[0-9A-F]{4}){3}$/;

export function parseTabletStatus(v: unknown): TabletStatus | null {
  if (!isRec(v)) return null;
  const running = bool(v.running);
  const port = num(v.port);
  const paired = num(v.pairedDevices);
  if (running === null || port === null || paired === null) return null;
  const address = v.address === null ? null : str(v.address);
  const certificate = v.certificate === null ? null : str(v.certificate);
  const stoppedReason = v.stoppedReason === null || v.stoppedReason === undefined ? null : str(v.stoppedReason);
  if (running && (!address || !certificate || !CERT.test(certificate))) return null;
  let pairing: TabletStatus["pairing"] = null;
  if (v.pairing !== null && v.pairing !== undefined) {
    if (!isRec(v.pairing)) return null;
    const code = v.pairing.code === null ? null : str(v.pairing.code);
    const left = num(v.pairing.expiresInSeconds);
    if (left === null || (code !== null && !/^\d{8}$/.test(code))) return null;
    pairing = { code, expiresInSeconds: left };
  }
  return { running, port, pairedDevices: paired, address, certificate, stoppedReason, pairing };
}

export const getTabletStatus = (request: RequestFn, signal?: AbortSignal) =>
  request("/api/v1/admin/tablet", signal ? { signal, parse: parseTabletStatus } : { parse: parseTabletStatus });

export const tabletAction = (request: RequestFn, action: TabletAction) =>
  request(`/api/v1/admin/tablet/${action}`, { method: "POST", body: {}, parse: parseTabletStatus });
