import { describe, expect, it } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";

import { clockWords, fromControl, localStamp, toControl } from "./clock-zone";

describe("the clock of the Windows edition", () => {
  it("shows a UTC filter in the clock of the computer and keeps it in UTC", () => {
    const utc = "2026-12-29T09:16", shown = toControl(utc, true);
    expect(new Date(shown).toISOString()).toBe("2026-12-29T09:16:00.000Z");
    expect(fromControl(shown, true)).toBe(utc);
  });
  it("leaves the server edition in UTC, and an unfinished value alone", () => {
    expect(toControl("2026-12-29T09:16", false)).toBe("2026-12-29T09:16");
    expect(fromControl("2026-12-29T09:16", false)).toBe("2026-12-29T09:16");
    expect(fromControl("", true)).toBe(""); expect(toControl("20", true)).toBe("20");
  });
  it("never names UTC beside a time told in the clock of the computer", () => {
    for (const d of [tr, en]) expect(JSON.stringify(clockWords(d, true))).not.toContain("UTC");
    expect(clockWords(tr, false)).toBe(tr);
  });
  it("writes day, month and year in the Turkish order", () => { expect(localStamp(new Date(2026, 11, 9, 8, 5, 3))).toBe("09.12.2026 08:05:03"); });
});
