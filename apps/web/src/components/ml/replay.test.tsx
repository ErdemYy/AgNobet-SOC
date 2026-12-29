import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { analysisTexts } from "@/i18n/ai-analysis";
import { replayTexts } from "@/i18n/model-replay";
import { trialTexts } from "@/i18n/model-trials";
import { FAST, join, moments, parseReplays, REPLAY, type Behaviour, type Replay as Playback } from "@/lib/model-replay";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { Replay, sentences } from "./replay";

const EXPERIMENT = { cleanHours: 37.33, episodesPerHour: 1, onlyModelPerHour: 1, ruleAlertsPerHour: 0.2, halfHoursMarked: 5, halfHours: 19, controlsMarked: 2, controls: 12, both: 58, onlyModel: 24, onlyRules: 2, neither: 16, apart: 20 };
const FOREST = { id: "isolation-forest", sha256: "1".repeat(64), family: "isolation_forest", role: "candidate", failed: ["K5"], learned: "own_normal", trainedOn: [], experiment: EXPERIMENT, ready: true };
const LIGHT = { ...FOREST, id: "lightgbm", family: "lightgbm", learned: "labelled", trainedOn: ["hakai"] };
const CLEAN = { id: "normal-2", sha256: "4".repeat(64), packets: 30754, seconds: 600, malware: null, laidFrom: null, ready: true };
const MIXED = { ...CLEAN, id: "mixed-hakai", malware: "hakai", laidFrom: 300 };
const HEAD = { schema: "agnobet-replay-v1", models: [FOREST, LIGHT], recordings: [CLEAN, MIXED], prepare: "python -m research.ai.trials prepare", busy: false, replay: null, speeds: [1, 2, 5, 10], limits: {} };
const input = (name: string, value: number, usual: number, clear = true) => ({ name, share: 0.4, value, usual, distance: 4, clear });
const TARGETS: Behaviour = { id: "targets", share: 0.7, clear: true, inputs: [input("top_remote_packet_share", 0.41, 0.4, false), input("remote_hosts", 42, 6), input("remote_ports_contacted", 9, 3)] };
const VOLUME: Behaviour = { id: "volume", share: 0.3, clear: true, inputs: [input("ip_bytes_per_second", 100, 9000)] };
const VAGUE: Behaviour = { id: "protocol", share: 0.2, clear: false, inputs: [input("udp_packet_share", 0.2, 0.1, false)] };
const PERIOD = { n: 0, from: 30, to: 50, windows: 2, peak: 0.61, drivers: [], contributions: TARGETS.inputs, behaviours: [TARGETS, VOLUME] };
const LOW = { score: 0.41, reason: null, over: false }, HIGH = { score: 0.61, reason: null, over: true }, GAP = { score: null, reason: "flow_warmup", over: false };
const row = (at: number, forest: object, light: object = LOW) => ({ at, packets: 12, unusable: forest === GAP ? "partial_window" : null, models: { "isolation-forest": forest, lightgbm: light } });
const WINDOWS = [row(0, GAP), row(10, LOW), row(20, LOW), row(30, HIGH), row(40, HIGH)];
const RULE = { detector: "beacon_periodicity", since: 0, from: 45, to: 46, signals: 1, alerts: 1 }, SCAN = { ...RULE, detector: "portscan_behavior", from: 400, to: 405 };
const NUMBERS = { both: 1, onlyModel: 0, onlyRules: 1, modelPeriods: 1, rulePeriods: 2 };
const line = (more: object = {}) => ({ threshold: 0.55, error: null, scored: 4, marked: 2, periods: 1, changed: [PERIOD], comparison: NUMBERS, scoreMs: { p50: 1.1, p95: 1.9 }, ...more });
const PLAY = {
  id: "r1", recording: "mixed-hakai", state: "playing", reason: null, seconds: 600, at: 52.4, speed: 2, to: null, from: 0, next: 5, windows: WINDOWS,
  models: { "isolation-forest": line(), lightgbm: line({ threshold: 0.8, marked: 0, periods: 0, changed: [], comparison: { ...NUMBERS, both: 0, modelPeriods: 0, onlyRules: 2 } }) },
  now: { at: 40, models: { "isolation-forest": { ...HIGH, ms: 1.2, contributions: TARGETS.inputs, behaviours: [TARGETS, VOLUME, VAGUE] }, lightgbm: { ...LOW, ms: 1.4, contributions: [], behaviours: [] } } },
  rules: { checked: 8, periods: [RULE, SCAN], signals: 3, alerts: 2, keptBack: 1, errors: 0 },
  quality: { windows: 5, usable: 4, unusable: { partial_window: 1 }, packets: 60 }, timing: { windowMs: { p50: 3.2, p95: 6.1 }, elapsed: 26, peakMemoryMiB: 71 },
};

function ui(get: Route, { locale = "tr" as "tr" | "en", start, control }: { locale?: "tr" | "en"; start?: Route; control?: Route } = {}) {
  const f = stubFetch({ [`GET ${REPLAY}`]: get, ...(start ? { [`POST ${REPLAY}/start`]: start } : {}), ...(control ? { [`POST ${REPLAY}/control`]: control } : {}) });
  renderWithSession(<Replay locale={locale} />, "admin", f as unknown as typeof fetch);
  return f;
}
const sent = (f: ReturnType<typeof ui>) => f.mock.calls.filter(c => (c[1] as RequestInit | undefined)?.method === "POST").map(c => [String(c[0]).split("/").at(-1), JSON.parse(String((c[1] as RequestInit).body))]);
const asked = (f: ReturnType<typeof ui>) => f.mock.calls.filter(c => (c[1] as RequestInit | undefined)?.method !== "POST").map(c => String(c[0]).split("?")[1] ?? "");
const state = (s: string) => waitFor(() => expect(screen.getByTestId("replay")).toHaveAttribute("data-state", s));
const ok = () => json(200, { state: "playing" });
const playing = (more: object = {}) => () => json(200, { ...HEAD, replay: { ...PLAY, ...more } });

beforeEach(() => { vi.useFakeTimers({ shouldAdvanceTime: true }); });
afterEach(() => { vi.useRealTimers(); });

describe("the contract", () => {
  it("accepts the server's answer", () => { expect(parseReplays({ ...HEAD, replay: PLAY })?.replay?.next).toBe(5); expect(parseReplays(HEAD)?.replay).toBeNull(); });
  it.each<[string, object]>([
    ["another state", { state: "live" }], ["a failure without a reason", { state: "failed" }], ["a reason without a failure", { reason: "worker_failed" }], ["another speed", { speed: 3 }],
    ["a missing score without a reason", { windows: [row(0, { ...GAP, reason: null })] }], ["a score that is text", { now: { at: 0, models: { m: { ...LOW, score: "0.4", ms: 1 } } } }],
    ["an unknown behaviour", { models: { m: line({ changed: [{ ...PERIOD, behaviours: [{ ...TARGETS, id: "attack" }] }] }) } }],
  ])("refuses %s", (_, more) => expect(parseReplays({ ...HEAD, replay: { ...PLAY, ...more } })).toBeNull());
  it("puts the parts together, and asks for all of it when a part does not fit", () => {
    const whole = PLAY as unknown as Playback, first = join(null, { ...whole, windows: whole.windows.slice(0, 4), next: 4 })!;
    const grown = { ...PERIOD, to: 60 }, more = { ...whole, from: 4, windows: whole.windows.slice(4), models: { ...whole.models, "isolation-forest": { ...whole.models["isolation-forest"]!, changed: [grown] } } } as Playback;
    const both = join(first, more)!;
    expect(both.windows).toEqual(whole.windows);
    expect(both.periods["isolation-forest"]).toEqual([grown]);
    expect(join(null, more)).toBeNull();
    expect(join({ ...first, id: "other" }, more)).toBeNull();
    expect(join(first, { ...more, from: 3 })).toBeNull();
    expect(join(first, { ...more, models: { "isolation-forest": { ...whole.models["isolation-forest"]!, periods: 3 } } })).toBeNull();
  });
  it("counts one event once, as the server does", () => {
    const list = moments([PERIOD], [RULE, SCAN]);
    expect(list.map(m => [m.who, m.detectors])).toEqual([["both", ["beacon_periodicity"]], ["onlyRules", ["portscan_behavior"]]]);
    expect(moments([{ ...PERIOD, from: 200, to: 210 }], [RULE]).map(m => m.who)).toEqual(["onlyRules", "onlyModel"]);
  });
});

describe("the words", () => {
  const keys = (v: object): string[] => Object.entries(v).flatMap(([k, x]) => typeof x === "object" && !Array.isArray(x) ? keys(x).map(i => `${k}.${i}`) : [k]);
  it("both languages say the same things", () => expect(keys(replayTexts.en)).toEqual(keys(replayTexts.tr)));
  it("never sound like live monitoring, a probability or a verdict", () => {
    const said = JSON.stringify([replayTexts, analysisTexts.tr.source.recorded, analysisTexts.en.source.recorded]).toLowerCase();
    expect(said).not.toMatch(/canlı|şu an izlen|\blive\b|güven yüzdesi|confidence|saldırı tespit|attack detected|risk yüzdesi/);
    expect(said.match(/olasılı|probab/g)).toHaveLength(2);   // only the sentence that says that the score is none
  });
  it.each(["tr", "en"] as const)("have a sentence for every input in both directions (%s)", locale => {
    const says = replayTexts[locale].says;
    expect(Object.keys(says).sort()).toEqual(Object.keys(trialTexts[locale].ways).sort());
    expect(new Set(Object.values(says).flat()).size).toBe(44);
  });
  it("speak only of what is clearly different, in the measured direction", () => {
    const t = replayTexts.tr;
    expect(sentences([TARGETS, VOLUME, VAGUE], t)).toEqual(["Bilgisayar alışılmıştan daha fazla farklı hedefle iletişim kurdu.", "Aktarılan veri normal kullanım düzeyinin altına indi."]);
    expect(sentences([VAGUE, { ...TARGETS, clear: false }], t)).toEqual([]);
    expect(sentences([{ ...VOLUME, inputs: [{ ...VOLUME.inputs[0]!, usual: null }] }], t)).toEqual([]);
    expect(sentences(undefined, t)).toEqual([]);
  });
});

describe("before anything is played", () => {
  it("reading starts nothing; the button sends the recording and the speed", async () => {
    let now: object = HEAD;
    const f = ui(() => json(200, now), { start: () => { now = { ...HEAD, replay: { ...PLAY, state: "opening", windows: [], next: 0, models: {}, now: null, rules: null, quality: { windows: 0, usable: 0, unusable: {}, packets: 0 } } }; return json(202, { state: "opening" }); } });
    await state("none");
    expect(sent(f)).toEqual([]);
    fireEvent.click(within(screen.getByTestId("replay-recording-mixed-hakai")).getByRole("radio"));
    fireEvent.click(screen.getByRole("button", { name: "Oynat" }));
    await state("opening");
    expect(sent(f)).toEqual([["start", { recording: "mixed-hakai", speed: 1 }]]);
    expect(screen.getByTestId("replay-state")).toHaveTextContent("Hazırlanıyor");
    expect(screen.queryByTestId("trial-chart")).toBeNull();
  });
  it("without the files it tells the one command", async () => {
    ui(() => json(200, { ...HEAD, recordings: [{ ...CLEAN, ready: false }] }));
    await state("none");
    expect(screen.getByTestId("replay-prepare")).toHaveTextContent("research.ai.trials prepare");
    expect(screen.getByTestId("replay-start")).toBeDisabled();
  });
  it("while somebody else plays it waits", async () => {
    ui(() => json(200, { ...HEAD, busy: true }));
    await state("none");
    expect(screen.getByTestId("replay-start")).toBeDisabled();
    expect(screen.getByText(/Başka bir oturum/)).toBeInTheDocument();
  });
  it.each([["resource_pressure", 503, /bellek yetersiz/], ["a_new_code", 409, /tamamlanamadı/]])("refused with %s", async (code, status, text) => {
    ui(() => json(200, HEAD), { start: () => json(status, { error: code }) });
    await state("none");
    fireEvent.click(screen.getByTestId("replay-start"));
    expect(await screen.findByTestId("replay-error")).toHaveTextContent(text);
    expect(screen.queryByText(new RegExp(code))).toBeNull();
  });
  it("an answer of another form is not guessed at", async () => {
    ui(() => json(200, { ...HEAD, schema: "x" }));
    expect(await screen.findByTestId("replay-unreadable")).toBeInTheDocument();
  });
});

describe("while it plays", () => {
  it("shows the score beside the model's own threshold, plain sentences and their limit", async () => {
    ui(playing());
    await state("playing");
    expect(screen.getByTestId("replay-now")).toHaveAttribute("data-state", "over");
    const said = screen.getByTestId("replay-said");
    expect(said).toHaveTextContent("Bilgisayar alışılmıştan daha fazla farklı hedefle iletişim kurdu.");
    expect(said).toHaveTextContent("Bu davranış olağan dışı görünüyor, ancak tek başına saldırı olduğunu kanıtlamaz.");
    expect(said).not.toHaveTextContent(/42|remote_hosts|UDP/);
    const facts = screen.getByTestId("replay-facts");
    expect(facts).toHaveTextContent("Olağan dışılık puanı0,61");
    expect(facts).toHaveTextContent("Modelin eşiği0,55");
    expect(facts).toHaveTextContent("4 / 5");
    expect(facts.textContent).not.toContain("%");
    expect(screen.getByTestId("replay-position")).toHaveTextContent("0:52 / 10:00");
    expect(screen.getByTestId("replay-detail")).toHaveTextContent("ölçülen 42, olağan 6");
  });
  it("choosing another model shows its line at once and asks the server nothing", async () => {
    const f = ui(playing({ state: "paused" }));
    await state("paused");
    const before = f.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "LightGBM" }));
    expect(screen.getByTestId("replay-analysis")).toHaveAttribute("data-model", "lightgbm");
    expect(screen.getByTestId("replay-facts")).toHaveTextContent("Modelin eşiği0,8");
    expect(["both", "onlyModel", "onlyRules"].map(k => screen.getByTestId(`replay-${k}`).textContent)).toEqual(["0", "0", "2"]);
    expect(screen.getByTestId("replay-headline")).toHaveTextContent("Model bu anı işaretlemedi");
    expect(f.mock.calls.length).toBe(before);
  });
  it("lists what stood out once, and the chart does not call the future missing", async () => {
    ui(playing());
    const list = within(await screen.findByTestId("replay-moments")).getAllByRole("listitem");
    expect(list.map(l => l.getAttribute("data-who"))).toEqual(["both", "onlyRules"]);
    expect(list[0]).toHaveTextContent("0:30–0:50");
    expect(list[0]).toHaveTextContent("Kural uyarısı:");
    expect(screen.getByTestId("trial-chart")).toHaveAttribute("data-points", "5");
    expect(screen.queryByTestId("trial-quiet")).toBeNull();
  });
  it("asks only for what is new and keeps what it has", async () => {
    let n = 0;
    const first = { ...PLAY, id: "r9" }, next = { ...first, from: 5, next: 6, at: 61, windows: [row(50, LOW)], models: { "isolation-forest": line({ changed: [] }), lightgbm: line({ periods: 0, changed: [] }) } };
    const f = ui(() => json(200, { ...HEAD, replay: ++n === 1 ? first : { ...next, ...(n > 2 ? { from: 6, windows: [] } : {}) } }));
    await state("playing");
    await act(() => vi.advanceTimersByTimeAsync(3 * FAST));
    expect(asked(f).slice(0, 3)).toEqual(/* the first still names what an earlier playback had: the server answers with all of the new one */ ["replay=r1&after=5", "replay=r9&after=5", "replay=r9&after=6"]);
    expect(screen.getByTestId("trial-chart")).toHaveAttribute("data-points", "6");
    expect(screen.getByTestId("replay-moments")).toHaveTextContent("0:30–0:50");
  });
  it("the buttons say what they do", async () => {
    const f = ui(playing(), { control: ok, start: () => json(202, { state: "opening" }) });
    await state("playing");
    for (const name of ["Duraklat", "10x", "Baştan başlat", "Durdur"]) { fireEvent.click(screen.getByRole("button", { name })); await waitFor(() => expect(screen.getByTestId("replay-toggle")).toBeEnabled()); }
    expect(sent(f)).toEqual([["control", { do: "pause" }], ["control", { do: "speed", value: 10 }], ["start", { recording: "mixed-hakai", speed: 2 }], ["control", { do: "stop" }]]);
    expect(screen.getByRole("button", { name: "2x" })).toHaveAttribute("aria-pressed", "true");
  });
  it("the timeline goes forward by key and by click, several key presses are one jump, and never back", async () => {
    const f = ui(playing(), { control: ok });
    await state("playing");
    const track = screen.getByRole("slider", { name: "Zaman çizelgesi" });
    expect(track).toHaveAttribute("aria-valuetext", "0:52 / 10:00");
    for (const key of ["ArrowRight", "ArrowRight", "PageUp", "ArrowLeft", "Home"]) fireEvent.keyDown(track, { key });
    expect(sent(f)).toEqual([]);
    await act(() => vi.advanceTimersByTimeAsync(400));
    expect(sent(f)).toEqual([["control", { do: "to", value: 133 }]]);
    vi.spyOn(track, "getBoundingClientRect").mockReturnValue({ left: 0, width: 600 } as DOMRect);
    fireEvent.pointerUp(track, { clientX: 300, button: 0 });
    fireEvent.pointerUp(track, { clientX: 20, button: 0 });   // behind: nothing is sent
    await waitFor(() => expect(sent(f)).toHaveLength(2));
    expect(sent(f)[1]).toEqual(["control", { do: "to", value: 300 }]);
  });
  it("a model that failed is told; the others stay", async () => {
    ui(playing({ models: { ...PLAY.models, "isolation-forest": line({ error: "score_not_finite" }) } }));
    await state("playing");
    expect(screen.getByTestId("replay-analysis")).toHaveAttribute("data-model", "lightgbm");
    fireEvent.click(screen.getByRole("button", { name: "Isolation Forest" }));
    expect(screen.getByTestId("replay-model-failed")).toHaveTextContent("Model geçersiz bir puan verdi. Diğer modeller ve kurallar sürüyor.");
  });
  it("no clear difference is said to be none", async () => {
    ui(playing({ now: { at: 40, models: { ...PLAY.now.models, "isolation-forest": { ...HIGH, ms: 1, contributions: [], behaviours: [VAGUE] } } } }));
    await state("playing");
    expect(screen.getByTestId("replay-said")).toHaveTextContent("Bu yüzden bir açıklama yazılmadı.");
  });
});

describe("the models together", () => {
  it("one time axis, each its own scale and threshold, the rules below, and no new request", async () => {
    const f = ui(playing());
    await state("playing");
    const before = sent(f).length;
    expect(screen.queryByTestId("replay-together")).toBeNull();   // one model is still what opens
    fireEvent.click(screen.getByRole("button", { name: "Üçü birlikte" }));
    expect(screen.queryByTestId("replay-analysis")).toBeNull();
    const box = within(screen.getByTestId("replay-together"));
    expect(box.getByTestId("row-score-isolation-forest")).toHaveTextContent("0,61");
    expect(box.getByTestId("row-state-isolation-forest")).toHaveTextContent("Eşiğin üstünde");
    expect(box.getByTestId("row-isolation-forest")).toHaveTextContent("Eşik 0,55");
    expect(box.getByTestId("row-lightgbm")).toHaveTextContent("Eşik 0,8");
    expect(box.getByTestId("row-state-lightgbm")).toHaveTextContent("Eşiğin altında");
    expect(box.getByTestId("rows-rules")).toHaveAttribute("data-count", "2");
    expect(box.getByText(/Kayıt eskidir/)).toBeInTheDocument();
    expect(box.queryByText(/Canlı ·/)).toBeNull();
    expect(sent(f).length).toBe(before);
    fireEvent.click(screen.getByRole("button", { name: "Isolation Forest" }));
    expect(screen.getByTestId("replay-analysis")).toHaveAttribute("data-model", "isolation-forest");
  });
});

describe("the end", () => {
  it.each([["completed", null, "Kayıt bitti", "Model bu kayıtta 1 olağan dışı bölüm buldu"], ["stopped", null, "Durduruldu", "Model bu anı işaretledi"], ["failed", "paused_too_long", "Oynatma yarıda kaldı", "Model bu anı işaretledi"]])("%s", async (s, reason, word, headline) => {
    ui(playing({ state: s, reason }));
    await state(s);
    expect(screen.getByTestId("replay-state")).toHaveTextContent(word);
    expect(screen.getByTestId("replay-headline")).toHaveTextContent(headline);
    expect(screen.queryByTestId("replay-toggle")).toBeNull();
    expect(screen.getByRole("slider")).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("button", { name: "Baştan başlat" })).toBeEnabled();
    if (reason) expect(screen.getByTestId("replay-failed")).toHaveTextContent("yarım saatten uzun duraklatıldığı");
  });
  it("speaks English too", async () => {
    ui(playing(), { locale: "en" });
    await state("playing");
    expect(screen.getByTestId("replay-said")).toHaveTextContent("The computer contacted more different destinations than usual.");
    expect(screen.getByRole("button", { name: "Start from the beginning" })).toBeInTheDocument();
  });
});
