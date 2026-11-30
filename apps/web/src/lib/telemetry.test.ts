import { describe, expect, it, vi } from "vitest";

import {
  buildEventsQuery,
  eventFiltersFromQuery,
  eventViewQuery,
  EMPTY_FILTERS,
  failureCode,
  failureState,
  fetchEventDetail,
  fetchEvents,
  fetchTelemetryHealth,
  fetchTelemetrySummary,
  formatEndpoint,
  formatTimestamp,
  hasActiveFilters,
  parseEvent,
  parseEventDetail,
  parseEventsPage,
  parseHealth,
  parseRun,
  parseSummary,
  truncateHash,
} from "./telemetry";
import { utcInputToIso, validUtcRange } from "./utc-range";
import { DETAIL_ALERT, EVENT_ALERT, EVENT_FLOW, HEALTH, RUN, SUMMARY } from "./telemetry.fixtures";

function respond(status: number, body: unknown): typeof fetch {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

describe("parseHealth", () => {
  it("accepts the API contract", () => {
    expect(parseHealth(HEALTH)).toEqual(HEALTH);
  });

  it("allows null counters when the stream is unreachable", () => {
    const body = {
      ...HEALTH,
      state: "disconnected",
      stream: { reachable: false, length: null, lag: null, pending: null, consumers: null, dead_letter_length: null },
      total_events: null,
      last_persisted_at: null,
    };
    expect(parseHealth(body)?.stream.length).toBeNull();
  });

  it.each([null, "ok", {}, { ...HEALTH, stream: null }, { ...HEALTH, stream: { reachable: "yes" } }, { ...HEALTH, state: 3 }])(
    "rejects malformed body %#",
    (body) => {
      expect(parseHealth(body)).toBeNull();
    },
  );
});

describe("parseRun / parseSummary", () => {
  it("accepts a real run payload", () => {
    expect(parseRun(RUN)).toEqual(RUN);
  });

  it("rejects runs with wrong field types", () => {
    expect(parseRun({ ...RUN, packet_count: "36" })).toBeNull();
    expect(parseRun({ ...RUN, id: undefined })).toBeNull();
  });

  it("accepts a summary with and without a last run", () => {
    expect(parseSummary(SUMMARY)).toEqual(SUMMARY);
    expect(parseSummary({ ...SUMMARY, last_run: null })?.last_run).toBeNull();
  });

  it("rejects a summary with bad counts or a malformed last run", () => {
    expect(parseSummary({ ...SUMMARY, by_engine: { suricata: "13" } })).toBeNull();
    expect(parseSummary({ ...SUMMARY, by_kind: { flow: -1 } })).toBeNull();
    expect(parseSummary({ ...SUMMARY, by_app_protocol: null })).toBeNull();
    expect(parseSummary({ ...SUMMARY, last_run: { id: "x" } })).toBeNull();
    expect(parseSummary({ ...SUMMARY, total_events: null })).toBeNull();
  });
});

describe("events parsing", () => {
  it("accepts event items and pages", () => {
    expect(parseEvent(EVENT_FLOW)).toEqual(EVENT_FLOW);
    const page = parseEventsPage({ items: [EVENT_FLOW, EVENT_ALERT], next_cursor: "abc", limit: 2 });
    expect(page?.items).toHaveLength(2);
    expect(page?.next_cursor).toBe("abc");
  });

  it("normalises a missing / empty cursor to null", () => {
    expect(parseEventsPage({ items: [], limit: 50 })?.next_cursor).toBeNull();
    expect(parseEventsPage({ items: [], next_cursor: "", limit: 50 })?.next_cursor).toBeNull();
  });

  it("rejects a page if any item is malformed", () => {
    expect(parseEventsPage({ items: [EVENT_FLOW, { id: "x" }], next_cursor: null, limit: 2 })).toBeNull();
    expect(parseEventsPage({ items: "nope", next_cursor: null, limit: 2 })).toBeNull();
    expect(parseEventsPage({ items: [], next_cursor: 5, limit: 2 })).toBeNull();
    expect(parseEvent({ ...EVENT_FLOW, is_synthetic: "true" })).toBeNull();
  });

  it("accepts event detail and stringifies non-scalar attributes", () => {
    expect(parseEventDetail(DETAIL_ALERT)).toEqual(DETAIL_ALERT);
    const nested = parseEventDetail({ ...DETAIL_ALERT, attributes: { a: { b: 1 }, c: null, d: true } });
    expect(nested?.attributes).toEqual({ a: '{"b":1}', c: null, d: true });
  });

  it("rejects detail without source or provenance", () => {
    expect(parseEventDetail({ ...DETAIL_ALERT, source: undefined })).toBeNull();
    expect(parseEventDetail({ ...DETAIL_ALERT, provenance: "x" })).toBeNull();
    expect(parseEventDetail({ ...DETAIL_ALERT, attributes: [] })).toBeNull();
  });
});

describe("filters and query builder", () => {
  it("converts datetime-local values to UTC ISO", () => {
    expect(utcInputToIso("2026-01-15T10:00")).toBe("2026-01-15T10:00:00.000Z");
    expect(utcInputToIso("2026-01-15T10:00:30.123")).toBe("2026-01-15T10:00:30.123Z");
  });

  it.each(["", "garbage", "2026-13-45T99:99", "2026-02-29T09:00", "2026-01-15T24:00", "2026-01-15"])("rejects %j", (v) => {
    expect(utcInputToIso(v)).toBeNull();
  });

  it("omits empty filters and always sends a limit", () => {
    expect(buildEventsQuery(EMPTY_FILTERS)).toBe("limit=50");
    expect(hasActiveFilters(EMPTY_FILTERS)).toBe(false);
  });

  it("maps filters to API parameter names", () => {
    const q = new URLSearchParams(
      buildEventsQuery({ engine: "suricata", kind: "ids_alert", protocol: "http", since: "2026-01-15T10:00:00.000Z", until: "" }),
    );
    expect(q.get("engine")).toBe("suricata");
    expect(q.get("kind")).toBe("ids_alert");
    expect(q.get("app_protocol")).toBe("http");
    expect(q.get("since")).toBe("2026-01-15T10:00:00.000Z");
    expect(q.has("until")).toBe(false);
    expect(hasActiveFilters({ ...EMPTY_FILTERS, kind: "dns" })).toBe(true);
  });

  it.each(["nonsense", "2026-11-01T01:30", "2026-11-01T08:00Z"])("blocks invalid or reversed ranges before fetching (%s)", async (since) => {
    const fetchImpl = vi.fn<typeof fetch>();
    const result = await fetchEvents("", { ...EMPTY_FILTERS, since, until: "2026-11-01T06:30Z" }, {}, { fetchImpl });
    expect(result).toEqual({ ok: false, failure: { kind: "api", status: 422, code: "invalid_time_range" } });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("keeps both occurrences of a DST fold distinct in a shared URL", () => {
    const parsed = eventFiltersFromQuery(new URLSearchParams({
      since: "2026-11-01T01:30-04:00", until: "2026-11-01T01:30-05:00",
    }));
    expect(parsed.since).toBe("2026-11-01T05:30:00.000Z");
    expect(parsed.until).toBe("2026-11-01T06:30:00.000Z");
    expect(eventFiltersFromQuery(new URLSearchParams(eventViewQuery(parsed, null)))).toEqual(parsed);
    expect(validUtcRange({ since: parsed.since, until: parsed.since })).toBe(true);
  });

  it("clamps limit to 1..200 and URL-encodes opaque cursors", () => {
    expect(new URLSearchParams(buildEventsQuery(EMPTY_FILTERS, { limit: 999 })).get("limit")).toBe("200");
    expect(new URLSearchParams(buildEventsQuery(EMPTY_FILTERS, { limit: 0 })).get("limit")).toBe("1");
    const cursor = "MjAyNi0wMS0xNVQ+/xx==";
    const qs = buildEventsQuery(EMPTY_FILTERS, { cursor });
    expect(qs).toContain("cursor=MjAyNi0wMS0xNVQ%2B%2Fxx%3D%3D");
    expect(new URLSearchParams(qs).get("cursor")).toBe(cursor);
    expect(new URLSearchParams(buildEventsQuery(EMPTY_FILTERS, { cursor: null })).has("cursor")).toBe(false);
  });
});

describe("request client", () => {
  it("reports a query timeout separately from a connection failure", async () => {
    const fetchImpl = vi.fn<typeof fetch>((_url, init) => new Promise((_, reject) => {
      const signal = init?.signal;
      signal?.addEventListener("abort", () => reject(signal.reason), { once: true });
    }));
    const result = await fetchEvents("", EMPTY_FILTERS, {}, { fetchImpl, timeoutMs: 5 });
    expect(result).toEqual({ ok: false, failure: { kind: "timeout" } });
  });

  it("returns parsed data and calls the same-origin telemetry prefix with safe fetch options", async () => {
    const fetchImpl = respond(200, HEALTH);
    const result = await fetchTelemetryHealth("", { fetchImpl });
    expect(result).toEqual({ ok: true, data: HEALTH });
    const [url, init] = vi.mocked(fetchImpl).mock.calls[0]!;
    expect(url).toBe("/api/v1/telemetry/health");
    expect(init).toMatchObject({ method: "GET", cache: "no-store", credentials: "same-origin" });
  });

  it("passes the cursor through to /events", async () => {
    const fetchImpl = respond(200, { items: [EVENT_FLOW], next_cursor: null, limit: 50 });
    const result = await fetchEvents("http://api.test", EMPTY_FILTERS, { cursor: "c1" }, { fetchImpl });
    expect(result.ok).toBe(true);
    expect(vi.mocked(fetchImpl).mock.calls[0]![0]).toBe("http://api.test/api/v1/telemetry/events?limit=50&cursor=c1");
  });

  it("encodes the event id in the detail path", async () => {
    const fetchImpl = respond(200, DETAIL_ALERT);
    await fetchEventDetail("http://api.test", "a/b c", { fetchImpl });
    expect(vi.mocked(fetchImpl).mock.calls[0]![0]).toBe("http://api.test/api/v1/telemetry/events/a%2Fb%20c");
  });

  it.each([
    [403, "local_access_only"],
    [503, "telemetry_disabled"],
    [422, "invalid_cursor"],
    [404, "not_found"],
  ])("maps HTTP %i to an api failure carrying the code", async (status, code) => {
    const result = await fetchTelemetrySummary("http://api.test", { fetchImpl: respond(status, { error: code }) });
    expect(result).toEqual({ ok: false, failure: { kind: "api", status, code } });
    if (!result.ok) {
      expect(failureState(result.failure)).toBe("error");
      expect(failureCode(result.failure)).toBe(code);
    }
  });

  it("falls back to http_<status> when the error body is not the API envelope", async () => {
    const fetchImpl = vi.fn(async () => new Response("<html>bad gateway</html>", { status: 502 }));
    const result = await fetchTelemetrySummary("http://api.test", { fetchImpl });
    expect(result).toEqual({ ok: false, failure: { kind: "api", status: 502, code: "http_502" } });
  });

  it("maps a network failure to the disconnected state", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const result = await fetchTelemetryHealth("http://api.test", { fetchImpl });
    expect(result).toEqual({ ok: false, failure: { kind: "network" } });
    if (!result.ok) {
      expect(failureState(result.failure)).toBe("disconnected");
      expect(failureCode(result.failure)).toBe("network_error");
    }
  });

  it("reports malformed 200 payloads instead of trusting them", async () => {
    const result = await fetchTelemetryHealth("http://api.test", { fetchImpl: respond(200, { state: "connected" }) });
    expect(result).toEqual({ ok: false, failure: { kind: "malformed" } });
    if (!result.ok) {
      expect(failureState(result.failure)).toBe("error");
      expect(failureCode(result.failure)).toBe("malformed_response");
    }
  });

  it("reports a non-JSON 200 as malformed", async () => {
    const fetchImpl = vi.fn(async () => new Response("not json", { status: 200 }));
    const result = await fetchTelemetrySummary("http://api.test", { fetchImpl });
    expect(result).toEqual({ ok: false, failure: { kind: "malformed" } });
  });
});

describe("formatting helpers", () => {
  it("formats timestamps deterministically in UTC", () => {
    expect(formatTimestamp("2026-01-15T10:00:00.068001Z")).toBe("2026-01-15 10:00:00.068 UTC");
    expect(formatTimestamp(null)).toBeNull();
    expect(formatTimestamp("not a date")).toBe("not a date");
  });

  it("truncates hashes but keeps short values intact", () => {
    expect(truncateHash(RUN.pcap_sha256!)).toBe("4ee8ebddc4…6cf88c");
    expect(truncateHash("abc")).toBe("abc");
  });

  it("formats endpoints, bracketing IPv6", () => {
    expect(formatEndpoint("10.0.0.1", 80)).toBe("10.0.0.1:80");
    expect(formatEndpoint("10.0.0.1", null)).toBe("10.0.0.1");
    expect(formatEndpoint("fe80::1", 443)).toBe("[fe80::1]:443");
  });
});
