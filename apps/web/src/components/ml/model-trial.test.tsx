import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DETECTOR_NAMES } from "@/i18n/detector-names";
import { trialTexts } from "@/i18n/model-trials";
import { axisTop, clock, parseTrials, scoreRuns, TRIALS, type TrialPoint } from "@/lib/model-trials";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { ModelTrial, TrialExperiment, TRIAL_POLL_MS, useTrials } from "./model-trial";

const EXPERIMENT = { cleanHours: 37.33, episodesPerHour: 1.018, onlyModelPerHour: 0.9376, ruleAlertsPerHour: 0.2411, halfHoursMarked: 5, halfHours: 19, controlsMarked: 2, controls: 12,
  both: 58, onlyModel: 24, onlyRules: 2, neither: 16, apart: 20 };
const MODEL = { id: "isolation-forest", sha256: "1".repeat(64), family: "isolation_forest", role: "candidate", failed: ["K5", "K5b"], learned: "own_normal", trainedOn: [], experiment: EXPERIMENT, ready: true };
const LIGHT = { ...MODEL, id: "lightgbm", sha256: "2".repeat(64), family: "lightgbm", learned: "labelled", trainedOn: ["hakai"], experiment: { ...EXPERIMENT, controlsMarked: 16, controls: 60 } };
const MEDIAN = { ...MODEL, id: "median", sha256: "3".repeat(64), family: "robust", role: "reference", failed: ["K4", "K7"] };
const CLEAN = { id: "normal-2", sha256: "4".repeat(64), packets: 30754, seconds: 60, malware: null, laidFrom: null, ready: true };
const MIXED = { ...CLEAN, id: "mixed-hakai", sha256: "5".repeat(64), malware: "hakai", laidFrom: 30 };
const HEAD = { schema: "agnobet-model-trials-v1", models: [MODEL, LIGHT, MEDIAN], recordings: [CLEAN, MIXED], prepare: "python -m research.ai.trials prepare", busy: false, trial: null,
  limits: { memoryMiB: 384, seconds: 90, atOnce: 1 } };
const RESULT = { schema: "agnobet-model-trial-v1", model: "isolation-forest", recording: "normal-2", seconds: 60, packets: 30754, windows: 6, scored: 4, marked: 1, notScored: { flow_warmup: 1, no_packet: 1 }, threshold: 0.55,
  series: [{ at: 0, score: null, reason: "flow_warmup", over: false }, { at: 10, score: 0.41, reason: null, over: false }, { at: 20, score: 0.44, reason: null, over: false },
    { at: 30, score: null, reason: "no_packet", over: false }, { at: 40, score: 0.61, reason: null, over: true }, { at: 50, score: 0.42, reason: null, over: false }],
  unusual: [{ from: 40, to: 50, windows: 1, peak: 0.61, drivers: [{ name: "new_flow_share", value: 0.9, usual: 0.2, distance: 4.1 }, { name: "packets_per_second", value: 2, usual: 9, distance: 2 }, { name: "udp_packet_share", value: 0.2, usual: 0.1, distance: 0.4 }],
    contributions: [{ name: "new_flow_share", share: 0.6, value: 0.9, usual: 0.2, distance: 4.1, clear: true }, { name: "packets_per_second", share: 0.3, value: 2, usual: 9, distance: 2, clear: true }, { name: "udp_packet_share", share: 0.1, value: 0.2, usual: 0.1, distance: 0.4, clear: false }] }],
  rules: { checked: 8, periods: [{ detector: "beacon_periodicity", since: 0, from: 12, to: 13, signals: 1, alerts: 1 }], signals: 2, alerts: 1, keptBack: 1, errors: 0 },
  comparison: { modelPeriods: 1, rulePeriods: 1, both: 0, onlyModel: 1, onlyRules: 1 }, timing: { firstScoreAfterSeconds: 10, scoreMs: { p50: 0.21, p95: 0.38 }, totalMs: 3800, peakMemoryMiB: 61 } };
const TRIAL = { id: "t1", model: "isolation-forest", recording: "normal-2", state: "running", reason: null, result: null, progress: 0.4, seconds: 1.2 };
const DONE = { ...TRIAL, state: "completed", progress: 1, result: RESULT };

function Page({ locale }: { locale: "tr" | "en" }) { const source = useTrials(); return <><ModelTrial source={source} locale={locale} /><TrialExperiment source={source} locale={locale} /></>; }
function ui(get: Route, { locale = "tr" as "tr" | "en", run, cancel }: { locale?: "tr" | "en"; run?: Route; cancel?: Route } = {}) {
  const f = stubFetch({ [`GET ${TRIALS}`]: get, ...(run ? { [`POST ${TRIALS}/run`]: run } : {}), ...(cancel ? { [`POST ${TRIALS}/cancel`]: cancel } : {}) });
  renderWithSession(<Page locale={locale} />, "admin", f as unknown as typeof fetch);
  return f;
}
const posts = (f: ReturnType<typeof ui>) => f.mock.calls.filter(c => (c[1] as RequestInit | undefined)?.method === "POST");
const state = (s: string) => waitFor(() => expect(screen.getByTestId("model-trial")).toHaveAttribute("data-state", s));

afterEach(() => vi.useRealTimers());

describe("the contract", () => {
  it("accepts the server's answer", () => { expect(parseTrials({ ...HEAD, trial: DONE })?.trial?.result?.marked).toBe(1); expect(parseTrials(HEAD)?.trial).toBeNull(); });
  it.each<[string, unknown]>([
    ["another schema", { ...HEAD, schema: "x" }], ["a missing score without a reason", { ...HEAD, trial: { ...DONE, result: { ...RESULT, series: [{ at: 0, score: null, reason: null, over: false }] } } }],
    ["a score with a reason for its absence", { ...HEAD, trial: { ...DONE, result: { ...RESULT, series: [{ at: 0, score: 1, reason: "no_packet", over: false }] } } }],
    ["completed without a result", { ...HEAD, trial: { ...DONE, result: null } }], ["a result while running", { ...HEAD, trial: { ...TRIAL, result: RESULT } }],
    ["a score that is text", { ...HEAD, trial: { ...DONE, result: { ...RESULT, threshold: "0.5" } } }], ["an unknown kind of model", { ...HEAD, models: [{ ...MODEL, family: "oracle" }] }],
  ])("refuses %s", (_, v) => expect(parseTrials(v)).toBeNull());
  it("a missing score ends the line", () => {
    expect(scoreRuns(RESULT.series as TrialPoint[]).map(r => r.map(p => p.at))).toEqual([[10, 20], [40, 50]]);
    expect(scoreRuns([{ at: 0, score: 1, reason: null, over: false }, { at: 40, score: 2, reason: null, over: false }])).toHaveLength(2);   // no traffic between
    expect(clock(754)).toBe("12:34");
    expect([0, 0.597, 0.9997, 1.05, 3.16, 47].map(axisTop)).toEqual([1, 0.6, 1, 1.2, 3.2, 60]);
  });
});

describe("texts", () => {
  it("both languages name the same things", () => {
    const keys = (v: object): string[] => Object.entries(v).flatMap(([k, x]) => typeof x === "object" && !Array.isArray(x) ? keys(x).map(i => `${k}.${i}`) : [k]);
    expect(keys(trialTexts.en)).toEqual(keys(trialTexts.tr));
  });
  it("no sentence calls a score a probability or a mark an attack", () => {
    const said = JSON.stringify(trialTexts).toLowerCase();
    expect(said).not.toMatch(/olasılı|probab|güven yüzdesi|confidence|saldırı tespit|attack detected/);
  });
  it.each(["tr", "en"] as const)("names all 22 inputs in both directions (%s)", locale => {
    const ways = Object.values(trialTexts[locale].ways);
    expect(ways).toHaveLength(22);
    expect(new Set(ways.flat()).size).toBe(44);
  });
});

describe("choosing and starting", () => {
  it("reading starts nothing; the button sends the two chosen ids and nothing else", async () => {
    let now: object = HEAD;
    const f = ui(() => json(200, now), { run: () => { now = { ...HEAD, trial: { ...TRIAL, model: "lightgbm", recording: "mixed-hakai" } }; return json(202, { ...TRIAL, model: "lightgbm", recording: "mixed-hakai" }); } });
    await state("none");
    expect(posts(f)).toHaveLength(0);
    fireEvent.click(within(screen.getByTestId("trial-recording-mixed-hakai")).getByRole("radio"));
    fireEvent.click(within(screen.getByTestId("trial-model-lightgbm")).getByRole("radio"));
    fireEvent.click(screen.getByRole("button", { name: "Analizi başlat" }));
    await state("running");
    expect(JSON.parse(String((posts(f)[0]![1] as RequestInit).body))).toEqual({ model: "lightgbm", recording: "mixed-hakai" });
    expect(screen.queryByTestId("trial-start")).toBeNull();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");
    expect(within(screen.getByTestId("trial-model-median")).getByRole("radio")).toBeDisabled();
  });
  it("without the files it tells the one command and offers no start", async () => {
    ui(() => json(200, { ...HEAD, models: [{ ...MODEL, ready: false }] }));
    await state("none");
    expect(screen.getByTestId("trial-prepare")).toHaveTextContent("python -m research.ai.trials prepare");
    expect(screen.getByTestId("trial-start")).toBeDisabled();
  });
  it("somebody else's trial: says so and does not start", async () => {
    ui(() => json(200, { ...HEAD, busy: true }));
    await state("none");
    expect(screen.getByTestId("trial-start")).toBeDisabled();
    expect(screen.getByText(/başka bir oturumun denemesi/)).toBeInTheDocument();
  });
  it.each([["trial_busy", 409, /deneme sürüyor/], ["resource_pressure", 503, /bellek yetersiz/], ["a_new_code", 409, /Deneme tamamlanamadı/]])("refused with %s", async (code, status, text) => {
    ui(() => json(200, HEAD), { run: () => json(status, { error: code }) });
    await state("none");
    fireEvent.click(screen.getByTestId("trial-start"));
    expect(await screen.findByTestId("trial-error")).toHaveTextContent(text);
    expect(screen.queryByText(new RegExp(code))).toBeNull();
  });
});

describe("while it runs and after", () => {
  it("asks again until it ends, then stops asking", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let n = 0;
    const f = ui(() => json(200, { ...HEAD, trial: ++n < 3 ? TRIAL : DONE }));
    await state("running");
    for (let i = 0; i < 3; i++) await act(() => vi.advanceTimersByTimeAsync(TRIAL_POLL_MS));
    await state("completed");
    const asked = f.mock.calls.length;
    await act(() => vi.advanceTimersByTimeAsync(5 * TRIAL_POLL_MS));
    expect(f.mock.calls.length).toBe(asked);
    expect(screen.getByRole("button", { name: "Yeniden başlat" })).toBeEnabled();
  });
  it("an answer slower than the pause between two questions is still taken, and no second question overtakes it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let n = 0;
    const f = ui(() => ++n < 2 ? json(200, { ...HEAD, trial: TRIAL }) : new Promise<Response>(r => setTimeout(() => r(json(200, { ...HEAD, trial: DONE })), 3 * TRIAL_POLL_MS)));
    await state("running");
    for (let i = 0; i < 5; i++) await act(() => vi.advanceTimersByTimeAsync(TRIAL_POLL_MS));
    await state("completed");
    expect(f.mock.calls.filter(c => String(c[0]).endsWith(TRIALS))).toHaveLength(2);
  });
  it("one lost answer keeps the trial and its stop button on the page; when all are lost the page says so", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let n = 0, gone = false;
    ui(() => gone || ++n === 2 ? json(503, { error: "busy" }) : json(200, { ...HEAD, trial: TRIAL }));
    await state("running");
    for (let i = 0; i < 4; i++) { await act(() => vi.advanceTimersByTimeAsync(TRIAL_POLL_MS)); expect(screen.getByTestId("trial-stop")).toBeEnabled(); }
    expect(n).toBeGreaterThan(2);
    gone = true;
    for (let i = 0; i < 9; i++) await act(() => vi.advanceTimersByTimeAsync(TRIAL_POLL_MS));
    expect(await screen.findByTestId("trial-unreadable")).toHaveTextContent("okunamadı");
  });
  it("stop, then nothing of the stopped trial is shown", async () => {
    let now: object = TRIAL;
    const f = ui(() => json(200, { ...HEAD, trial: now }), { cancel: () => { now = { ...TRIAL, state: "cancelled" }; return json(200, { stopping: true }); } });
    await state("running");
    fireEvent.click(screen.getByTestId("trial-stop"));
    await state("cancelled");
    expect(String(posts(f)[0]![0])).toContain("/cancel");
    expect(screen.queryByTestId("trial-result")).toBeNull();
    expect(screen.getByTestId("trial-start")).toBeEnabled();
  });
  it.each([["file_changed", /onaylanmış hâlinden farklı/], ["feature_schema_mismatch", /eski bir sürümüyle/], ["trial_timeout", /süre sınırını/], ["out_of_memory", /belleği aştı/]])("failed with %s", async (reason, text) => {
    ui(() => json(200, { ...HEAD, trial: { ...TRIAL, state: "failed", reason } }));
    expect(await screen.findByTestId("trial-failed")).toHaveTextContent(text);
    expect(screen.queryByTestId("trial-result")).toBeNull();
  });
});

describe("the answer", () => {
  it("a clean recording: a mark is called false; model and rules stay apart", async () => {
    ui(() => json(200, { ...HEAD, trial: DONE }));
    const box = await screen.findByTestId("trial-result");
    expect(box).toHaveTextContent("Model bu kayıtta 1 olağan dışı bölüm buldu");
    expect(screen.getByTestId("trial-about")).toHaveTextContent("Buradaki her işaret yanlış işarettir.");
    const parts = screen.getByTestId("trial-parts");
    expect(parts).toHaveTextContent("0:40–0:50");
    expect(parts).toHaveTextContent("Normalden daha fazla yeni bağlantı görüldü.");
    expect(parts).toHaveTextContent("Normalden daha az paket görüldü.");
    expect(parts).not.toHaveTextContent("UDP");   // too close to the usual level to be told
    expect(parts).toHaveTextContent("Bu tek başına saldırı anlamına gelmez.");
    expect(screen.getByTestId("trial-rules")).toHaveTextContent(DETECTOR_NAMES.tr.beacon_periodicity!);
    expect(["both", "onlyModel", "onlyRules"].map(k => screen.getByTestId(`trial-${k}`).textContent)).toEqual(["0", "1", "1"]);
  });
  it("a missing measurement is a gap in the chart and a dash in the table, never a zero", async () => {
    ui(() => json(200, { ...HEAD, trial: DONE }));
    const chart = await screen.findByTestId("trial-chart");
    expect(chart).toHaveAttribute("data-missing", "2");
    expect(chart.querySelectorAll(".ts-line")).toHaveLength(2);
    expect(chart.querySelectorAll(".mt-gap")).toHaveLength(2);
    fireEvent.click(within(chart).getByRole("button", { name: "Tablo" }));
    const rows = within(chart).getAllByRole("row").slice(1).map(r => within(r).getAllByRole("cell").map(c => c.textContent));
    expect(rows).toHaveLength(6);
    expect(rows[0]).toEqual(["0:00", "—", "0,55", "Kayıt yeni başlamıştı."]);
    expect(rows[4]).toEqual(["0:40", "0,61", "0,55", "Eşiğin üstünde"]);
  });
  it("a score just above the threshold does not read as the threshold itself", async () => {
    const series = RESULT.series.map(p => p.over ? { ...p, score: 0.5504 } : p);
    ui(() => json(200, { ...HEAD, trial: { ...DONE, result: { ...RESULT, threshold: 0.550079, series } } }));
    const chart = await screen.findByTestId("trial-chart");
    fireEvent.click(within(chart).getByRole("button", { name: "Tablo" }));
    expect(within(chart).getAllByRole("row")[5]).toHaveTextContent("0,5504" + "0,550079" + "Eşiğin üstünde");
  });
  it("arrow keys read one measurement at a time", async () => {
    ui(() => json(200, { ...HEAD, trial: DONE }), { locale: "en" });
    const area = within(await screen.findByTestId("trial-chart")).getByRole("img", { name: /The score over time/ });
    fireEvent.keyDown(area, { key: "ArrowLeft" });
    fireEvent.keyDown(area, { key: "ArrowLeft" });
    expect(within(area).getByRole("status")).toHaveTextContent("Score 0.61");
    expect(within(area).getByRole("status")).toHaveTextContent("Above the threshold");
    fireEvent.keyDown(area, { key: "Escape" });
    expect(within(area).queryByRole("status")).toBeNull();
  });
  it("a mixture is called artificial, and whether the model knew the malware is told", async () => {
    ui(() => json(200, { ...HEAD, trial: { ...DONE, model: "lightgbm", recording: "mixed-hakai", result: { ...RESULT, model: "lightgbm", recording: "mixed-hakai" } } }));
    const about = await screen.findByTestId("trial-about");
    expect(about).toHaveTextContent("yapay bir karışımdır: Hakai trafiği 0:30 anından sonra");
    expect(about).toHaveTextContent("eğitimde gördü");
  });
  it("very high scores: the axis is cut and says so", async () => {
    const series = RESULT.series.map(p => p.over ? { ...p, score: 900 } : p);
    ui(() => json(200, { ...HEAD, trial: { ...DONE, result: { ...RESULT, series } } }));
    expect(await screen.findByTestId("trial-cut")).toHaveTextContent("eşiğin 5 katında kesildi");
  });
  it("the experiment names what each model failed; the simple measure is only a comparison", async () => {
    ui(() => json(200, HEAD));
    expect(await screen.findByTestId("experiment-isolation-forest")).toHaveTextContent("Kabul edilmedi. Temiz kontrol yarım saatlerini fazla işaretledi.");
    expect(screen.getByTestId("experiment-median")).toHaveTextContent("Karşılaştırma");
    expect(screen.getByTestId("experiment-median")).not.toHaveTextContent("Kabul edilmedi");
    expect(screen.getByTestId("trial-experiment")).toHaveTextContent("Hiçbiri canlı izlemede çalışmaz ve uyarı üretmez.");
  });
});

it("an answer that cannot be read shows no number", async () => {
  ui(() => json(200, { schema: "other" }));
  expect(await screen.findByTestId("trial-unreadable")).toHaveTextContent("okunamadı");
  expect(screen.queryByTestId("model-trial")).toBeNull();
});
