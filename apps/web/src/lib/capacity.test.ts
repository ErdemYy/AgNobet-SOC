import { describe, expect, it } from "vitest";
import { capacityShare } from "./capacity";

describe("capacity share", () => {
  it.each([
    [0, 4096, "%0", "0%"], [1, 4096, "<%0,1", "<0.1%"], [4, 4096, "<%0,1", "<0.1%"], [5, 4096, "%0,1", "0.1%"],
    [812, 4096, "%19,8", "19.8%"], [4095, 4096, "%99,9", "99.9%"], [4096, 4096, "%100", "100%"],
  ])("%i of %i", (items, limit, tr, en) => {
    expect(capacityShare(items, limit, "tr")).toBe(tr);
    expect(capacityShare(items, limit, "en")).toBe(en);
  });
  it("gives no share without a usable limit or count", () => {
    for (const [items, limit] of [[1, 0], [1, -5], [-1, 10], [NaN, 10], [1, Infinity]] as const) expect(capacityShare(items, limit, "tr")).toBeNull();
  });
});
