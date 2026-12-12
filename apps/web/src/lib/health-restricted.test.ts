import { describe, expect, it, vi } from "vitest";

import { parseReadyBody, probeBackend } from "./health";

const NOW = () => new Date("2026-12-09T12:00:00Z");

function respond(status: number, body: unknown): typeof fetch {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

// The Windows loopback profile's real /health/ready payload (deploy/professional-live/server.py).
const windowsReady = {
  status: "ready",
  mode: "restricted",
  checks: { database: { status: "up", kind: "local_json_store" }, redis: { status: "not_used", kind: "not_used" } },
  restrictions: ["suricata_live_engine_blocked", "zeek_live_engine_blocked", "production_ids_blocked"],
};

describe("restricted readiness", () => {
  it("separates a declared restricted mode from a fault", async () => {
    const h = await probeBackend("http://api.test", { fetchImpl: respond(200, windowsReady), now: NOW });
    expect(h).toEqual({
      state: "restricted",
      checkedAt: "2026-12-09T12:00:00.000Z",
      api: "up",
      database: "up",
      redis: "not_used",
      databaseKind: "local_json_store",
      restrictions: windowsReady.restrictions,
    });
  });

  it("keeps a 503 from the restricted profile a real fault", async () => {
    const body = { ...windowsReady, status: "not_ready", checks: { ...windowsReady.checks, database: { status: "down", kind: "local_json_store" } } };
    const h = await probeBackend("http://api.test", { fetchImpl: respond(503, body), now: NOW });
    expect(h.state).toBe("degraded");
    expect(h.database).toBe("down");
  });

  it("never upgrades a 200 not_ready to restricted", async () => {
    const body = { ...windowsReady, status: "not_ready" };
    const h = await probeBackend("http://api.test", { fetchImpl: respond(200, body), now: NOW });
    expect(h.state).toBe("degraded");
  });

  it("carries Npcap security warnings without turning readiness into a fault", async () => {
    const body = {
      ...windowsReady,
      checks: { ...windowsReady.checks, npcap: { status: "degraded", kind: "npcap_preflight" } },
      warnings: ["npcap_admin_only_disabled", "lab_capture_blocked_by_npcap"],
    };
    const h = await probeBackend("http://api.test", { fetchImpl: respond(200, body), now: NOW });
    expect(h.state).toBe("restricted");
    expect(h.warnings).toEqual(["npcap_admin_only_disabled", "lab_capture_blocked_by_npcap"]);
    const clean = await probeBackend("http://api.test", { fetchImpl: respond(200, windowsReady), now: NOW });
    expect(clean.warnings).toBeUndefined();
  });

  it.each([
    { ...windowsReady, warnings: "npcap" },
    { ...windowsReady, warnings: ["Npcap off!"] },
    { ...windowsReady, warnings: Array.from({ length: 17 }, (_, i) => `w_${i}`) },
    { ...windowsReady, mode: "relaxed" },
    { ...windowsReady, restrictions: "suricata" },
    { ...windowsReady, restrictions: ["<script>"] },
    { ...windowsReady, restrictions: Array.from({ length: 33 }, (_, i) => `r_${i}`) },
  ])("rejects a malformed restricted payload %#", (body) => {
    expect(parseReadyBody(body)).toBeNull();
  });
});
