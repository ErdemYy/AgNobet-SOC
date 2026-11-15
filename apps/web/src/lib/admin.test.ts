import { describe, expect, it } from "vitest";

import { buildAuditQuery, parseAuditPage, parseUserList, passwordProblems, validateNewUser } from "./admin";
import { blankToNull, looksLikeCidr, parseSensor, parseSensorList, validateSensorForm } from "./sensors";

describe("password hints (mirror the API policy)", () => {
  it("flags short, long and username-containing passwords", () => {
    expect(passwordProblems("short", "alice")).toEqual(["too_short"]);
    expect(passwordProblems("x".repeat(129), "alice")).toEqual(["too_long"]);
    expect(passwordProblems("my-ALICE-password-1", "alice")).toEqual(["contains_username"]);
    expect(passwordProblems("a-long-enough-pass", "alice")).toEqual([]);
  });
});

describe("validateNewUser", () => {
  const ok = { username: "alice.b", display_name: "Alice B", password: "correct-horse-battery" };

  it("accepts a valid user", () => {
    expect(validateNewUser(ok)).toEqual([]);
  });

  it("normalises the username to lowercase before validating", () => {
    expect(validateNewUser({ ...ok, username: "  Alice.B " })).toEqual([]);
  });

  it.each(["ab", "-alice", "has space", "x".repeat(65), "UPPER_€"])("rejects username %j", (username) => {
    expect(validateNewUser({ ...ok, username })).toContain("username");
  });

  it("requires a display name and a policy-compliant password", () => {
    expect(validateNewUser({ ...ok, display_name: "   " })).toContain("display_name");
    expect(validateNewUser({ ...ok, password: "tooshort" })).toContain("password");
    expect(validateNewUser({ ...ok, password: "alice.b-and-more-text" })).toContain("password");
  });
});

describe("user / audit parsing", () => {
  const user = {
    id: "u1",
    username: "alice",
    display_name: "Alice",
    role: "admin",
    is_active: true,
    created_at: "2026-11-14T10:00:00Z",
    last_login_at: null,
    password_changed_at: "2026-11-14T10:00:00Z",
  };

  it("parses a user list and rejects an invalid role", () => {
    expect(parseUserList({ items: [user] })?.items).toHaveLength(1);
    expect(parseUserList({ items: [{ ...user, role: "root" }] })).toBeNull();
    expect(parseUserList({})).toBeNull();
  });

  it("parses an audit page, keeping scalar details and stringifying nested ones", () => {
    const page = parseAuditPage({
      items: [
        {
          id: "a1",
          occurred_at: "2026-11-14T10:00:00Z",
          actor_type: "user",
          actor_id: "u1",
          action: "auth.login",
          target_type: null,
          target_id: null,
          outcome: "success",
          request_id: "req-1",
          details: { reason: "x", n: 3, ok: true, nested: { a: 1 } },
        },
      ],
      total: 1,
      limit: 25,
      offset: 0,
    });
    expect(page?.items[0]?.details).toEqual({ reason: "x", n: 3, ok: true, nested: '{"a":1}' });
    expect(parseAuditPage({ items: [], total: "1", limit: 25, offset: 0 })).toBeNull();
  });

  it("builds the audit query with only the active filters and clamps paging", () => {
    expect(buildAuditQuery({ action: "", outcome: "", actor_id: "" }, 0)).toBe("limit=25&offset=0");
    const q = new URLSearchParams(buildAuditQuery({ action: "auth", outcome: "failure", actor_id: "u1" }, 50, 500));
    expect(Object.fromEntries(q)).toEqual({ action: "auth", outcome: "failure", actor_id: "u1", limit: "200", offset: "50" });
    expect(new URLSearchParams(buildAuditQuery({ action: "", outcome: "", actor_id: "" }, -5)).get("offset")).toBe("0");
  });
});

describe("sensor form validation", () => {
  const ok = { name: "Edge sensor 1", engine_version: "8.0.8", config_version: "", description: "", hostname: "", network_scope: "" };

  it("accepts a minimal valid form", () => {
    expect(validateSensorForm(ok)).toEqual([]);
  });

  it("validates name, versions, hostname and CIDR", () => {
    expect(validateSensorForm({ ...ok, name: "x" })).toContain("name");
    expect(validateSensorForm({ ...ok, name: " bad" })).not.toContain("name"); // trimmed first
    expect(validateSensorForm({ ...ok, name: "-bad" })).toContain("name");
    expect(validateSensorForm({ ...ok, engine_version: "bad version" })).toContain("engine_version");
    expect(validateSensorForm({ ...ok, hostname: "not a host" })).toContain("hostname");
    expect(validateSensorForm({ ...ok, hostname: "sensor-1.example.org" })).toEqual([]);
    expect(validateSensorForm({ ...ok, network_scope: "10.0.0.0/33" })).toContain("network_scope");
    expect(validateSensorForm({ ...ok, network_scope: "10.20.0.0/16" })).toEqual([]);
    expect(validateSensorForm({ ...ok, description: "x".repeat(501) })).toContain("description");
  });

  it("recognises CIDR notation loosely and blanks to null", () => {
    expect(looksLikeCidr("192.168.1.0/24")).toBe(true);
    expect(looksLikeCidr("fd00::/8")).toBe(true);
    expect(looksLikeCidr("192.168.1.0")).toBe(false);
    expect(looksLikeCidr("300.1.1.0/24")).toBe(false);
    expect(blankToNull("  ")).toBeNull();
    expect(blankToNull(" a ")).toBe("a");
  });
});

describe("sensor parsing", () => {
  const sensor = {
    id: "s1",
    name: "Local Suricata offline",
    kind: "suricata",
    mode: "offline_pcap",
    status: "registered",
    status_reason: "no_data_yet",
    enabled: true,
    analyst_visible: true,
    engine_version: null,
    config_version: null,
    description: null,
    hostname: null,
    network_scope: null,
    registered_at: "2026-11-14T10:00:00Z",
    updated_at: "2026-11-14T10:00:00Z",
    last_activity_at: null,
    last_traffic_at: null,
    observation_count: 0,
  };

  it("parses a sensor and a list", () => {
    expect(parseSensor(sensor)?.status).toBe("registered");
    expect(parseSensorList({ items: [sensor], active_window_minutes: 15 })?.active_window_minutes).toBe(15);
  });

  it("rejects an unknown status / kind and a missing window", () => {
    expect(parseSensor({ ...sensor, status: "connected" })).toBeNull();
    expect(parseSensor({ ...sensor, kind: "snort" })).toBeNull();
    expect(parseSensorList({ items: [sensor] })).toBeNull();
  });
});
