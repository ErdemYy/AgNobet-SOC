import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { bucketLabel, type SeriesPoint } from "@/lib/live-network";

import { SeriesChart } from "./series-chart";

// B12: chart, table and the API's own records tell the same second the same value.
const T0 = Date.parse("2026-12-22T11:03:00Z");
const api = (offsets: number[]): SeriesPoint[] => offsets.map(o => ({ t: 9000 + o, offset: o, measuredAt: new Date(T0 + o * 1000).toISOString(), packets: 10 + o, bytes: 100 * o }));
const show = (points: SeriesPoint[], seconds: number, through?: number | null) => render(<SeriesChart locale="tr" testId="chart" label="Paket" empty="Veri yok" format={String} value={p => p.packets}
  points={points} now={new Date(T0 + seconds * 1000).toISOString()} through={through} />);

function rows() {
  fireEvent.click(screen.getByRole("button", { name: "Tablo" }));
  const body = within(screen.getByTestId("chart")).getAllByRole("row").slice(1);
  const out = body.map(r => ({ at: r.querySelector("time")!.dateTime, shown: r.querySelector("time")!.textContent, value: r.querySelector(".num")!.textContent }));
  fireEvent.click(screen.getByRole("button", { name: "Grafik" }));
  return out;
}
/** Walks the chart with the arrow keys, newest second first, and reads its tip. */
function tips(n: number) {
  const area = screen.getByRole("img");
  return Array.from({ length: n }, () => { fireEvent.keyDown(area, { key: "ArrowLeft" }); const tip = screen.getByRole("status"); return { value: tip.querySelector("b")!.textContent, shown: tip.querySelector("span")!.textContent }; });
}

describe("the same second everywhere", () => {
  it.each([["without a gap", [0, 1, 2, 3], undefined], ["with a quiet second the server observed", [0, 1, 3], 9004], ["with a second nobody explained", [0, 1, 3], null]] as const)("%s", (_name, offsets, through) => {
    const points = api([...offsets]);
    show(points, 5.5, through);
    const table = rows(), chart = tips(table.length);
    expect(chart).toEqual(table.map(({ value, shown }) => ({ value, shown })));
    for (const p of points) expect(table.find(r => r.at === p.measuredAt)).toMatchObject({ value: String(p.packets), shown: bucketLabel(p, "tr") });
    const filled = table.filter(r => !points.some(p => p.measuredAt === r.at));
    expect(filled.every(r => r.value === "0")).toBe(true);
    expect(filled).toHaveLength(through === 9004 ? 2 : 0);   // only what the server observed becomes a zero
    expect(screen.getByTestId("chart")).toHaveAttribute("data-missing", through === null ? "1" : "0");
  });

  it("starts again with a new session and shows nothing of the old one", () => {
    const { rerender } = show(api([0, 1, 2]), 3.5, 9002);
    const next = [{ t: 9500, offset: 0, measuredAt: new Date(T0 + 500_000).toISOString(), packets: 7, bytes: 1 }];
    rerender(<SeriesChart locale="tr" testId="chart" label="Paket" empty="Veri yok" format={String} value={p => p.packets} points={next} now={new Date(T0 + 501_500).toISOString()} through={9500} />);
    expect(rows()).toEqual([{ at: next[0]!.measuredAt, shown: bucketLabel(next[0]!, "tr"), value: "7" }]);
  });

  it("the second that is still filling is neither zero nor lost", () => {
    show(api([0, 1, 2]), 3.4, 9002);
    expect(rows()).toHaveLength(3);
    expect(screen.getByTestId("chart")).toHaveAttribute("data-missing", "0");
  });
});

describe("two charts of one window", () => {
  function Pair() {
    const [second, setSecond] = useState<number | null>(null);
    const common = { locale: "tr", empty: "Veri yok", format: String, points: api([0, 1, 2]), now: new Date(T0 + 2500).toISOString(), cursor: second, onCursor: setSecond } as const;
    return <><SeriesChart {...common} testId="a" label="Paket" value={p => p.packets} /><SeriesChart {...common} testId="b" label="Bayt" value={p => p.bytes} /></>;
  }

  it("shows the same second in both, and only the one being read speaks", () => {
    render(<Pair />);
    const [a, b] = [screen.getByTestId("a"), screen.getByTestId("b")];
    fireEvent.keyDown(within(a).getByRole("img"), { key: "ArrowLeft" });
    fireEvent.keyDown(within(a).getByRole("img"), { key: "ArrowLeft" });
    const tip = (chart: HTMLElement) => chart.querySelector(".ts-tip")!;
    expect(tip(a).querySelector("b")).toHaveTextContent("11");
    expect(tip(b).querySelector("b")).toHaveTextContent("100");
    expect(tip(a).querySelector("span")!.textContent).toBe(tip(b).querySelector("span")!.textContent);
    expect(screen.getAllByRole("status")).toEqual([tip(a)]);
    fireEvent.keyDown(within(a).getByRole("img"), { key: "Escape" });
    expect(document.querySelector(".ts-tip")).toBeNull();
  });

  it("says that the number in the heading is the latest second, not an average", () => {
    render(<Pair />);
    expect(screen.getByTestId("a").querySelector(".ts-now")).toHaveTextContent("12son saniye");
  });
});
