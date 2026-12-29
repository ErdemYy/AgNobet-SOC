import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { permitTexts } from "@/i18n/research-permit";
import { TRIALS } from "@/lib/model-trials";
import { CHECKS, parsePermit, RESEARCH } from "@/lib/research-permit";
import { parseShadow, SHADOW } from "@/lib/shadow";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { WindowsAi } from "./ml-view";
import { SHADOW_POLL_MS } from "./shadow-panel";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml", useSearchParams: () => new URLSearchParams(), useRouter: () => ({ push: () => {}, replace: () => {} }) }));

/** The answer of the real side path for a public recording (docs/evidence/master-14). */
const VIEW = (JSON.parse(readFileSync(resolve(process.cwd(), "../../docs/evidence/master-14/live-view.json"), "utf8")) as { view: Record<string, unknown> }).view;
const OFF = { schema: "agnobet-shadow-v1", supported: true, edition: "windows", enabled: false, default: "off", effects: "none", memoryLimitMiB: 384, state: "off", reason: null, session: null, latest: [] };
const UNTIL = "2027-01-05T10:30:00+00:00", MODEL = { family: "isolation_forest", mark: "a1b2c3d4e5f6", until: "2027-01-07T20:59:59+00:00" };
const checks = (over: Record<string, string> = {}) => CHECKS.map(id => ({ id, state: over[id] ?? "met", measured: {} }));
const permit = (over: object = {}) => ({ schema: "agnobet-research-permit-v1", accepted: false, state: "closed", may: null, reason: "no_candidate", model: null,
  checks: checks(Object.fromEntries(CHECKS.map(c => [c, "missing"]))), minutes: [30, 60, 120, 240], measureMinutes: 120, until: null, secondsLeft: null, endedBy: null, measurement: null, ...over });
const READY = permit({ may: "show", reason: null, model: MODEL, checks: checks() });
const LIVE = permit({ state: "open", may: "show", reason: null, model: MODEL, checks: checks(), until: UNTIL, secondsLeft: 1795 });
const TRYING = permit({ state: "measuring", may: "measure", reason: null, model: MODEL, checks: checks({ real_capture: "missing" }), until: UNTIL, secondsLeft: 40, measurement: { sessions: 1, hours: 0.49, queueLost: 0, captureLost: 0 } });

function page(shadow: () => object, { role = "admin", locale = "tr", start, stop }: { role?: "admin" | "analyst"; locale?: string; start?: Route; stop?: Route } = {}) {
  const f = stubFetch({ [`GET ${SHADOW}`]: () => json(200, shadow()), [`GET ${TRIALS}`]: () => json(404, {}), "GET /api/v1/live/snapshot": () => json(404, {}),
    ...(start ? { [`POST ${RESEARCH}/start`]: start } : {}), ...(stop ? { [`POST ${RESEARCH}/stop`]: stop } : {}) });
  renderWithSession(<WindowsAi locale={locale} records={null} first="shadow" />, role, f as unknown as typeof fetch);
  return f;
}
afterEach(() => vi.useRealTimers());

describe("closed", () => {
  it("says why, lists the eleven conditions and offers nothing to press", async () => {
    page(() => ({ ...OFF, research: permit() }));
    const card = await screen.findByTestId("research-card");
    expect(card).toHaveTextContent("0 / 11 koşul tamam");
    expect(screen.getByTestId("research-reason")).toHaveTextContent("hazırlanmış bir araştırma modeli yok");
    expect(within(screen.getByTestId("research-checks")).getAllByRole("listitem")).toHaveLength(11);
    expect(screen.queryByTestId("research-start")).toBeNull();
    expect(screen.queryByTestId("research-band")).toBeNull();
  });
  it("needs the tick and sends the chosen time, the model shown and nothing else", async () => {
    let research: object = READY;
    const sent: unknown[] = [];
    page(() => ({ ...OFF, ...(research === LIVE ? { enabled: true, state: "waiting" } : {}), research }), { start: async (_, init) => { sent.push(JSON.parse(String(init?.body))); research = LIVE; return json(200, { state: "open", until: UNTIL }); } });
    const button = await screen.findByTestId("research-start");
    expect(button).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "2 saat" }));
    fireEvent.click(screen.getByTestId("research-acknowledge"));
    fireEvent.click(button);
    expect(await screen.findByTestId("research-band")).toHaveTextContent("Model bir sonraki izleme oturumunda çalışmaya başlar.");
    expect(sent).toEqual([{ purpose: "show", minutes: 120, model: MODEL.mark, acknowledged: true }]);
    expect(screen.queryByTestId("research-card")).toBeNull();
  });
  it("the one open condition is measured with a permission that shows no scores", async () => {
    const sent: unknown[] = [];
    page(() => ({ ...OFF, research: { ...READY, may: "measure", checks: checks({ real_capture: "missing" }) } }), { start: async (_, init) => { sent.push(JSON.parse(String(init?.body))); return json(409, { error: "research_not_ready" }); } });
    expect(await screen.findByTestId("research-open-form")).toHaveTextContent("puanlar gösterilmez");
    fireEvent.click(screen.getByTestId("research-acknowledge"));
    fireEvent.click(screen.getByTestId("research-start"));
    expect(await screen.findByTestId("research-start-failed")).toHaveTextContent("Açılamadı");
    expect(sent).toEqual([{ purpose: "measure", minutes: 120, model: MODEL.mark, acknowledged: true }]);
    expect(screen.getByTestId("research-start")).toBeDisabled();   // the tick is asked for again
  });
  it("an analyst sees the state and no button", async () => {
    page(() => ({ ...OFF, research: READY }), { role: "analyst" });
    expect(await screen.findByTestId("research-analyst")).toBeInTheDocument();
    expect(screen.queryByTestId("research-start")).toBeNull();
  });
  it("says how it ended", async () => {
    page(() => ({ ...OFF, research: { ...READY, endedBy: "time_ended" } }));
    expect(await screen.findByTestId("research-ended")).toHaveTextContent("Süresi dolunca kendiliğinden kapandı.");
  });
});

describe("open", () => {
  it("one button ends it", async () => {
    let research: object = LIVE;
    const f = page(() => ({ ...(research === LIVE ? VIEW : OFF), research }), { stop: () => { research = { ...READY, endedBy: "switched_off" }; return json(200, { state: "closed" }); } });
    fireEvent.click(await screen.findByTestId("research-stop"));
    expect(await screen.findByTestId("research-ended")).toHaveTextContent("Siz durdurdunuz.");
    expect(screen.queryByTestId("research-band")).toBeNull();
    expect(screen.queryByTestId("live-line")).toBeNull();
    expect(f.mock.calls.filter(c => String(c[0]).endsWith("/stop"))).toHaveLength(1);
  });
  it("the score, the chart and the time left follow the server", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let asked = 0;
    const later = structuredClone(VIEW) as { series: { points: unknown[]; scored: number; windows: number }[] };
    const cut = structuredClone(later);
    for (const l of cut.series) { l.points = l.points.slice(0, 20); l.windows = 20; }
    page(() => asked++ ? { ...later, research: { ...LIVE, secondsLeft: 1700 } } : { ...cut, research: LIVE });
    expect(await screen.findByTestId("research-band")).toHaveTextContent("Kalan süre 29 dk");
    const before = screen.getByTestId("live-facts").textContent;
    await act(() => vi.advanceTimersByTimeAsync(SHADOW_POLL_MS));
    await waitFor(() => expect(screen.getByTestId("research-band")).toHaveTextContent("Kalan süre 28 dk"));
    expect(screen.getByTestId("live-facts").textContent).not.toBe(before);
  });
  it("when the time is over the band, the score and the chart go", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let over = false;
    page(() => over ? { ...OFF, research: { ...READY, endedBy: "time_ended" } } : { ...VIEW, research: LIVE });
    expect(await screen.findByTestId("live-line")).toBeInTheDocument();
    over = true;
    await act(() => vi.advanceTimersByTimeAsync(SHADOW_POLL_MS));
    await waitFor(() => expect(screen.queryByTestId("research-band")).toBeNull());
    expect(screen.queryByTestId("live-line")).toBeNull();
    expect(screen.queryByTestId("trial-chart")).toBeNull();
  });
});

describe("labelled as research", () => {
  it.each([["tr", "Alarm değildir"], ["en", "Not an alarm"]])("the label stands beside every score, for both roles (%s)", async (locale, words) => {
    page(() => ({ ...VIEW, research: LIVE }), { role: "analyst", locale });
    expect(await screen.findByTestId("research-label")).toHaveTextContent(words);
    expect(screen.getByTestId("live-line")).toBeInTheDocument();
    expect(screen.queryByTestId("research-stop")).toBeNull();
  });
  it("wears no alert colour and says no percentage or chance", async () => {
    page(() => ({ ...VIEW, research: LIVE }));
    const band = await screen.findByTestId("research-band");
    expect(band.textContent).not.toMatch(/%/);
    expect(band.innerHTML).not.toMatch(/danger|warning|critical/);
    expect(screen.getByTestId("live-facts").textContent).not.toMatch(/%/);
    const css = readFileSync(resolve(process.cwd(), "src/app/akis.css"), "utf8");
    expect(css.match(/\.rp-band \{[^}]*\}/)![0]).toMatch(/position: sticky/);
  });
  it("both languages have the same texts, and none promises a detection", () => {
    const keys = (v: object): string[] => Object.entries(v).flatMap(([k, x]) => typeof x === "object" ? keys(x as object).map(i => `${k}.${i}`) : [k]);
    expect(keys(permitTexts.en)).toEqual(keys(permitTexts.tr));
    expect(Object.keys(permitTexts.tr.checks)).toEqual([...CHECKS]);
    expect(JSON.stringify(permitTexts).toLowerCase()).not.toMatch(/saldırı tespit|attack detected|güvenli olduğunuz|you are safe/);
  });
});

describe("nothing stands in", () => {
  it("open without a session: no score, no chart, no sample", async () => {
    page(() => ({ ...OFF, enabled: true, state: "waiting", research: LIVE }));
    await screen.findByTestId("research-band");
    expect(screen.queryByTestId("live-line")).toBeNull();
    expect(screen.queryByTestId("trial-chart")).toBeNull();
    expect(screen.getByTestId("ai-no-line")).toBeInTheDocument();
    expect(screen.queryByTestId("ai-live")).toBeNull();   // the band is the headline; nothing below calls the analysis closed
  });
  it("while measuring there is neither a score nor a chart, and the page says so", async () => {
    page(() => ({ ...OFF, enabled: true, state: "running", research: TRYING }));
    expect(await screen.findByTestId("research-measuring")).toHaveTextContent("Puanlar gösterilmez ve saklanmaz. Sayılan süre 29 dk, gereken 60 dk");
    expect(screen.getByTestId("research-band")).toHaveTextContent("bir dakikadan az");
    expect(screen.queryByTestId("live-line")).toBeNull();
  });
});

describe("no address", () => {
  it("neither the live analysis nor the card shows an address, a device name or a file", async () => {
    page(() => ({ ...VIEW, research: LIVE }));
    await screen.findByTestId("live-line");
    for (const fold of document.querySelectorAll("details")) fold.setAttribute("open", "");
    const text = document.body.textContent!;
    expect(text).not.toMatch(/\b\d{1,3}(\.\d{1,3}){3}\b/);
    expect(text).not.toMatch(/\b[0-9a-f]{2}([:-][0-9a-f]{2}){5}\b/i);
    expect(text).not.toMatch(/\.json|\.pcap|[A-Z]:\\/);
    expect(text).not.toContain(MODEL.mark);
  });
});

describe("the contract", () => {
  it("an older server without the permission shows neither card nor band", async () => {
    page(() => OFF);
    await screen.findByTestId("ai-no-line");
    expect(screen.queryByTestId("research-card")).toBeNull();
  });
  it.each<[string, object]>([
    ["another version", { schema: "agnobet-research-permit-v2" }], ["a permission that accepts the model", { accepted: true }],
    ["a missing condition", { checks: checks().slice(1) }], ["a condition by another name", { checks: checks().map((c, i) => i ? c : { ...c, id: "fine" }) }],
    ["open without an end", { state: "open" }], ["closed with time left", { secondsLeft: 5 }], ["a way in without a model", { may: "show" }],
  ])("refuses %s", (_, over) => {
    expect(parsePermit(permit(over))).toBeNull();
    expect(parseShadow({ ...OFF, research: permit(over) })).toBeNull();
  });
});
