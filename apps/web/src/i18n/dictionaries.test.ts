import { describe, expect, it } from "vitest";

import { DEFAULT_LOCALE, isLocale } from "./config";
import { en } from "./dictionaries/en";
import { tr } from "./dictionaries/tr";

function shape(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(shape);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, shape(v)]));
  }
  return typeof value;
}

function strings(value: unknown): string[] {
  if (typeof value === "string") return [value];
  if (value && typeof value === "object") return Object.values(value).flatMap(strings);
  return [];
}

describe("i18n", () => {
  it("defaults to Turkish", () => {
    expect(DEFAULT_LOCALE).toBe("tr");
  });

  it("English mirrors the Turkish dictionary structure exactly", () => {
    expect(shape(en)).toEqual(shape(tr));
  });

  it("has no empty strings", () => {
    for (const s of [...strings(tr), ...strings(en)]) expect(s.trim()).not.toBe("");
  });

  it("validates locales strictly", () => {
    expect(isLocale("tr")).toBe(true);
    expect(isLocale("en")).toBe(true);
    expect(isLocale("de")).toBe(false);
    expect(isLocale("tr; Path=/")).toBe(false);
    expect(isLocale(undefined)).toBe(false);
  });
});
