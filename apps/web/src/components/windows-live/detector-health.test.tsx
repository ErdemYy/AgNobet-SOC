import { render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SessionProvider } from "@/components/auth/session-provider";
import { detectorHealth, detectorState, type DetectorHealth as Row, type IdsStatus } from "@/lib/live-ids";
import { json, makeSession, renderWithSession, stubFetch } from "@/test-utils";
import { DetectorHealth, DetectorSummary } from "./detector-health";

const AT = "2026-12-22T10:00:10Z";
const raw = (over: Record<string, unknown> = {}) => ({
  capacityEvents: 0, losses: {}, detailLimits: {}, stateItems: 12, windows: 4, degradedWindows: 0, signals: 0, degradedSignals: 0,
  withheld: {}, degradedReasons: {}, warmup: null, lastWindowAt: AT, lastReliableWindowAt: AT, ...over,
});
const block = (items: Record<string, unknown>) => ({ schema: "agnobet-detector-capacity-v1", items });
const one = (over: Record<string, unknown>) => detectorHealth(block({ portscan_behavior: raw(over) }))![0]!;
const status = (detectors: Row[] | null, over: Record<string, unknown> = {}) => ({ liveCapture: { state: "running",
  pipeline: { source: "lab_live", stateItems: 24, stateBudget: 120000, detectors, ...over } } }) as unknown as IdsStatus;
const show = (s: IdsStatus | null, failed = false, locale: "tr" | "en" = "tr") =>
  renderWithSession(<DetectorHealth status={s} failed={failed} locale={locale} />, "analyst");
const cell = (row: HTMLElement, name: string) => row.querySelector<HTMLElement>(`[data-cell=${name}]`)!;

describe("detector health parser", () => {
  it("accepts an older API without the new fields and never fills them in", () => {
    const old: Record<string, unknown> = raw({ degradedWindows: 2 });
    for (const field of ["degradedReasons", "warmup", "lastWindowAt", "lastReliableWindowAt"]) delete old[field];
    const row = detectorHealth(block({ dns_anomaly: old }))![0]!;
    expect([row.degradedReasons, row.warmup, row.lastWindowAt, row.lastReliableWindowAt]).toEqual([undefined, undefined, undefined, undefined]);
    expect(detectorState(row)).toBe("limited");
  });

  it("reads a missing, unknown or damaged block as unknown, never as a partial list", () => {
    for (const bad of [undefined, null, {}, { ...block({}), schema: "v9" }, block({ a: raw(), b: raw({ capacityEvents: -1 }) }),
      block({ a: raw({ losses: { x: "1" } }) }), block({ a: raw({ stateItems: "3" }) })]) expect(detectorHealth(bad)).toBeNull();
  });

  it("adds candidates withheld inside the detector to the degraded ones", () => {
    expect(one({ degradedSignals: 2, withheld: { window_quality: 3 } }).abstained).toBe(5);
  });

  it("orders the states by seriousness", () => {
    const warm = (n: number) => ({ requiredSeconds: 30, observedSeconds: n });
    expect(detectorState(one({ capacityEvents: 1, warmup: warm(3) }))).toBe("loss");
    expect(detectorState(one({ windows: 0, lastWindowAt: null, lastReliableWindowAt: null, warmup: warm(3) }))).toBe("warming");
    expect(detectorState(one({ windows: 3, degradedWindows: 3, degradedReasons: { conversation_history_warmup: 3 }, lastReliableWindowAt: null, warmup: warm(30) }))).toBe("warming");
    expect(detectorState(one({ windows: 5, degradedWindows: 3, degradedReasons: { conversation_history_warmup: 3 }, warmup: warm(30) }))).toBe("ok");
    expect(detectorState(one({ windows: 5, degradedWindows: 1, degradedReasons: { timestamp_regression: 1 }, lastReliableWindowAt: null }))).toBe("limited");
    const none = { windows: 0, lastWindowAt: null, lastReliableWindowAt: null };
    expect(detectorState(one({ ...none, stateItems: 0 }))).toBe("waiting");
    expect(detectorState(one({ ...none, stateItems: 12 }))).toBe("first");
    const own = (items: number) => ({ stateItems: null, ownTable: { kind: "connection_history", items, limit: 4096 } });
    expect(detectorState(one({ ...none, ...own(0) }))).toBe("waiting");
    expect(detectorState(one({ ...none, ...own(3) }))).toBe("first");
  });
});

describe("detector health view", () => {
  it("shows an unmeasured table as not measured and no windows as a dash, not zero", () => {
    show(status([one({ stateItems: null, windows: 0, lastWindowAt: null, lastReliableWindowAt: null })]));
    const row = screen.getByTestId("detector-row");
    expect(cell(row, "capacity")).toHaveTextContent("Ayrı tablo");
    expect(cell(row, "quality")).toHaveTextContent("—");
    expect(cell(row, "last")).toHaveTextContent("—");
    expect(screen.getByTestId("detector-health")).toHaveTextContent("İzole laboratuvar");
  });

  it("separates keeping records from a valid evaluation", () => {
    show(status([one({ windows: 0, lastWindowAt: null, lastReliableWindowAt: null, stateItems: 12 })]));
    const row = screen.getByTestId("detector-row");
    expect(row).toHaveTextContent("İlk pencere bekleniyor");
    expect(row).toHaveTextContent("12 kayıt tutuluyor, ama henüz tamamlanan pencere yok");
    expect(row).not.toHaveTextContent("trafik bekleniyor");
    expect(screen.getByTestId("detector-evaluation")).toHaveTextContent("Henüz tamamlanan pencere yok");
  });

  it("shows the occupancy of an own table next to its loss, apart from the shared pool", () => {
    const table = (items: number) => ({ stateItems: null, ownTable: { kind: "connection_history", items, limit: 4096 } });
    const { unmount } = show(status([one(table(812))]));
    expect(cell(screen.getByTestId("detector-row"), "capacity")).toHaveTextContent("812 / 4.096kendi tablosu · %19,8");
    expect(screen.getByTestId("detector-row")).not.toHaveTextContent("tablosu dolu");
    unmount();
    // Full is not the same as a loss: the loss counter is a separate measurement.
    show(status([one(table(4096))]));
    const row = screen.getByTestId("detector-row");
    expect(row).toHaveAttribute("data-state", "ok");
    expect(row).toHaveTextContent("Kendi tablosu dolu");
    expect(cell(row, "loss")).toHaveTextContent("0");
  });

  it("never invents an occupancy: a missing or damaged table stays unknown", () => {
    for (const ownTable of [undefined, { items: "3", limit: 10 }, { items: 3, limit: 0 }, { items: -1, limit: 10 }])
      expect(one({ stateItems: null, ownTable }).ownTable).toBeUndefined();
    expect(one({ ownTable: null }).ownTable).toBeNull();
  });

  it.each([["tr", "Ölçülmüyor", "Bilinmiyor", "%0", "<%0,1"], ["en", "Not measured", "Unknown", "0%", "<0.1%"]] as const)(
    "tells zero, tiny, not measured and unreadable apart (%s)", (locale, unmeasured, unknown, zero, tiny) => {
      const text = (over: Record<string, unknown>) => {
        const view = show(status([one({ stateItems: null, ...over })]), false, locale);
        const value = cell(screen.getByTestId("detector-row"), "capacity").textContent;
        view.unmount();
        return value;
      };
      expect(text({})).toContain(unmeasured);
      expect(text({ ownTable: { items: "3", limit: 10 } })).toContain(unknown);
      expect(text({ ownTable: { items: 0, limit: 4096 } })).toMatch(new RegExp(`· ${zero}$`));
      expect(text({ ownTable: { items: 1, limit: 4096 } })).toContain(`· ${tiny}`);
    });

  it("explains warm-up and capacity loss in words", () => {
    show(status([one({ warmup: { requiredSeconds: 30, observedSeconds: 12.4 }, windows: 1, degradedWindows: 1,
      degradedReasons: { conversation_history_warmup: 1 }, lastReliableWindowAt: null }), { ...one({ capacityEvents: 7, losses: { state_budget: 7 } }), id: "dns_anomaly" }]));
    const [warm, loss] = screen.getAllByTestId("detector-row") as [HTMLElement, HTMLElement];
    expect(warm).toHaveAttribute("data-state", "warming");
    expect(warm).toHaveTextContent("12/30 sn gözlendi");
    expect(loss).toHaveTextContent("Alarm olmaması tehdit olmadığını göstermez");
    expect(within(loss).getByText("Ortak havuz: 7")).toBeInTheDocument();
    expect(loss).toHaveTextContent("Ortak havuz doldu.");
  });

  it("says that a detector's own limit can be reached while the shared pool looks empty", () => {
    show(status([one({ capacityEvents: 3, losses: { connection_history: 3 }, stateItems: null })]));
    const row = screen.getByTestId("detector-row");
    expect(row).toHaveTextContent("Bu dedektörün kendi sınırı doldu; ortak havuz boş görünse de");
    expect(row).not.toHaveTextContent("Ortak havuz doldu.");
    expect(row).toHaveTextContent("Doluluğu bu sürümde bildirilmiyor");
  });

  it("says unknown after a failed read instead of keeping old values", () => {
    show(status([one({})]), true);
    expect(screen.getByTestId("detector-health")).toHaveAttribute("data-state", "unknown");
    expect(screen.queryByTestId("detector-row")).toBeNull();
  });

  it("separates off, older version and last session", () => {
    const { unmount } = show({ liveCapture: { state: "idle", pipeline: null } } as unknown as IdsStatus, false, "en");
    expect(screen.getByTestId("detector-health-message")).toHaveTextContent("only while monitoring runs");
    unmount();
    const older = show(status(null));
    expect(screen.getByTestId("detector-health")).toHaveAttribute("data-state", "unsupported");
    older.unmount();
    show({ liveCapture: { ...status([one({})]).liveCapture, state: "stopped" } } as IdsStatus);
    expect(screen.getByTestId("detector-health")).toHaveTextContent("Son oturumun kaydı");
  });

  it("summary: an unreadable status is unknown and links to the full view", async () => {
    const f = stubFetch({ "GET /api/v1/windows/ids": () => json(503, { error: "x" }) });
    renderWithSession(<DetectorSummary locale="tr" unavailable={false} />, "analyst", f as unknown as typeof fetch);
    expect(await screen.findByText(/sıfır değil, bilinmiyor/)).toBeInTheDocument();
    expect(screen.getByTestId("detector-summary")).toHaveAttribute("href", "/live#detectors");
  });

  it("summary: reads the status again at once when the capture state changes", async () => {
    let state = "running";
    const reply = () => ({ gates: [], detectors: [], engine: { alerts: {}, shadowObservations: [] }, liveCapture: { state, pipeline: null } });
    const f = stubFetch({ "GET /api/v1/windows/ids": () => json(200, reply()) });
    const ui = (capture: string) => <SessionProvider initialSession={makeSession("analyst")} fetchImpl={f as unknown as typeof fetch}>
      <DetectorSummary locale="tr" unavailable={false} capture={capture} /></SessionProvider>;
    const view = render(ui("running"));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
    state = "stopped";
    view.rerender(ui("stopped"));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(2));
  });
});
