import { describe, expect, it, vi } from "vitest";

import { parseReadyBody, probeBackend } from "./health";

const NOW = () => new Date("2026-11-14T12:00:00Z");

function respond(status: number, body: unknown): typeof fetch {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

const ready = {
  status: "ready",
  checked_at: "2026-11-14T12:00:00Z",
  checks: { database: { status: "up", latency_ms: 2, detail: null }, redis: { status: "up", latency_ms: 1, detail: null } },
};

describe("parseReadyBody", () => {
  it("accepts the API contract", () => {
    expect(parseReadyBody(ready)).toEqual({
      status: "ready",
      checks: { database: { status: "up" }, redis: { status: "up" } },
    });
  });

  it.each([null, "ok", { status: "ok" }, { status: "ready" }, { status: "ready", checks: { database: {} } }])(
    "rejects malformed body %#",
    (body) => {
      expect(parseReadyBody(body)).toBeNull();
    },
  );
});

describe("probeBackend", () => {
  it("reports connected only for a 200 ready response", async () => {
    const h = await probeBackend("http://api.test/", { fetchImpl: respond(200, ready), now: NOW });
    expect(h).toEqual({
      state: "connected",
      checkedAt: "2026-11-14T12:00:00.000Z",
      api: "up",
      database: "up",
      redis: "up",
    });
  });

  it("calls the readiness endpoint without credentials", async () => {
    const fetchImpl = respond(200, ready);
    await probeBackend("http://api.test/", { fetchImpl, now: NOW });
    const [url, init] = vi.mocked(fetchImpl).mock.calls[0]!;
    expect(url).toBe("http://api.test/health/ready");
    expect(init).toMatchObject({ credentials: "omit", cache: "no-store", method: "GET" });
  });

  it("reports degraded when a dependency is down", async () => {
    const body = { ...ready, status: "not_ready", checks: { ...ready.checks, redis: { status: "down" } } };
    const h = await probeBackend("http://api.test", { fetchImpl: respond(503, body), now: NOW });
    expect(h.state).toBe("degraded");
    expect(h.api).toBe("up");
    expect(h.redis).toBe("down");
    expect(h.database).toBe("up");
  });

  it("reports disconnected on network failure", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const h = await probeBackend("http://api.test", { fetchImpl, now: NOW });
    expect(h).toMatchObject({ state: "disconnected", api: "down", database: "unknown", redis: "unknown" });
    expect(h.checkedAt).toBe("2026-11-14T12:00:00.000Z");
  });

  it("does not trust a 200 that is not the API contract", async () => {
    const h = await probeBackend("http://api.test", { fetchImpl: respond(200, { hello: "world" }), now: NOW });
    expect(h.state).toBe("disconnected");
  });

  it("does not trust an unexpected status code", async () => {
    const h = await probeBackend("http://api.test", { fetchImpl: respond(500, ready), now: NOW });
    expect(h.state).toBe("disconnected");
  });

  it("maps unknown component states to unknown", async () => {
    const body = { ...ready, status: "not_ready", checks: { database: { status: "weird" }, redis: { status: "up" } } };
    const h = await probeBackend("http://api.test", { fetchImpl: respond(503, body), now: NOW });
    expect(h.database).toBe("unknown");
  });
});
