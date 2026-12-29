import { describe, expect, it } from "vitest";

import { smoothPath } from "./smooth-path";

const numbers = (d: string) => d.slice(1).split("C").flatMap(p => { const v = p.split(",").map(Number); return v.length === 2 ? [v] : [v.slice(0, 2), v.slice(2, 4), v.slice(4)]; });

describe("the smooth line of a chart", () => {
  it("passes through every measurement", () => {
    const points = [[0, 100], [10, 20], [20, 20], [30, 90], [40, 0]] as const, all = numbers(smoothPath(points));
    expect(all.filter((_, i) => i % 3 === 0)).toEqual(points.map(p => [...p]));
  });
  it("never leaves the range of the two measurements it joins", () => {
    const points = [[0, 100], [10, 5], [20, 6], [30, 90], [40, 91], [50, 0]] as const, all = numbers(smoothPath(points));
    for (let i = 1; i < points.length; i++) {
      const low = Math.min(points[i - 1]![1], points[i]![1]), high = Math.max(points[i - 1]![1], points[i]![1]);
      for (const [, y] of all.slice(i * 3 - 2, i * 3)) { expect(y).toBeGreaterThanOrEqual(low - 0.1); expect(y).toBeLessThanOrEqual(high + 0.1); }
    }
  });
  it("draws nothing for nothing", () => { expect(smoothPath([])).toBe(""); });
});
