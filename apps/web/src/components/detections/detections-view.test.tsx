import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { CATALOG_ADMIN, CATALOG_ANALYST, DETAIL, EMPTY_SUMMARY, SIGNAL_LAB, SIGNAL_REAL, SUMMARY } from "@/lib/detections.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { DetectionsView, looksLikeIp } from "./detections-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/detections" }));

const page = (items: unknown[], total = items.length) => ({ items, total, limit: 25, offset: 0 });

function routes(overrides: Record<string, Route> = {}, role: "admin" | "analyst" = "admin"): Record<string, Route> {
  return {
    "GET /api/v1/detections/summary": () => json(200, SUMMARY),
    "GET /api/v1/detections/detectors": () => json(200, role === "admin" ? CATALOG_ADMIN : CATALOG_ANALYST),
    "GET /api/v1/detections/signals": () => json(200, page([SIGNAL_LAB, SIGNAL_REAL])),
    [`GET /api/v1/detections/signals/${SIGNAL_LAB.id}`]: () => json(200, DETAIL),
    ...overrides,
  };
}

function ui(r: Record<string, Route>, { role = "admin", locale = "tr" }: { role?: "admin" | "analyst"; locale?: "tr" | "en" } = {}) {
  const f = stubFetch(r);
  renderWithSession(<DetectionsView labels={locale === "en" ? en.detections : tr.detections} locale={locale} />, role, f as unknown as typeof fetch);
  return f;
}

const state = () => screen.getByTestId("detections-state");

describe("DetectionsView", () => {
  it("starts in the loading state without inventing any numbers", () => {
    ui(routes({ "GET /api/v1/detections/signals": () => new Promise<Response>(() => {}),
      "GET /api/v1/detections/summary": () => new Promise<Response>(() => {}) }));
    expect(state()).toHaveAttribute("data-state", "loading");
    expect(screen.getByTestId("detections-loading")).toBeInTheDocument();
    expect(screen.queryByTestId("summary-total")).toBeNull();
    expect(screen.queryByTestId("signal-row")).toBeNull();
  });

  it("renders persisted signals with real counts, lab badge and heuristic confidence", async () => {
    ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(2));
    expect(screen.getByTestId("summary-total")).toHaveTextContent("2");
    expect(screen.getByTestId("summary-lab")).toHaveTextContent("1");
    expect(screen.getByTestId("detections-lab-note")).toHaveTextContent(tr.detections.labNote);
    expect(screen.getByTestId("detections-not-incident")).toBeInTheDocument();
    const [lab, real] = screen.getAllByTestId("signal-row");
    expect(within(lab!).getByTestId("signal-lab")).toBeInTheDocument();
    expect(within(real!).queryByTestId("signal-lab")).toBeNull();
    expect(within(lab!).getByTestId("signal-confidence")).toHaveTextContent("0,76 · sezgisel");
    expect(within(lab!).getByTestId("signal-evidence")).toHaveTextContent("80");
    expect(real).toHaveTextContent("10.30.0.99→ 198.51.100.25:9443");
    expect(screen.getByTestId("signals-summary")).toHaveTextContent("1–2 / 2");
    expect(screen.getAllByTestId("detector-card")).toHaveLength(6);
  });

  it("shows the empty state (not a fabricated dashboard) when nothing was detected", async () => {
    ui(routes({ "GET /api/v1/detections/summary": () => json(200, EMPTY_SUMMARY),
      "GET /api/v1/detections/signals": () => json(200, page([])) }));
    expect(await screen.findByTestId("detections-empty")).toHaveTextContent(tr.detections.states.emptyTitle);
    expect(screen.getByTestId("summary-total")).toHaveTextContent("0");
    expect(screen.queryByTestId("detections-lab-note")).toBeNull();
  });

  it("sends filters to the API and shows the no-match state", async () => {
    const f = ui(routes({
      "GET /api/v1/detections/signals": (url) =>
        url.searchParams.get("detector") === "dga" ? json(200, page([])) : json(200, page([SIGNAL_LAB])),
    }));
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(1));
    fireEvent.change(screen.getByTestId("filter-detector"), { target: { value: "dga" } });
    fireEvent.change(screen.getByTestId("filter-since"), { target: { value: "2026-02-01T09:00" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByTestId("detections-no-match")).toHaveTextContent(tr.detections.states.noMatchTitle);
    const last = new URL(String(f.mock.calls.filter((c) => String(c[0]).includes("/signals?")).at(-1)![0]), "http://x");
    expect(last.searchParams.get("detector")).toBe("dga");
    expect(last.searchParams.get("since")).toBe("2026-02-01T09:00:00Z");

    fireEvent.click(screen.getByTestId("filter-reset"));
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(1));
  });

  it("validates the source IP before calling the API", async () => {
    const f = ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(2));
    const before = f.mock.calls.length;
    fireEvent.change(screen.getByTestId("filter-source"), { target: { value: "10.0.0.999; drop" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByText(tr.detections.filters.invalidIp)).toBeInTheDocument();
    expect(f.mock.calls.length).toBe(before);
    expect(looksLikeIp("10.30.0.66")).toBe(true);
    expect(looksLikeIp("fd00:20::10")).toBe(true);
    expect(looksLikeIp("<script>")).toBe(false);
  });

  it("distinguishes an unavailable backend from other errors and can retry", async () => {
    let calls = 0;
    ui(routes({ "GET /api/v1/detections/signals": () => (++calls === 1 ? json(503, { error: "detections_unavailable" }) : json(200, page([SIGNAL_LAB]))) }));
    expect(await screen.findByTestId("detections-unavailable")).toHaveTextContent(tr.detections.states.unavailableTitle);
    fireEvent.click(screen.getByTestId("detections-retry"));
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(1));
  });

  it("shows a generic error with the mapped message", async () => {
    ui(routes({ "GET /api/v1/detections/signals": () => json(422, { error: "invalid_time_range" }) }));
    expect(await screen.findByTestId("detections-error")).toHaveTextContent(tr.detections.errors.invalid_time_range);
  });

  it("opens an explainable detail with conditions, ATT&CK and evidence", async () => {
    ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(2));
    fireEvent.click(within(screen.getAllByTestId("signal-row")[0]!).getByTestId("signal-open"));
    const dialog = await screen.findByRole("dialog");
    await waitFor(() => expect(within(dialog).getByTestId("signal-detail-state")).toHaveAttribute("data-state", "ready"));
    expect(within(dialog).getByTestId("detail-explanation")).toHaveTextContent("40 farklı porta");
    expect(within(dialog).getAllByTestId("detail-condition")).toHaveLength(2);
    expect(within(dialog).getByTestId("detail-mitre")).toHaveTextContent("T1046");
    expect(within(dialog).getByTestId("detail-evidence-count")).toHaveTextContent("toplam 80");
    expect(within(dialog).getByTestId("detail-evidence-row")).toHaveTextContent("conn.log:7");
    expect(within(dialog).getByTestId("detail-provenance")).toHaveTextContent("2026.11.1");
    expect(dialog).toHaveTextContent(tr.detections.labNote);
    expect(within(dialog).getByTestId("detail-provenance")).toHaveTextContent(DETAIL.id);
    expect(within(dialog).getByTestId("detail-evidence-row")).toHaveTextContent(DETAIL.evidence[0]!.record_sha256);
    fireEvent.click(within(dialog).getByRole("button", {name: /Kapat/}));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("explains a missing technique instead of inventing one", async () => {
    const detail = { ...DETAIL, mitre_techniques: [], context: { ...DETAIL.context, mitre: [],
      mitre_note: { en: "No technique: outcome not observable.", tr: "Teknik yok: sonuç gözlemlenemiyor." } } };
    ui(routes({ [`GET /api/v1/detections/signals/${SIGNAL_LAB.id}`]: () => json(200, detail) }));
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(2));
    fireEvent.click(within(screen.getAllByTestId("signal-row")[0]!).getByTestId("signal-open"));
    expect(await screen.findByTestId("detail-mitre-none")).toHaveTextContent("Teknik yok: sonuç gözlemlenemiyor.");
  });

  it("renders English text for the English locale", async () => {
    ui(routes(), { locale: "en" });
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(2));
    expect(screen.getAllByTestId("signal-title")[0]).toHaveTextContent("Possible vertical port scan");
    expect(screen.getAllByTestId("signal-confidence")[0]).toHaveTextContent("heuristic");
    fireEvent.click(within(screen.getAllByTestId("signal-row")[0]!).getByTestId("signal-open"));
    const dialog = await screen.findByRole("dialog");
    await waitFor(() => expect(within(dialog).getByTestId("detail-explanation")).toHaveTextContent("40 distinct ports"));
  });

  it("shows thresholds to admins only (the API omits them for analysts)", async () => {
    ui(routes({}, "analyst"), { role: "analyst" });
    await waitFor(() => expect(screen.getAllByTestId("detector-card")).toHaveLength(6));
    expect(screen.queryByTestId("detector-config")).toBeNull();
  });

  it("admins see the configuration a worker actually ran", async () => {
    ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("detector-card")).toHaveLength(6));
    const configs = screen.getAllByTestId("detector-config");
    expect(configs).toHaveLength(1);
    expect(configs[0]).toHaveTextContent("vertical_min_ports");
    const statuses = screen.getAllByTestId("detector-status");
    expect(statuses.map((c) => c.getAttribute("data-value"))).toEqual(["enabled", ...Array(5).fill("not_deployed")]);
    expect(statuses[1]).toHaveTextContent(tr.detections.catalog.status.not_deployed);
    expect(screen.getByTestId("worker-status")).toHaveAttribute("data-state", "idle");
  });

  it("labels a virtual lab alert as lab_live, never as live, and counts it apart in the summary", async () => {
    const labLive = { ...SIGNAL_REAL, id: "33333333-3333-5333-8333-333333333333", origin: "lab_live", src_ip: "IPv4 · 1a2b3c4d",
      dst_ip: "IPv4 · 5e6f7a8b" };
    ui(routes({
      "GET /api/v1/detections/summary": () => json(200, { ...SUMMARY, total: 3, by_origin: { ...SUMMARY.by_origin, lab_live: 1 } }),
      "GET /api/v1/detections/signals": () => json(200, page([SIGNAL_LAB, SIGNAL_REAL, labLive])),
    }));
    await waitFor(() => expect(screen.getAllByTestId("signal-row")).toHaveLength(3));
    const [lab, real, virtual] = screen.getAllByTestId("signal-row");
    expect(within(virtual!).getByTestId("signal-origin")).toHaveAttribute("data-value", "lab_live");
    expect(within(virtual!).getByTestId("signal-origin")).toHaveTextContent(tr.detections.origin.lab_live);
    expect(within(virtual!).queryByTestId("signal-lab")).toBeNull();          // not a synthetic lab record either
    expect(within(lab!).queryByTestId("signal-origin")).toBeNull();
    expect(within(real!).queryByTestId("signal-origin")).toBeNull();
    expect(screen.getByTestId("summary-origin-lab_live")).toHaveTextContent("1");
    expect(screen.queryByTestId("summary-origin-live")).toBeNull();           // no physical live alert was produced
  });
});
