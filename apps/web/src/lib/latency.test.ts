import { describe, expect, it } from "vitest";
import { LATENCY_SCHEMA, parseAlertLatency, parseStamp, visibilityTracker, visibleStamp } from "./latency";
import { parseAlert, parseAlertPage } from "./live-ids";

const stamp = (stage: string, over: Record<string, unknown> = {}) => ({
  stage, utc: "2026-12-21T10:00:00.123456Z", utcDomain: "sensor-host-utc", monotonic: 1234.5, clockDomain: "sensor-proc/abc123", ...over,
});
const latency = (over: Record<string, unknown> = {}) => ({
  schema: LATENCY_SCHEMA, packetWindowEndUtc: "2026-12-21T10:00:00+00:00", packetClock: "pcap_header_host_utc",
  decision: stamp("detector_decision"), persisted: stamp("alert_persisted"), ...over,
});

describe("latency stamps (DETECT-02A.2)", () => {
  it("parses well-formed stamps and drops malformed ones", () => {
    expect(parseStamp(stamp("alert_served"))?.clockDomain).toBe("sensor-proc/abc123");
    expect(parseStamp(stamp("x", { utc: "yesterday" }))).toBeUndefined();
    expect(parseStamp(stamp("x", { monotonic: Number.NaN }))).toBeUndefined();
    expect(parseStamp(stamp("x", { clockDomain: "" }))).toBeUndefined();
    expect(parseStamp([])).toBeUndefined();
  });

  it("requires the decision and persist stages in order of meaning", () => {
    expect(parseAlertLatency(latency())?.decision.stage).toBe("detector_decision");
    expect(parseAlertLatency(latency({ decision: stamp("alert_persisted") }))).toBeUndefined();
    expect(parseAlertLatency(latency({ schema: "v0" }))).toBeUndefined();
  });

  it("stamps visibility on the browser's own clocks, never the server's", () => {
    const served = parseStamp(stamp("alert_served"));
    const v = visibleStamp(served, Date.UTC(2026, 11, 21, 10, 0, 1), { now: () => 1500.25, timeOrigin: 1_800_000_000_000.4 });
    expect(v).toMatchObject({ stage: "frontend_visible", utc: "2026-12-21T10:00:01.000Z", utcDomain: "browser-utc",
      monotonic: 1.50025, clockDomain: "browser/1800000000000" });
    expect(v.clockDomain).not.toBe(served?.clockDomain);
    expect(v.served).toEqual(served);
    expect(visibleStamp(undefined, 0, { now: () => 0, timeOrigin: 1 }).served).toBeUndefined();
  });
});

describe("clock source and page visibility (DETECT-02A.3, Ü2)", () => {
  it("keeps the server clock source when present and stays compatible without it", () => {
    expect(parseStamp(stamp("alert_served", { clockSource: "perf_counter" }))?.clockSource).toBe("perf_counter");
    expect(parseStamp(stamp("alert_served"))).not.toHaveProperty("clockSource");
    expect(parseStamp(stamp("alert_served", { clockSource: 7 }))).not.toHaveProperty("clockSource");
  });

  it("records when the page became visible and forgets it once hidden", () => {
    let state: DocumentVisibilityState = "visible";
    let handler: () => void = () => undefined;
    let clock = 5_000;
    const doc = {
      get visibilityState() { return state; },
      addEventListener: (_: string, fn: () => void) => { handler = fn; },
    } as unknown as Pick<Document, "visibilityState" | "addEventListener">;
    const read = visibilityTracker(doc, 1_000, () => clock);
    expect(read()).toEqual({ state: "visible", visibleSinceUtc: new Date(1_000).toISOString() });
    state = "hidden"; handler();
    expect(read()).toEqual({ state: "hidden", visibleSinceUtc: null });
    clock = 9_000; state = "visible"; handler();
    expect(read().visibleSinceUtc).toBe(new Date(9_000).toISOString());
  });

  it("puts the visibility on the visible stamp", () => {
    const v = visibleStamp(undefined, 0, { now: () => 0, timeOrigin: 1 }, { state: "hidden", visibleSinceUtc: null });
    expect(v.visibility).toEqual({ state: "hidden", visibleSinceUtc: null });
  });
});

describe("live IDS parsers keep latency additive", () => {
  const page = { items: [], total: 0 };
  it("adds the served stamp to an alert page and ignores a bad one", () => {
    expect(parseAlertPage({ ...page, timing: stamp("alert_served") })?.timing?.stage).toBe("alert_served");
    const bad = parseAlertPage({ ...page, timing: { stage: 1 } });
    expect(bad).not.toBeNull();
    expect(bad?.timing).toBeUndefined();
    expect(parseAlertPage(page)?.timing).toBeUndefined();
  });

  it("does not change whether an alert parses", () => {
    const raw = parseAlertPage({ items: [], total: 0 });
    expect(raw?.items).toEqual([]);
    expect(parseAlert({})).toBeNull();
  });
});
