import { describe, expect, it } from "vitest";

import { isProtectedPath, loginUrl, sanitizeNext } from "./safe-redirect";

describe("sanitizeNext (open-redirect guard)", () => {
  it.each([
    ["/telemetry", "/telemetry"],
    ["/sensors/abc-123", "/sensors/abc-123"],
    ["/admin/audit?action=auth&outcome=failure", "/admin/audit?action=auth&outcome=failure"],
    ["/sensors#top", "/sensors#top"],
  ])("keeps the same-site path %s", (input, expected) => {
    expect(sanitizeNext(input)).toBe(expected);
  });

  it.each([
    ["//evil.com", "protocol-relative"],
    ["//evil.com/path", "protocol-relative with path"],
    ["https://x", "absolute https"],
    ["http://localhost:3000/telemetry", "absolute http"],
    ["/\\evil.com", "slash + backslash"],
    ["\\\\evil.com", "double backslash"],
    ["javascript:alert(1)", "javascript scheme"],
    ["data:text/html,hi", "data scheme"],
    ["/%2F/evil.com", "encoded double slash"],
    ["/%5Cevil.com", "encoded backslash"],
    ["/%0d%0aSet-Cookie:x=1", "encoded CRLF"],
    ["/ok\nSet-Cookie:x=1", "raw newline"],
    ["/with space", "whitespace"],
    ["telemetry", "no leading slash"],
    ["", "empty"],
    ["/%E0%A4%A", "malformed percent-encoding"],
  ])("rejects %s (%s) and falls back", (input) => {
    expect(sanitizeNext(input)).toBe("/command-center");
  });

  it("falls back for null / undefined / overlong input", () => {
    expect(sanitizeNext(null)).toBe("/command-center");
    expect(sanitizeNext(undefined)).toBe("/command-center");
    expect(sanitizeNext(`/${"a".repeat(600)}`)).toBe("/command-center");
  });

  it("uses a caller-supplied fallback", () => {
    expect(sanitizeNext("//evil.com", "/sensors")).toBe("/sensors");
  });
});

describe("loginUrl / isProtectedPath", () => {
  it("encodes the destination and the reason", () => {
    expect(loginUrl("/sensors/a b")).toBe("/login?next=%2Fcommand-center"); // whitespace is rejected -> default
    expect(loginUrl("/admin/users", "expired")).toBe("/login?next=%2Fadmin%2Fusers&reason=expired");
  });

  it("never emits an unsafe next", () => {
    expect(loginUrl("//evil.com")).toBe("/login?next=%2Fcommand-center");
  });

  it("knows which routes need a session", () => {
    expect(isProtectedPath("/telemetry")).toBe(true);
    expect(isProtectedPath("/detections")).toBe(true);
    expect(isProtectedPath("/detectionsx")).toBe(false);
    expect(isProtectedPath("/incidents")).toBe(true);
    expect(isProtectedPath("/incidents/a1111111-1111-4111-8111-111111111111")).toBe(true);
    expect(isProtectedPath("/incidentsx")).toBe(false);
    expect(isProtectedPath("/intelligence")).toBe(true);
    expect(isProtectedPath("/intelligence/indicators/a1111111-1111-4111-8111-111111111111")).toBe(true);
    expect(isProtectedPath("/intelligencex")).toBe(false);
    expect(isProtectedPath("/ml")).toBe(true);
    expect(isProtectedPath("/ml/models/unsw-lgbm-1")).toBe(true);
    expect(isProtectedPath("/mlx")).toBe(false);
    expect(isProtectedPath("/sensors")).toBe(true);
    expect(isProtectedPath("/sensors/123")).toBe(true);
    expect(isProtectedPath("/admin/users")).toBe(true);
    expect(isProtectedPath("/")).toBe(false);
    expect(isProtectedPath("/login")).toBe(false);
    expect(isProtectedPath("/sensorsx")).toBe(false);
  });
});
