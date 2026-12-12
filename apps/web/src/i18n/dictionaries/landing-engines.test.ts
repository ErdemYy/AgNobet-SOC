import { describe, expect, it } from "vitest";
import { landingEn } from "./landing-en";
import { landingTr } from "./landing-tr";

// Phase 4J-R: the verified engine today is Zeek 9.0.2; 9.0.1 appears only as the engine of the archived recorded runs.
describe("Landing engine versions", () => {
  it.each([["tr", landingTr], ["en", landingEn]] as const)("names the verified Zeek 9.0.2 and keeps 9.0.1 historical (%s)", (_locale, dict) => {
    const text = JSON.stringify(dict);
    expect(text).toContain("Suricata 8.0.8 · Zeek 9.0.2");
    expect(text).not.toContain("Zeek 9.0.1\"");
    for (const match of text.matchAll(/[^."]*Zeek 9\.0\.1[^."]*/g)) expect(match[0]).toMatch(/kayıtlı|recorded/i);
  });
});
