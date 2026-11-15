import { describe, expect, it } from "vitest";

import { DEFAULT_API_ORIGIN, resolveApiOrigin } from "./api-origin";

describe("resolveApiOrigin (server-only AGNOBET_API_INTERNAL_URL)", () => {
  it("defaults to the loopback API", () => {
    expect(resolveApiOrigin(undefined)).toBe(DEFAULT_API_ORIGIN);
    expect(resolveApiOrigin("  ")).toBe(DEFAULT_API_ORIGIN);
  });

  it("accepts an http(s) origin and normalises it", () => {
    expect(resolveApiOrigin("http://api.internal:9000/")).toBe("http://api.internal:9000");
    expect(resolveApiOrigin("https://api.example.org")).toBe("https://api.example.org");
  });

  it.each(["ftp://x", "javascript:alert(1)", "not a url", "http://user:pw@host", "http://host/path", "http://host?x=1", "http://host/#frag"])(
    "rejects %j (fails fast instead of proxying somewhere unexpected)",
    (value) => {
      expect(() => resolveApiOrigin(value)).toThrow();
    },
  );
});
