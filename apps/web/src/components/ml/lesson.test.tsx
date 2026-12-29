import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { lessonTexts } from "@/i18n/lesson";
import { axisSeconds, LESSON, LESSON_POLL_MS, lessonPoll, parseLesson, PHASES } from "@/lib/lesson";
import { SHADOW } from "@/lib/shadow";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";
import { leaks } from "../raw-codes.test";
import { Lesson } from "./lesson";
import { WindowsAi } from "./ml-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml", useSearchParams: () => new URLSearchParams(), useRouter: () => ({ push: () => {}, replace: () => {} }) }));

const NAMES = ["isolation-forest", "lightgbm", "autoencoder"] as const;
const FAMILY = { "isolation-forest": "isolation_forest", lightgbm: "lightgbm", autoencoder: "autoencoder" };
const model = (id: (typeof NAMES)[number], reason: string | null = "not_permitted") => ({ id, family: FAMILY[id], installed: true, reason, learned: id === "lightgbm" ? "labelled" : "own_normal",
  home: id === "lightgbm" ? "five_office_computers" : "one_office_computer", asks: id === "lightgbm" ? "likeness" : "distance", threshold: "training_day_top_1_percent", notAfter: reason === null ? "2027-01-07T23:59:59+03:00" : null });
const HEAD = { schema: "agnobet-lesson-v1", effects: "none", default: "off", minutes: [15, 30], models: NAMES.map(n => model(n)), state: "closed", mayStart: "yes", until: null, secondsLeft: null, endedBy: null, last: null, run: null };
const FROM = Date.parse("2027-01-06T09:00:00Z"), iso = (s: number) => new Date(FROM + s * 1000).toISOString();
const score = (at: number, v: number, over = false) => ({ at, score: v, reason: null, over }), gap = (at: number, reason: string) => ({ at, score: null, reason, over: false });
const line = (id: string, points: object[], phase = "current", threshold = 0.55) => ({ id, threshold, scored: points.length, windows: points.length, phase, points });
const TRAFFIC = [0, 10, 20, 30, 50, 60].map(at => ({ at, packets: 40, rate: 4 + at / 10 }));
const RULES = ["portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood"];
const compared = (ids: readonly string[], dns = 0) => ({ models: ids.map((id, i) => ({ id, scored: 40, over: i, alone: 0, besideRules: i as number | null })), together: ids.length ? 38 : 0, allOver: 0, noneOver: ids.length ? 35 : 0,
  rules: RULES.map(detector => ({ detector, alerts: detector === "dns_anomaly" ? dns : 0, models: ids.map((id, i) => ({ id, judged: i ? dns : 0, over: i ? 1 : 0 })) })) as object[] | null });
const check = (id: string, state: string, value: number | null = null, limit: number | null = null, model: string | null = null) => ({ id, model, state, value, limit });
const CHECKS = [check("source", "ok"), check("scores", "ok", 40, 30, "isolation-forest"), check("scores", "waiting", 12, 30, "lightgbm"), check("delay", "failed", 5200, 5000), check("queue", "ok", 0, 0), check("memory", "ok", 23, 384), check("cpu", "ok", 0.012, 1.5), check("driver", "waiting", null, 0)];
const RUN = {
  origin: "live", from: iso(0), now: iso(72), lastWindow: iso(70), refused: {}, rules: [] as object[] | null,
  addresses: [{ n: 1, version: 4, packets: 240, lines: [] as object[], traffic: TRAFFIC, now: { packets_per_second: 10, remote_hosts: null } as object, usual: { packets_per_second: 8, remote_hosts: null } as object, changed: null as object[] | null, compared: compared([]) }],
  counts: { windows: 6, addressWindows: 6, packets: 240, observations: 250, observationsLost: 3, windowsSkipped: 2, windowsQuiet: 1, packetsLostByDriver: null }, queue: { depth: 0, high: 9, capacity: 50000 },
  timing: { delayMs: { p50: 2100, p95: 2600 }, evaluationMs: { p50: 1.2, p95: 2.4 } }, resources: { cpuSeconds: 0.8, peakMemoryMiB: 61, memoryLimitMiB: 384 }, checks: CHECKS,
};
const open = (run: object = {}, address: object = {}, more: object = {}) => ({ ...HEAD, state: "running", mayStart: null, until: iso(900), secondsLeft: 828, ...more, run: { ...RUN, ...run, addresses: [{ ...RUN.addresses[0], ...address }] } });
const POINTS = [gap(0, "flow_warmup"), gap(10, "too_few_in_last_minute"), score(20, 0.4), score(30, 0.42), score(50, 0.41), score(60, 0.61, true)];
const THREE = open({}, { lines: [line("isolation-forest", POINTS), line("lightgbm", [score(20, 0.1), score(60, 0.2)], "current", 0.632), line("autoencoder", [gap(60, "sensor_loss")], "missing", 1.65)], compared: compared(NAMES, 3) }, { models: NAMES.map(n => model(n, null)) });

function page(view: Route | object, { locale = "tr" as "tr" | "en", start, stop }: { locale?: "tr" | "en"; start?: Route; stop?: Route } = {}) {
  const f = stubFetch({ [`GET ${LESSON}`]: typeof view === "function" ? view as Route : () => json(200, view), ...(start ? { [`POST ${LESSON}/start`]: start } : {}), ...(stop ? { [`POST ${LESSON}/stop`]: stop } : {}) });
  renderWithSession(<Lesson locale={locale} />, "admin", f as unknown as typeof fetch);
  return f;
}
const state = (s: string) => waitFor(() => expect(screen.getByTestId("lesson")).toHaveAttribute("data-state", s));
const posts = (f: ReturnType<typeof page>) => f.mock.calls.filter(c => (c[1] as RequestInit).method === "POST").map(c => [String(c[0]).split("/").at(-1), JSON.parse(String((c[1] as RequestInit).body))]);

beforeEach(() => { vi.useFakeTimers({ shouldAdvanceTime: true }); });
afterEach(() => { vi.useRealTimers(); });

describe("the contract", () => {
  it("accepts what the server says", () => { for (const v of [HEAD, open(), THREE, { ...HEAD, state: "elsewhere", mayStart: null }]) expect(parseLesson(v)).not.toBeNull(); });
  it.each<[string, object]>([
    ["a run that is not open", { ...open(), state: "closed" }], ["an open state without a run", { ...open(), run: null }], ["another effect", { ...HEAD, effects: "alert" }],
    ["a missing score without a reason", open({}, { lines: [line("lightgbm", [{ at: 0, score: null, reason: null, over: false }])] })], ["a score that is text", open({}, { lines: [line("lightgbm", [{ at: 0, score: "1", reason: null, over: false }])] })],
    ["recorded data", { ...HEAD, schema: "agnobet-replay-v1" }], ["an unknown phase", open({}, { lines: [line("lightgbm", [], "live")] })], ["a personal model", { ...HEAD, models: [{ ...model("lightgbm"), family: "robust" }] }],
  ])("refuses %s", (_, v) => expect(parseLesson(v)).toBeNull());
  it("has an axis that grows in steps", () => expect([1, 300, 301, 899, 901, 1800].map(axisSeconds)).toEqual([300, 300, 600, 900, 1800, 1800]));
});

describe("closed", () => {
  it.each(["tr", "en"] as const)("says for every model why it cannot run and shows no number of it (%s)", async locale => {
    page(HEAD, { locale });
    const box = await screen.findByTestId("lesson-models"), t = lessonTexts[locale];
    expect(screen.getByTestId("lesson-header")).toHaveTextContent(t.header);
    expect(within(box).getAllByRole("listitem")).toHaveLength(3);
    for (const row of within(box).getAllByRole("listitem")) { expect(row).toHaveTextContent(t.unavailable); expect(row).toHaveTextContent(t.why.not_permitted!); expect(within(row).getByRole("link")).toHaveAttribute("href", "#recorded"); expect(row.textContent).not.toMatch(/\d/); }
    expect(screen.getByTestId("lesson-traffic-only")).toHaveTextContent(t.trafficOnly);
    expect(screen.queryByTestId("model-rows")).toBeNull();
    expect(leaks(screen.getByTestId("lesson"))).toEqual([]);
  });
  // The page tells the time in the clock of the computer that reads it, so the test does too.
  const ends = new Date("2027-01-07T23:59:59+03:00"), clock = [ends.getHours(), ends.getMinutes()].map(n => String(n).padStart(2, "0")).join(":");
  it.each([["tr", `${ends.getDate()} Ocak 2027 ${clock}`], ["en", `January ${ends.getDate()}, 2027`]] as const)("permitted models: what each learned, and the day the permission ends (%s)", async (locale, day) => {
    page({ ...HEAD, models: NAMES.map(n => model(n, null)) }, { locale });
    const box = await screen.findByTestId("lesson-models"), t = lessonTexts[locale];
    for (const row of within(box).getAllByRole("listitem")) expect(row).toHaveTextContent(t.ready);
    expect(screen.getByTestId("lesson-until")).toHaveTextContent(day);
    expect(screen.getByTestId("lesson-start")).toHaveTextContent(t.open);
    expect(screen.queryByTestId("lesson-traffic-only")).toBeNull();
    expect(leaks(screen.getByTestId("lesson"))).toEqual([]);
  });
  it("needs the tick, sends the chosen minutes and nothing else", async () => {
    let view: object = HEAD;
    const f = page(() => json(200, view), { start: () => { view = open(); return json(200, { state: "starting" }); } });
    const button = await screen.findByTestId("lesson-start");
    expect(button).toBeDisabled();
    expect(posts(f)).toEqual([]);   // opening the page starts nothing
    fireEvent.click(screen.getByRole("button", { name: "30 dakika" }));
    fireEvent.click(screen.getByTestId("lesson-agree"));
    fireEvent.click(button);
    await state("running");
    expect(posts(f)).toEqual([["start", { minutes: 30, acknowledged: true }]]);
  });
  it("tells what is in the way, and a refusal in plain words", async () => {
    page({ ...HEAD, mayStart: "monitoring_not_running" });
    expect(await screen.findByTestId("lesson-may")).toHaveTextContent("Önce izlemeyi başlatın.");
    fireEvent.click(screen.getByTestId("lesson-agree"));
    expect(screen.getByTestId("lesson-start")).toBeDisabled();
  });
  it("a start the server refuses stays closed", async () => {
    page(HEAD, { start: () => json(503, { error: "resource_pressure" }) });
    fireEvent.click(await screen.findByTestId("lesson-agree"));
    fireEvent.click(screen.getByTestId("lesson-start"));
    expect(await screen.findByTestId("lesson-error")).toHaveTextContent("Yeterli boş bellek yok.");
    await state("closed");
  });
  it("after the end: why it closed, and for every model whether that was enough to observe", async () => {
    page({ ...HEAD, endedBy: "time_ended", last: { minutes: 15, windows: 84, enough: 30, observationsLost: 0, endedBy: "time_ended", fault: null,
      models: [{ id: "isolation-forest", scored: 80, enough: true, refused: null }, { id: "lightgbm", scored: 12, enough: false, refused: null }, { id: "autoencoder", scored: 0, enough: false, refused: "file_changed" }], checks: [...CHECKS.slice(0, -1), check("driver", "unknown", null, 0)] } });
    const box = await screen.findByTestId("lesson-last"), rows = within(box).getAllByRole("listitem");
    expect(box).toHaveTextContent("Süresi dolduğu için kapandı.");
    expect(rows[0]).toHaveTextContent("80 puan · yeterli gözlem");
    expect(rows[1]).toHaveTextContent("12 puan · yetersiz gözlem");
    expect(rows[2]).toHaveTextContent("Model dosyası beklenen dosya değil");
    expect(within(box).getByTestId("lesson-check")).toHaveAttribute("open");
    expect(box.querySelector("[data-check=driver]")).toHaveTextContent("—Ölçülemedi");
  });
  it("open in another sign-in: said, without a number", async () => {
    page({ ...HEAD, state: "elsewhere", mayStart: null });
    expect(await screen.findByTestId("lesson-elsewhere")).toBeInTheDocument();
    expect(screen.queryByTestId("lesson-start")).toBeNull();
  });
});

describe("open, without a permitted model", () => {
  it("shows measured traffic, no score, and says why", async () => {
    page(open());
    const row = await screen.findByTestId("row-traffic");
    expect(row).toHaveAttribute("data-scored", "6");
    expect(row.querySelectorAll(".ts-line")).toHaveLength(2);   // nothing passed at 40 s: the line breaks
    for (const id of NAMES) { expect(screen.getByTestId(`row-state-${id}`)).toHaveTextContent("Canlı kullanılamaz"); expect(screen.queryByTestId(`row-score-${id}`)).toBeNull(); }
    expect(screen.getByTestId("lesson-now")).toHaveTextContent("izinli model yok");
    expect(screen.getByTestId("lesson-now")).toHaveTextContent("Bu aralıkta kurallar alarm üretmedi.");
    expect(screen.getByTestId("lesson-changed")).toHaveTextContent("en az yedi ölçüm");
    expect(screen.queryByTestId("replay")).toBeNull();
  });
  it("the strip under the fixed words: source, time left, last update, stop; the time moves by itself", async () => {
    const begun = Date.now(), left = () => screen.getByTestId("lesson-left").textContent!;
    let view: object = open();   // like the server, the time left goes down between two answers
    const f = page(() => json(200, "run" in view && view.run ? { ...view, secondsLeft: 828 - Math.floor((Date.now() - begun) / 1000) } : view), { stop: () => { view = { ...HEAD, endedBy: "stopped" }; return json(200, { state: "closed" }); } });
    const band = await screen.findByTestId("lesson-band");
    expect(screen.getByTestId("lesson-header")).toHaveTextContent("Deneysel canlı analiz · Modeller alarm üretmez");
    expect(band).toHaveTextContent("bu bilgisayarın canlı trafiği");
    expect(left()).toMatch(/^13:4[5-8]$/);
    expect(screen.getByTestId("lesson-updated")).toHaveTextContent(new Date(FROM + 70_000).toLocaleTimeString("tr"));
    const seen = [left()];
    for (let i = 0; i < 6; i++) { await act(() => vi.advanceTimersByTimeAsync(1_000)); seen.push(left()); }
    expect(seen.at(-1)! < seen[0]!).toBe(true);
    const passed = Math.floor((Date.now() - begun) / 1000), shown = 828 - 13 * 60 - Number(seen.at(-1)!.split(":")[1]);
    expect(Math.abs(shown - passed)).toBeLessThanOrEqual(1);
    fireEvent.click(screen.getByTestId("lesson-stop"));
    await state("closed");
    expect(posts(f)).toEqual([["stop", {}]]);
    expect(screen.getByTestId("lesson-last")).toHaveTextContent("Siz durdurdunuz.");
    expect(screen.queryByTestId("model-rows")).toBeNull();
  });
  it("what cannot be measured is never a zero", async () => {
    page(open());
    fireEvent.click((await screen.findByTestId("lesson-detail")).querySelector("summary")!);
    const fact = (k: string) => screen.getByTestId("lesson-detail").querySelector(`[data-fact=${k}] dd`)!.textContent;
    expect([fact("driver"), fact("skipped"), fact("lost"), fact("quiet")]).toEqual(["Şu an ölçülemiyor", "2", "3", "1"]);
  });
  it("before the first measurement it says so", async () => {
    page({ ...open(), run: { ...RUN, lastWindow: null, addresses: [] } });
    expect(await screen.findByTestId("lesson-warming")).toHaveTextContent("Hazırlanıyor");
    expect(screen.getByTestId("lesson-updated")).toHaveTextContent("—");
  });
});

describe("open, with permitted models", () => {
  it("each on its own scale, with its own threshold, raw score and state", async () => {
    page(THREE);
    expect(await screen.findByTestId("row-score-isolation-forest")).toHaveTextContent("0,61");
    expect(screen.getByTestId("row-isolation-forest")).toHaveTextContent("Eşik 0,55");
    expect(screen.getByTestId("row-state-isolation-forest")).toHaveTextContent("eşiğin üstünde");
    expect(screen.getByTestId("row-state-lightgbm")).toHaveTextContent("eşiğin altında");
    expect(screen.getByTestId("row-state-autoencoder")).toHaveTextContent("Son ölçümde puan yok");
    expect(screen.getByTestId("row-score-autoencoder")).toHaveTextContent("—");
    expect(screen.getByTestId("row-isolation-forest").querySelectorAll(".mt-gap")).toHaveLength(2);
    expect(screen.getByTestId("row-isolation-forest").querySelectorAll(".ts-line")).toHaveLength(2);
    expect(screen.getByTestId("model-rows").textContent).not.toMatch(/%\d|\d%/);
    expect(screen.getByTestId("lesson-now")).toHaveTextContent("Isolation Forest olağandan farklı bir hareket gördü.");
    expect(screen.getByTestId("lesson-now")).toHaveTextContent("Bu aralıkta kurallar alarm üretmedi.");
  });
  it.each([[0, "Kurallar da"], [-600, "quiet"]])("a rule that spoke %s s from now", async (shift, what) => {
    const run = structuredClone(THREE.run); run.from = iso(-900); run.rules = [{ detector: "dns_anomaly", from: iso(-900 + 40 + shift), to: iso(-900 + 45 + shift) }];
    page({ ...THREE, run });
    const now = await screen.findByTestId("lesson-now");
    if (what === "quiet") expect(now).toHaveTextContent("kurallar alarm üretmedi"); else expect(now).toHaveTextContent("kurallar da alarm üretti");
    expect(within(screen.getByTestId("lesson-rules")).getAllByRole("listitem")).toHaveLength(1);
  });
  it("likeness to malicious traffic is not called unusual, and unreadable alerts are not 'none'", async () => {
    page(open({ rules: null }, { lines: [line("lightgbm", [score(60, 0.8, true)])] }, { models: NAMES.map(n => model(n, n === "lightgbm" ? null : "not_permitted")) }));
    const now = await screen.findByTestId("lesson-now");
    expect(now).toHaveTextContent("eğitimindeki zararlı trafiğe benzeyen");
    expect(now).toHaveTextContent("okunamadı");
    expect(now).not.toHaveTextContent("üretmedi");
  });
  it("every measured feature beside its usual value; a marked one is not the model's reason", async () => {
    page(open({}, { now: { packets_per_second: 10, remote_hosts: 40, udp_packet_share: 0.9, active_flows: null }, usual: { packets_per_second: 9, remote_hosts: 6, udp_packet_share: 0.1, active_flows: null },
      changed: [{ name: "remote_hosts", value: 40, usual: 6 }, { name: "udp_packet_share", value: 0.9, usual: 0.1 }] }));
    const box = await screen.findByTestId("lesson-changed");
    expect(within(box).getByRole("heading")).toHaveTextContent("Ölçülen trafik özellikleri");
    expect(within(box).getAllByRole("row").slice(1).map(l => l.textContent)).toEqual(["Saniyedeki paket109", "Konuşulan adresbelirgin farklı406", "UDP payıbelirgin farklı%90%10", "Etkin bağlantı——"]);
    expect(box).toHaveTextContent("puanın nedeni olarak okunmaz");
  });
  it("the models beside each other and beside the eight rules, in counts of the server", async () => {
    page(THREE);
    const cells = (id: string, row: string) => [...screen.getByTestId(id).querySelectorAll(`${row} td`)].map(c => c.textContent);
    await screen.findByTestId("lesson-compare");
    expect(cells("compare-models", "[data-model=autoencoder]")).toEqual(["40", "2", "0", "2"]);
    expect(screen.getByTestId("compare-together")).toHaveTextContent("38 ölçüm: 35 ölçümde hepsi eşiğin altında, 0 ölçümde hepsi üstünde, 3 ölçümde ayrıldılar");
    expect(screen.getByTestId("compare-rules").querySelectorAll("[data-rule]")).toHaveLength(8);
    expect(cells("compare-rules", "[data-rule=dns_anomaly]")).toEqual(["3", "puan yoktu", "1 / 3", "1 / 3"]);
    expect(cells("compare-rules", "[data-rule=portscan_behavior]")).toEqual(["0", "—", "—", "—"]);
    expect(screen.getByTestId("lesson-compare")).toHaveTextContent("birinin diğerini doğruladığını göstermez");
  });
  it("alerts that could not be read are not compared", async () => {
    const run = structuredClone(THREE.run); run.rules = null; const own = run.addresses[0]!.compared!; own.rules = null; for (const m of own.models) m.besideRules = null;
    page({ ...THREE, run });
    expect(await screen.findByTestId("lesson-compare")).toHaveTextContent("okunamadı");
    expect(screen.queryByTestId("compare-rules")).toBeNull();
    expect(screen.getByTestId("compare-models").querySelector("[data-model=lightgbm] td:last-child")).toHaveTextContent("—");
  });
  it("the short check: measured, waiting, not met; nothing unmeasured is good", async () => {
    page(THREE);
    const box = await screen.findByTestId("lesson-check"), row = (k: string) => box.querySelector(`[data-check=${k}]`)!;
    expect(box.querySelector("summary")).toHaveTextContent("5 / 8 tamam");
    expect(row("isolation-forest")).toHaveTextContent("Isolation Forest: yeterli puan40 / 30Tamam");
    expect(row("lightgbm")).toHaveTextContent("12 / 30Bekleniyor");
    expect(row("delay")).toHaveTextContent("5,2 sn (en çok 5 sn)Tutmadı");
    expect(row("cpu")).toHaveTextContent("0,012 çekirdek (en çok 1,5 çekirdek)Tamam");
    expect(row("driver")).toHaveTextContent("—Bekleniyor");
    expect(parseLesson({ ...THREE, run: { ...THREE.run, checks: [check("driver", "ok", null, 0)] } })).toBeNull();
  });
  it.each(PHASES.filter(p => p !== "current"))("%s has its own words", async phase => {
    page(open({}, { lines: [line("lightgbm", [gap(60, "sensor_loss")], phase)] }, { models: NAMES.map(n => model(n, null)) }));
    expect(await screen.findByTestId("row-state-lightgbm")).toHaveTextContent(lessonTexts.tr.phases[phase]);
  });
  it("a lost connection: the old values are called old and none is called live", async () => {
    let ok = true;
    page(() => ok ? json(200, THREE) : json(500, {}));
    await screen.findByTestId("row-isolation-forest");
    ok = false;
    await act(() => vi.advanceTimersByTimeAsync(LESSON_POLL_MS * 2));
    expect(await screen.findByTestId("lesson-lost")).toBeInTheDocument();
    expect(screen.getByTestId("row-state-isolation-forest")).toHaveTextContent("Veri gecikiyor");
    expect(screen.queryByTestId("lesson-now")).toBeNull();
  });
  it("keyboard: a moment is chosen on the axis and read for every line; the table has the same numbers", async () => {
    page(THREE);
    const axis = await screen.findByTestId("rows-axis");
    expect(axis).toHaveAttribute("role", "slider");
    fireEvent.keyDown(axis, { key: "End" }); fireEvent.keyDown(axis, { key: "ArrowLeft" });
    expect(screen.getByTestId("rows-read")).toHaveTextContent("Isolation Forest 0,41 · LightGBM paket yok · Autoencoder paket yok · Trafik 9");
    fireEvent.keyDown(axis, { key: "Escape" });
    expect(screen.getByTestId("rows-read")).toHaveAttribute("data-empty");
    fireEvent.click(screen.getByTestId("rows-table"));
    const row = within(document.querySelector<HTMLElement>(".mr-table table")!).getAllByRole("row")[1]!;   // the newest first
    expect(row).toHaveTextContent("0,61"); expect(row).toHaveTextContent("Bazı paketler kaçmıştı.");
  });
  it("no server code reaches a reader", async () => {
    for (const locale of ["tr", "en"] as const) {
      const run = structuredClone(THREE.run) as typeof RUN; run.origin = "new_origin"; run.refused = { autoencoder: "new_reason" } as never; run.rules = [{ detector: "new_rule", from: iso(10), to: iso(20) }];
      const f = stubFetch({ [`GET ${LESSON}`]: () => json(200, { ...THREE, run }) });
      const { unmount } = renderWithSession(<Lesson locale={locale} />, "admin", f as unknown as typeof fetch);
      await screen.findByTestId("lesson-now");
      expect(leaks(screen.getByTestId("lesson"))).toEqual([]);
      unmount();
    }
  });
});

describe("its place on the page", () => {
  const OFF = { schema: "agnobet-shadow-v1", supported: true, edition: "windows", enabled: false, default: "off", effects: "none", memoryLimitMiB: 384, state: "off", reason: null, session: null, latest: [] };
  const all = (role: "admin" | "analyst") => { const f = stubFetch({ [`GET ${SHADOW}`]: () => json(200, OFF), [`GET ${LESSON}`]: () => json(200, HEAD) });
    renderWithSession(<WindowsAi locale="tr" records={null} first={undefined} />, role, f as unknown as typeof fetch); return f; };
  it("an administrator finds it first, beside the recorded analysis and the validation state", async () => {
    all("admin");
    await screen.findByTestId("lesson-models");
    expect(screen.getAllByRole("tab").slice(0, 3).map(t => t.textContent)).toEqual(["Deneysel canlı analiz", "Kayıtlı analiz", "Doğrulama durumu"]);
    expect(screen.getByTestId("tab-lesson")).toHaveAttribute("aria-selected", "true");
  });
  it("an analyst has no such tab, and the browser never asks for it", async () => {
    const f = all("analyst");
    await screen.findByTestId("ai-now");
    expect(screen.queryByTestId("tab-lesson")).toBeNull();
    expect(f.mock.calls.some(c => String(c[0]).includes("/lesson"))).toBe(false);
  });
  it("on the tablet's address it is not there either", async () => {
    vi.doMock("@/lib/tablet-device", () => ({ useTabletDevice: () => true, isTabletAddress: () => true }));
    vi.resetModules();
    const view = await import("./ml-view"), utils = await import("@/test-utils");
    const f = stubFetch({ [`GET ${SHADOW}`]: () => json(200, OFF) });
    utils.renderWithSession(<view.WindowsAi locale="tr" records={null} first={undefined} />, "admin", f as unknown as typeof fetch);
    await waitFor(() => expect(screen.getByTestId("tab-shadow")).toHaveAttribute("aria-selected", "true"));
    expect(screen.queryByTestId("tab-lesson")).toBeNull();
    vi.doUnmock("@/lib/tablet-device");
  });
});

it("both languages have the same words to say", () => {
  const keys = (v: unknown, at = ""): string[] => (typeof v === "object" && v !== null && !Array.isArray(v) ? Object.entries(v).flatMap(([k, x]) => keys(x, `${at}.${k}`)) : [at]);
  expect(keys(lessonTexts.en)).toEqual(keys(lessonTexts.tr));
  expect(lessonPoll).toBeDefined();
});
