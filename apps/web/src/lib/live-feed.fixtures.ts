import type { LiveSnapshot } from "./live-network";

/** Test data only: a stopped studio as the API reports it. Never imported by the application. */
export const SNAPSHOT_IDLE = {
  contract: "agnobet.live.v1", schemaVersion: 1, generatedAt: "2026-12-20T10:00:00Z", mode: "idle",
  session: { state: "idle", reason: null, captureSource: null, dependency: "ok", packets: 0, bytes: 0, elapsedSeconds: 0,
    limitSeconds: 60, maxPackets: null, selectedAdapter: null, payloadRetention: "none", snaplenBytes: 128, rawPcap: "not_recorded" },
  traffic: { pps: 0, bps: 0, packets: 0, bytes: 0, seriesSeconds: 120, series: [] },
  protocols: [], connections: { active: 0, items: [], restricted: false, evicted: 0 },
  devices: { count: 0, evicted: 0, byClass: {}, local: 0, peer: 0, restricted: false, items: [] },
  pairs: [], events: { items: [], liveDetectors: [], counts: {} }, timeline: [], engines: {},
  authorization: { physicalLive: "BLOCKED", npcap: "PASS", canStart: true, canStop: true, autoStart: false },
  adapters: [], limits: {},
} as unknown as LiveSnapshot;
