import { afterEach, describe, expect, it, vi } from "vitest";

import { resolveSource } from "./command-center";
import { assertProfileOrigin, isDemoProfile } from "./data-profile";
import type { LiveSnapshot } from "./live-network";

afterEach(() => vi.unstubAllEnvs());

describe("data profile separation", () => {
  it("lets a DEMO build talk only to the loopback fixture proxy", () => {
    expect(() => assertProfileOrigin("fixture", "http://127.0.0.1:47633")).not.toThrow();
    for (const origin of ["http://127.0.0.1:47632", "http://api:8000", "http://192.0.2.10:47633", "https://api.example.org"]) {
      expect(() => assertProfileOrigin("fixture", origin)).toThrow(/fixture/);
    }
  });

  it("keeps the fixture proxy out of every unlabelled build", () => {
    expect(() => assertProfileOrigin(undefined, "http://127.0.0.1:47633")).toThrow(/fixture proxy/);
    expect(() => assertProfileOrigin("", "http://127.0.0.1:47632")).not.toThrow();
    expect(() => assertProfileOrigin(undefined, "http://api:8000")).not.toThrow();
  });

  it("never resolves a fixture snapshot to live monitoring", () => {
    const snapshot = { collection: "live", mode: "real_live" } as unknown as LiveSnapshot;
    expect(isDemoProfile()).toBe(false);
    expect(resolveSource(snapshot, null)).not.toBe("demo");
    vi.stubEnv("NEXT_PUBLIC_AGNOBET_DATA_PROFILE", "fixture");
    expect(resolveSource(snapshot, null)).toBe("demo");
    expect(resolveSource(null, "absent")).toBe("historical");
  });
});
