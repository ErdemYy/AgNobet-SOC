import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { analysisTexts } from "@/i18n/ai-analysis";
import { trialTexts } from "@/i18n/model-trials";
import { parseShadow, SHADOW, type Shadow, type ShadowLine } from "@/lib/shadow";
import { TRIALS } from "@/lib/model-trials";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { LiveLine } from "./live-line";
import { Reasons } from "./reasons";
import { WindowsAi } from "./ml-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/ml", useSearchParams: () => new URLSearchParams(), useRouter: () => ({ push: () => {}, replace: () => {} }) }));

/** What the real side path answered for a public recording (docs/evidence/master-14), not made-up numbers. */
const VIEW = (JSON.parse(readFileSync(resolve(process.cwd(), "../../docs/evidence/master-14/live-view.json"), "utf8")) as { view: Record<string, unknown> }).view;
const real = () => parseShadow(structuredClone(VIEW))!;
const FOREST = "isolation_forest-H-20261224";
/** The same answer as it stood at the last window of the forest's first marked part. */
function atTheMark(): Shadow {
  const data = real(), run = data.run!, line = run.series!.find(l => l.id === FOREST)!, part = line.unusual[0]!, from = Date.parse(line.from);
  const points = line.points.filter(p => from + p.at * 1000 < Date.parse(part.to));
  const cut: ShadowLine = { ...line, points, to: part.to, windows: points.length, scored: points.filter(p => p.score !== null).length, unusual: [part] };
  const latest = structuredClone(run.latest[0]!);
  for (const r of latest.results) if (r.id === FOREST) Object.assign(r, { state: "candidate", reason: "score_over_threshold", score: points.at(-1)!.score, contributions: part.contributions });
  return { ...data, state: "running", run: { ...run, series: [cut], latest: [latest] } };
}
const show = (data: Shadow, locale: "tr" | "en" = "tr") => renderWithSession(<LiveLine data={data} locale={locale} />, "analyst", stubFetch({}));

describe("the live line", () => {
  it("shows every asked fact from the server's answer, and what was different in the last minute", () => {
    show(atTheMark());
    const box = screen.getByTestId("live-line");
    expect(box).toHaveAttribute("data-state", "over");
    expect(screen.getByTestId("live-headline")).toHaveTextContent("Model son bir dakikayı işaretledi");
    expect(box).toHaveTextContent("Bu, saldırı olduğu anlamına gelmez.");
    const facts = screen.getByTestId("live-facts");
    for (const label of Object.values(analysisTexts.tr.facts)) expect(facts).toHaveTextContent(label);
    expect(facts).toHaveTextContent(trialTexts.tr.models.isolation_forest[0]);
    expect(facts).toHaveTextContent("sınır 0,55");
    const said = within(screen.getByTestId("live-reasons")).getAllByRole("listitem");
    expect(said.map(li => li.getAttribute("data-input"))).toEqual(["one_way_peer_share", "inbound_byte_share", "attempts_answered_share_1m"]);
    expect(said[2]).toHaveTextContent("ölçülen %20, olağan %100");   // its usual level never moved: still told
    expect(screen.getByTestId("live-rules")).toBeInTheDocument();
    expect(screen.getByTestId("trial-chart")).toBeInTheDocument();
  });
  it.each(["tr", "en"] as const)("shows no code, id or missing value, and calls the score no probability (%s)", locale => {
    show(atTheMark(), locale);
    const text = screen.getByTestId("live-line").textContent!;
    expect(text).not.toMatch(/[a-z]+_[a-z]+|null|undefined|NaN|H-2026|m13-/);
    expect(text).toContain(analysisTexts[locale].scoreNote);
  });
  it("a finished session says that its result is over; a model is chosen by name", () => {
    show(real());
    expect(screen.getByTestId("live-line")).toHaveTextContent("İzleme bitti.");
    const pick = screen.getByRole("group", { name: "Gösterilen analiz" });
    expect(within(pick).getAllByRole("button")).toHaveLength(4);
    fireEvent.click(within(pick).getByRole("button", { name: new RegExp(trialTexts.tr.models.lightgbm[0]) }));
    expect(screen.getByTestId("live-line")).toHaveAttribute("data-model", expect.stringContaining("lightgbm"));
  });
  it("no score for the last minute: a dash with the reason, no differences", () => {
    const data = atTheMark(), line = data.run!.series![0]!;
    line.points.push({ at: line.points.at(-1)!.at + 10, score: null, reason: "sensor_loss", over: false });
    show(data);
    expect(screen.getByTestId("live-line")).toHaveAttribute("data-state", "none");
    expect(screen.getByTestId("live-facts")).toHaveTextContent("puanı—");
    expect(screen.queryByTestId("live-reasons")).toBeNull();
  });
  it("alerts of the rules that could not be read are not shown as none", () => {
    const data = atTheMark();
    data.run!.series![0]!.besideRules = null; data.run!.rulePeriods = null;
    show(data);
    expect(screen.getByTestId("live-rules")).toHaveTextContent("okunamadı");
    expect(within(screen.getByTestId("live-rules")).queryByRole("definition")).toBeNull();
  });
  it("without a line nothing is drawn", () => {
    const data = real();
    show({ ...data, run: { ...data.run!, series: [] } });
    expect(screen.queryByTestId("live-line")).toBeNull();
  });
});

describe("what was different", () => {
  const one = { name: "new_flow_share", share: 0.5, value: 0.9, usual: 0.2, distance: 4, clear: true };
  it("speaks only of clear, measured differences", () => {
    renderWithSession(<Reasons locale="tr" items={[one, { ...one, name: "udp_packet_share", clear: false }, { ...one, name: "remote_hosts", value: null }]} />, "analyst", stubFetch({}));
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByRole("listitem")).toHaveTextContent("Normalden daha fazla yeni bağlantı görüldü.");
    expect(screen.getByRole("img", { name: "Puandaki artışın %50 kadarı" })).toBeInTheDocument();
  });
  it("says so when nothing stands out, and an unknown input shows no code", () => {
    const { unmount } = renderWithSession(<Reasons locale="en" items={[{ ...one, clear: false }]} />, "analyst", stubFetch({}));
    expect(screen.getByTestId("reasons-none")).toBeInTheDocument();
    unmount();
    renderWithSession(<Reasons locale="en" items={[{ ...one, name: "some_new_input" }]} />, "analyst", stubFetch({}));
    expect(screen.getByRole("listitem").textContent).not.toContain("some_new_input");
  });
});

describe("the page", () => {
  const OFF = { schema: "agnobet-shadow-v1", supported: true, edition: "windows", enabled: false, default: "off", effects: "none", memoryLimitMiB: 384, state: "off", reason: null, session: null, latest: [] };
  const page = (shadow: object) => renderWithSession(<WindowsAi locale="tr" records={null} first="shadow" />, "admin", stubFetch({ [`GET ${SHADOW}`]: () => json(200, shadow), [`GET ${TRIALS}`]: () => json(404, {}), "GET /api/v1/live/snapshot": () => json(404, {}) }) as unknown as typeof fetch);
  it("live analysis off: the reason and the way to a recording, but no chart and no number", async () => {
    page(OFF);
    expect(await screen.findByTestId("ai-no-line")).toHaveTextContent("Puan olmadığı için grafik de yok.");
    expect(screen.getByTestId("ai-origin")).toHaveAttribute("data-origin", "live");
    expect(screen.queryByTestId("live-line")).toBeNull();
    expect(screen.queryByTestId("trial-chart")).toBeNull();
    // the way there works again after coming back, though the address still ends with #recorded
    window.location.hash = "#recorded";
    await waitFor(() => expect(screen.getByTestId("tab-recorded")).toHaveAttribute("aria-selected", "true"));
    fireEvent.click(screen.getByTestId("tab-shadow"));
    fireEvent.click(await screen.findByRole("link", { name: "Kayıtlı analizi aç" }));
    expect(screen.getByTestId("tab-recorded")).toHaveAttribute("aria-selected", "true");
    await act(() => new Promise(done => setTimeout(done, 20)));   // the address follows the click a moment later
    window.history.replaceState(null, "", window.location.pathname);
  });
  it("live and recorded analysis stand in separate places and each names its source", async () => {
    page(VIEW);
    expect(await screen.findByTestId("live-line")).toBeInTheDocument();
    expect(screen.getByTestId("ai-origin")).toHaveTextContent("Canlı ağ Uyarı üretmez");
    fireEvent.click(screen.getByTestId("tab-recorded"));
    await waitFor(() => expect(screen.getByTestId("ai-origin")).toHaveTextContent("Kayıtlı trafik · Gerçek model analizi Şu anki trafiğiniz değil"));
    expect(screen.queryByTestId("live-line")).toBeNull();
  });
});

describe("the contract", () => {
  const change = (f: (v: Record<string, never>) => void) => { const v = structuredClone(VIEW) as Record<string, never>; f(v); return parseShadow(v); };
  it("an older server without the line is still read", () => {
    expect(change(v => { delete v.series; delete v.rulePeriods; delete v.resources; })?.run?.series).toBeUndefined();
  });
  it.each<[string, (v: never) => void]>([
    ["a missing score without its reason", (v: { series: ShadowLine[] }) => { v.series[0]!.points[0] = { at: 0, score: null, reason: null, over: false }; }],
    ["a share above the whole", (v: { series: ShadowLine[] }) => { v.series.find(l => l.unusual.length)!.unusual[0]!.contributions[0]!.share = 1.5; }],
    ["a time that is none", (v: { series: ShadowLine[] }) => { v.series[0]!.from = "yesterday"; }],
    ["a rule period without a rule", (v: { rulePeriods: unknown[] }) => { v.rulePeriods = [{ from: "2026-01-01T00:00:00Z", to: "2026-01-01T00:00:10Z" }]; }],
  ] as [string, (v: never) => void][])("refuses %s", (_, f) => expect(change(f as never)).toBeNull());
  it("both languages have the same texts, and none calls the score a chance of an attack", () => {
    const keys = (v: object): string[] => Object.entries(v).flatMap(([k, x]) => typeof x === "object" && !Array.isArray(x) ? keys(x as object).map(i => `${k}.${i}`) : [k]);
    expect(keys(analysisTexts.en)).toEqual(keys(analysisTexts.tr));
    expect(Object.keys(analysisTexts.tr.inputNames).sort()).toEqual(Object.keys(trialTexts.tr.ways).sort());
    expect(JSON.stringify(analysisTexts).toLowerCase()).not.toMatch(/saldırı olasılığı|attack probability|saldırı tespit|attack detected/);
  });
});
