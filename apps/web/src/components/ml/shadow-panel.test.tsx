import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { parseShadow, SHADOW } from "@/lib/shadow";
import { shadowText } from "@/i18n/shadow";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { SHADOW_POLL_MS, ShadowPanel } from "./shadow-panel";

const HEAD = { schema: "agnobet-shadow-v1", supported: true, edition: "windows", enabled: false, default: "off", effects: "none", memoryLimitMiB: 384,
  state: "off", reason: null, session: null, latest: [] };
const RULE = { id: "spread-rule", version: "ai-02a", kind: "rule", scoreType: "none", state: "candidate", reason: "many_unanswered_targets", score: null,
  threshold: { attempt_targets_10m: 86, attempts_answered_share_1m: 0.2 }, values: { attempt_targets_10m: 140, attempts_answered_share_1m: 0 } };
const windowOf = (over: object = {}, result: object = RULE) => ({ start: "2027-01-15T08:00:00+00:00", device: 1, segment: 0, missing: 2, evaluationMs: 0.02, latencyMs: 40, late: false,
  quality: { flags: [], coveredSeconds: 10, packets: 40 }, results: [result], ...over });
const RUN = { ...HEAD, enabled: true, state: "running", session: { id: "abc", origin: "live", startedAt: "2027-01-15T08:00:00+00:00" },
  featureSchema: "agnobet-live-window-v2", featureSchemaSha256: "a".repeat(64), featureCount: 43,
  evaluators: [{ id: "spread-rule", version: "ai-02a", kind: "rule", task: "horizontal_scan", scoreType: "none", state: "ready", reason: null },
    { id: null, version: null, kind: "model", task: null, scoreType: null, state: "no_model", reason: "no_approved_candidate" }],
  coverage: { observations: 900, accepted: 880, skipped: { queue_full: 20 }, gaps: { queue_full: 1 }, windows: 3, candidate: 1, clear: 1, abstained: 1, error: 0,
    reasons: { sensor_loss: 1 }, missing: { z_packets: 3 } },
  timing: { evaluationMs: { p50: 0.02, p95: 0.05, max: 0.1 }, latencyMs: { p50: 40, p95: 80, max: 90 } },
  queue: { capacity: 20000, depth: 5, high: 300, full: false },
  comparison: { detector: "portscan_behavior", judged: 2, both: 0, shadowOnly: 1, v1Only: 0, v1NotJudged: 0 },
  latest: [windowOf(), windowOf({}, { ...RULE, state: "abstained", reason: "sensor_loss" })] };

function ui(get: Route, { role = "admin", locale = "tr", post }: { role?: "admin" | "analyst"; locale?: string; post?: Route } = {}) {
  const f = stubFetch({ [`GET ${SHADOW}`]: get, ...(post ? { [`POST ${SHADOW}/switch`]: post } : {}) });
  renderWithSession(<ShadowPanel locale={locale} />, role, f as unknown as typeof fetch);
  return f;
}
const panel = (state: string) => waitFor(() => expect(screen.getByTestId("shadow-panel")).toHaveAttribute("data-state", state));

afterEach(() => vi.useRealTimers());

describe("states", () => {
  it("off: says so, shows no number, and an analyst gets no switch", async () => {
    ui(() => json(200, HEAD), { role: "analyst" });
    await panel("off");
    expect(screen.queryByTestId("shadow-enable")).toBeNull();
    expect(screen.getByTestId("shadow-panel").textContent!.replaceAll("V1", "")).not.toMatch(/\d/);
  });
  it.each([["waiting", null], ["excluded", "lab_measurement"], ["failed", "worker_timeout"], ["failed", "resource_pressure"]])("%s (%s)", async (state, reason) => {
    ui(() => json(200, { ...(state === "failed" ? RUN : HEAD), enabled: true, state, reason }));
    await panel(state);
    if (reason) expect(screen.getByTestId("shadow-reason")).toHaveTextContent(shadowText("tr").reasons[reason]!);
  });
  it("a server without this path or without support offers nothing to press", async () => {
    ui(() => json(404, { detail: "not found" }));
    await panel("unsupported");
    expect(screen.queryByTestId("shadow-enable")).toBeNull();
  });
  it("the server edition reports itself as unsupported", async () => {
    ui(() => json(200, { ...HEAD, supported: false, edition: "server", state: "unsupported", reason: "no_local_capture" }));
    await panel("unsupported");
    expect(screen.getByTestId("shadow-panel")).toHaveTextContent("Sunucu sürümünde");
    expect(screen.queryByTestId("shadow-enable")).toBeNull();
  });
  it("running without a result says so and shows no risk value", async () => {
    ui(() => json(200, { ...RUN, latest: [], comparison: null, coverage: { ...RUN.coverage, windows: 0, candidate: 0, clear: 0, abstained: 0 } }));
    await panel("running");
    expect(screen.getByTestId("shadow-latest")).toHaveTextContent("Henüz sonuç yok");
    expect(screen.queryByTestId("shadow-score")).toBeNull();
  });
  it("a full queue is named", async () => {
    ui(() => json(200, { ...RUN, queue: { ...RUN.queue, full: true } }));
    expect(await screen.findByTestId("shadow-queue-full")).toHaveTextContent("Asıl izleme etkilenmez");
  });
});

describe("results", () => {
  it.each(["tr", "en"])("shows rule, values with limits, missing model and comparison, and never a percentage (%s)", async locale => {
    ui(() => json(200, RUN), { locale });
    await panel("running");
    const text = screen.getByTestId("shadow-panel").textContent!;
    expect(text).toContain("140");
    expect(text).toContain("86");
    expect(text).not.toContain("%");
    expect(screen.getByTestId("shadow-evaluators")).toHaveTextContent(shadowText(locale).noModel);
    expect(screen.getByTestId("shadow-comparison")).toBeInTheDocument();
    expect(screen.getByTestId("shadow-facts")).toHaveTextContent("20");
    expect(screen.queryByTestId("shadow-score")).toBeNull();
  });
  it("a model score is shown as a score", async () => {
    ui(() => json(200, { ...RUN, latest: [windowOf({}, { ...RULE, id: "TEST-ONLY", kind: "model", scoreType: "uncalibrated_probability", score: 0.75, threshold: 0.5, values: null, reason: "score_over_threshold" })] }));
    expect(await screen.findByTestId("shadow-score")).toHaveTextContent("olasılık veya güven yüzdesi değildir");
  });
  it("a lost connection removes the old result; polling finds the server again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let up = true;
    ui(() => up ? json(200, RUN) : json(503, { detail: "down" }));
    await panel("running");
    up = false;
    await act(() => vi.advanceTimersByTimeAsync(SHADOW_POLL_MS));
    await panel("error");
    expect(screen.queryByTestId("shadow-latest")).toBeNull();
    up = true;
    await act(() => vi.advanceTimersByTimeAsync(SHADOW_POLL_MS));
    await panel("running");
  });
});

describe("switch", () => {
  it("needs the tick, sends exactly the acknowledged request and reads again", async () => {
    let on = false;
    const f = ui(() => json(200, { ...HEAD, enabled: on, state: on ? "waiting" : "off" }), { post: () => { on = true; return json(200, { enabled: true }); } });
    await panel("off");
    expect(screen.getByTestId("shadow-enable")).toBeDisabled();
    fireEvent.click(screen.getByTestId("shadow-acknowledge"));
    fireEvent.click(screen.getByTestId("shadow-enable"));
    await panel("waiting");
    const post = f.mock.calls.find(c => (c[1] as RequestInit | undefined)?.method === "POST")!;
    expect(JSON.parse(String((post[1] as RequestInit).body))).toEqual({ enabled: true, acknowledged: true });
    expect(screen.getByTestId("shadow-disable")).toBeEnabled();
  });
  it("a refusal is reported", async () => {
    ui(() => json(200, HEAD), { post: () => json(403, { error: "forbidden" }) });
    await panel("off");
    fireEvent.click(screen.getByTestId("shadow-acknowledge"));
    fireEvent.click(screen.getByTestId("shadow-enable"));
    expect(await screen.findByTestId("shadow-switch-failed")).toBeInTheDocument();
  });
});

describe("contract", () => {
  it("accepts both editions", () => {
    expect(parseShadow(HEAD)?.run).toBeNull();
    expect(parseShadow(RUN)?.run?.latest).toHaveLength(2);
  });
  it.each([
    [{ ...HEAD, schema: "agnobet-shadow-v2" }], [{ ...HEAD, effects: "alerts" }], [{ ...HEAD, default: "on" }], [{ ...HEAD, state: "unsupported" }],
    [{ ...RUN, session: { ...RUN.session, origin: "offline_replay" } }], [{ ...RUN, coverage: { ...RUN.coverage, windows: -1 } }],
    [{ ...RUN, latest: [windowOf({}, { ...RULE, score: "0.9" })] }], [{ ...RUN, comparison: { both: 1 } }], [null], ["off"],
  ])("refuses anything else (%#)", v => expect(parseShadow(v)).toBeNull());
  it("both languages name the same reasons and states", () => {
    const [a, b] = [shadowText("tr"), shadowText("en")];
    for (const k of ["reasons", "states", "values", "names"] as const) expect(Object.keys(a[k])).toEqual(Object.keys(b[k]));
  });
});
