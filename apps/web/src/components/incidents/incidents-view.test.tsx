import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { EMPTY_SUMMARY, INCIDENT_ID, INCIDENT_ID_B, ITEM_LAB, ITEM_REAL, SUMMARY } from "@/lib/incidents.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { IncidentsView } from "./incidents-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/incidents" }));

const page = (items: unknown[], total = items.length, offset = 0) => ({ items, total, limit: 25, offset });

function routes(overrides: Record<string, Route> = {}): Record<string, Route> {
  return {
    "GET /api/v1/incidents/summary": () => json(200, SUMMARY),
    "GET /api/v1/incidents": () => json(200, page([ITEM_LAB, ITEM_REAL])),
    ...overrides,
  };
}

function ui(r: Record<string, Route>, { locale = "tr" }: { locale?: "tr" | "en" } = {}) {
  const f = stubFetch(r);
  renderWithSession(<IncidentsView labels={locale === "en" ? en.incidents : tr.incidents} locale={locale} />, "admin", f as unknown as typeof fetch);
  return f;
}

const state = () => screen.getByTestId("incidents-state");
const listCalls = (f: ReturnType<typeof stubFetch>) =>
  f.mock.calls.filter((c) => new URL(String(c[0]), "http://x").pathname === "/api/v1/incidents").map((c) => new URL(String(c[0]), "http://x"));

describe("IncidentsView", () => {
  it("starts in the loading state without inventing any numbers", () => {
    ui(routes({ "GET /api/v1/incidents": () => new Promise<Response>(() => {}), "GET /api/v1/incidents/summary": () => new Promise<Response>(() => {}) }));
    expect(state()).toHaveAttribute("data-state", "loading");
    expect(screen.getByTestId("incidents-loading")).toBeInTheDocument();
    expect(screen.queryByTestId("summary-total")).toBeNull();
    expect(screen.queryByTestId("incident-row")).toBeNull();
  });

  it("renders persisted incidents with real counts, lab badge and heuristic score", async () => {
    ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(2));
    expect(screen.getByTestId("summary-total")).toHaveTextContent("2");
    expect(screen.getByTestId("summary-open")).toHaveTextContent("2");
    expect(screen.getByTestId("summary-assigned-me")).toHaveTextContent("1");
    expect(screen.getByTestId("summary-unassigned")).toHaveTextContent("1");
    expect(screen.getByTestId("summary-lab")).toHaveTextContent("1");
    expect(screen.getByTestId("summary-derived")).toHaveTextContent("1");
    expect(screen.getByTestId("incidents-lab-note")).toHaveTextContent(tr.incidents.labNote);
    expect(screen.getByTestId("incidents-not-compromise")).toHaveTextContent("kanıtı değildir");

    const sev = within(screen.getByTestId("summary-severity")).getAllByRole("listitem");
    expect(sev.map((li) => [li.getAttribute("data-severity"), li.getAttribute("data-count")])).toEqual([
      ["info", "0"], ["low", "0"], ["medium", "1"], ["high", "1"], ["critical", "0"],
    ]);
    expect(screen.getByTestId("correlator-status")).toHaveAttribute("data-state", "idle");
    expect(screen.getAllByTestId("recent-change")).toHaveLength(2);

    const [lab, real] = screen.getAllByTestId("incident-row");
    expect(lab).toHaveAttribute("data-id", INCIDENT_ID);
    expect(lab).toHaveAttribute("data-status", "new");
    expect(lab).toHaveAttribute("data-severity", "high");
    expect(lab).toHaveAttribute("data-origin", "lab_simulation");
    expect(within(lab!).getByTestId("incident-lab")).toBeInTheDocument();
    expect(within(real!).queryByTestId("incident-lab")).toBeNull();
    expect(within(lab!).getByTestId("incident-risk")).toHaveTextContent("77.5 · sezgisel");
    expect(within(lab!).getByTestId("incident-title")).toHaveTextContent(ITEM_LAB.title_tr);
    expect(within(lab!).getByTestId("incident-assignee")).toHaveTextContent(tr.incidents.unassigned);
    expect(within(real!).getByTestId("incident-assignee")).toHaveTextContent("Ana Analist");
    expect(within(lab!).getByTestId("incident-entity-ip")).toHaveTextContent("10.30.0.66");
    expect(within(lab!).getByTestId("incident-signal-count")).toHaveTextContent("3");
    expect(within(lab!).getByTestId("incident-status")).toHaveTextContent("Yeni");
    expect(within(real!).getByTestId("incident-status")).toHaveTextContent("İnceleniyor");
    expect(screen.getByTestId("incidents-page-summary")).toHaveTextContent("1–2 / 2");
  });

  it("links every row to its case page", async () => {
    ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(2));
    const links = screen.getAllByTestId("incident-open");
    expect(links.map((a) => a.getAttribute("href"))).toEqual([`/incidents/${INCIDENT_ID}`, `/incidents/${INCIDENT_ID_B}`]);
  });

  it("shows the empty state (not a fabricated dashboard) when nothing was correlated", async () => {
    ui(routes({ "GET /api/v1/incidents/summary": () => json(200, EMPTY_SUMMARY), "GET /api/v1/incidents": () => json(200, page([])) }));
    expect(await screen.findByTestId("incidents-empty")).toHaveTextContent(tr.incidents.states.emptyTitle);
    expect(screen.getByTestId("summary-total")).toHaveTextContent("0");
    expect(screen.queryByTestId("incidents-lab-note")).toBeNull();
    expect(screen.getByTestId("correlator-status")).toHaveAttribute("data-state", "never_run");
    expect(screen.getByTestId("recent-changes-empty")).toBeInTheDocument();
  });

  it("sends filters to the API, shows the no-match state and resets", async () => {
    const f = ui(
      routes({
        "GET /api/v1/incidents": (url) => (url.searchParams.get("rule") === "dga_to_beacon" ? json(200, page([])) : json(200, page([ITEM_LAB]))),
      }),
    );
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(1));
    expect(screen.getByRole("search")).toHaveAttribute("data-testid", "incidents-filters");

    fireEvent.change(screen.getByTestId("filter-status"), { target: { value: "open" } });
    fireEvent.change(screen.getByTestId("filter-severity"), { target: { value: "critical" } });
    fireEvent.change(screen.getByTestId("filter-assignee"), { target: { value: "unassigned" } });
    fireEvent.change(screen.getByTestId("filter-origin"), { target: { value: "lab_simulation" } });
    fireEvent.change(screen.getByTestId("filter-rule"), { target: { value: "dga_to_beacon" } });
    fireEvent.change(screen.getByTestId("filter-detector"), { target: { value: "beaconing" } });
    fireEvent.change(screen.getByTestId("filter-since"), { target: { value: "2026-02-01T09:00" } });
    fireEvent.change(screen.getByTestId("filter-until"), { target: { value: "2026-02-01T10:30" } });
    fireEvent.change(screen.getByTestId("filter-sort"), { target: { value: "risk_score" } });
    fireEvent.click(screen.getByTestId("filter-apply"));

    expect(await screen.findByTestId("incidents-no-match")).toHaveTextContent(tr.incidents.states.noMatchTitle);
    const last = listCalls(f).at(-1)!;
    expect(last.searchParams.getAll("status")).toEqual(["new", "triaged", "investigating"]);
    expect(last.searchParams.get("severity")).toBe("critical");
    expect(last.searchParams.get("assignee")).toBe("unassigned");
    expect(last.searchParams.get("origin")).toBe("lab_simulation");
    expect(last.searchParams.get("rule")).toBe("dga_to_beacon");
    expect(last.searchParams.get("detector")).toBe("beaconing");
    expect(last.searchParams.get("since")).toBe("2026-02-01T09:00:00Z");
    expect(last.searchParams.get("until")).toBe("2026-02-01T10:30:00Z");
    expect(last.searchParams.get("sort")).toBe("risk_score");
    expect(last.searchParams.get("order")).toBe("desc");
    expect(last.searchParams.get("offset")).toBe("0");

    fireEvent.click(screen.getByTestId("filter-reset"));
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(1));
    const after = listCalls(f).at(-1)!;
    expect(after.searchParams.getAll("status")).toEqual([]);
    expect(after.searchParams.get("rule")).toBeNull();
    expect((screen.getByTestId("filter-rule") as HTMLSelectElement).value).toBe("");
  });

  it("pages with a stable order and no overlapping offsets", async () => {
    const f = ui(
      routes({
        "GET /api/v1/incidents": (url) => json(200, page([ITEM_LAB], 60, Number(url.searchParams.get("offset")))),
      }),
    );
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(1));
    expect(screen.getByTestId("incidents-prev")).toBeDisabled();
    expect(screen.getByTestId("incidents-page-summary")).toHaveTextContent("1–1 / 60");
    fireEvent.click(screen.getByTestId("incidents-next"));
    await waitFor(() => expect(screen.getByTestId("incidents-page-summary")).toHaveTextContent("26–26 / 60"));
    expect(listCalls(f).at(-1)!.searchParams.get("offset")).toBe("25");
    expect(listCalls(f).at(-1)!.searchParams.get("sort")).toBe("last_observed_at");
    fireEvent.click(screen.getByTestId("incidents-next"));
    await waitFor(() => expect(screen.getByTestId("incidents-next")).toBeDisabled());
    fireEvent.click(screen.getByTestId("incidents-prev"));
    await waitFor(() => expect(listCalls(f).at(-1)!.searchParams.get("offset")).toBe("25"));
  });

  it("refreshes on demand", async () => {
    const f = ui(routes());
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(2));
    const before = listCalls(f).length;
    fireEvent.click(screen.getByTestId("incidents-refresh"));
    await waitFor(() => expect(listCalls(f).length).toBe(before + 1));
  });

  it("distinguishes an unavailable backend from other errors and can retry", async () => {
    let calls = 0;
    ui(routes({ "GET /api/v1/incidents": () => (++calls === 1 ? json(503, { error: "incidents_unavailable" }) : json(200, page([ITEM_LAB]))) }));
    expect(await screen.findByTestId("incidents-unavailable")).toHaveTextContent(tr.incidents.states.unavailableTitle);
    fireEvent.click(screen.getByTestId("incidents-retry"));
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(1));
  });

  it("shows a generic error with the mapped message", async () => {
    ui(routes({ "GET /api/v1/incidents": () => json(422, { error: "invalid_time_range" }) }));
    expect(await screen.findByTestId("incidents-error")).toHaveTextContent(tr.incidents.errors.invalid_time_range);
  });

  it("treats a malformed list response as an error, never as an empty list", async () => {
    ui(routes({ "GET /api/v1/incidents": () => json(200, { items: [{ id: "x" }], total: 1, limit: 25, offset: 0 }) }));
    expect(await screen.findByTestId("incidents-error")).toHaveTextContent(tr.incidents.errors.malformed_response);
    expect(screen.queryByTestId("incident-row")).toBeNull();
  });

  it("renders English text for the English locale", async () => {
    ui(routes(), { locale: "en" });
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(2));
    expect(screen.getAllByTestId("incident-title")[0]).toHaveTextContent(ITEM_LAB.title_en);
    expect(screen.getAllByTestId("incident-risk")[0]).toHaveTextContent("77.5 · heuristic");
    expect(screen.getAllByTestId("incident-status")[0]).toHaveTextContent("New");
    expect(screen.getByTestId("incidents-not-compromise")).toHaveTextContent("not proof of compromise");
    expect(screen.getAllByTestId("incident-assignee")[0]).toHaveTextContent("Unassigned");
  });
});

describe("IncidentsView sources", () => {
  it("labels a virtual lab incident as lab_live, keeps the lab badge for synthetic ones and counts sources apart", async () => {
    const labLive = { ...ITEM_REAL, id: "c9999999-9999-4999-8999-999999999999", origin: "lab_live", is_synthetic: false };
    ui(routes({
      "GET /api/v1/incidents/summary": () => json(200, { ...SUMMARY, by_origin: { ...SUMMARY.by_origin, lab_live: 1 } }),
      "GET /api/v1/incidents": () => json(200, page([ITEM_LAB, ITEM_REAL, labLive])),
    }));
    await waitFor(() => expect(screen.getAllByTestId("incident-row")).toHaveLength(3));
    const [lab, real, virtual] = screen.getAllByTestId("incident-row");
    expect(within(lab!).getByTestId("incident-lab")).toBeInTheDocument();
    expect(within(real!).queryByTestId("incident-origin")).toBeNull();
    expect(within(virtual!).getByTestId("incident-origin")).toHaveAttribute("data-value", "lab_live");
    expect(within(virtual!).getByTestId("incident-origin")).toHaveTextContent(tr.incidents.origin.lab_live);
    expect(within(virtual!).queryByTestId("incident-lab")).toBeNull();
    expect(screen.getByTestId("summary-origin-lab_live")).toHaveTextContent("1");
    expect(screen.queryByTestId("summary-origin-live")).toBeNull();
  });
});

describe("incident dictionaries", () => {
  const strings = (v: unknown): string[] => (typeof v === "string" ? [v] : v && typeof v === "object" ? Object.values(v).flatMap(strings) : []);

  it("exist in both languages with the navigation label", () => {
    expect(tr.nav.incidents).toBe("Olaylar");
    expect(en.nav.incidents).toBe("Incidents");
    expect(Object.keys(tr.incidents.status)).toEqual(["new", "triaged", "investigating", "resolved", "closed"]);
    expect(Object.keys(en.incidents.status)).toEqual(Object.keys(tr.incidents.status));
    expect(tr.incidents.dispositions.benign_authorized).toBe("Zararsız – yetkili etkinlik");
    expect(en.incidents.dispositions.benign_authorized).toBe("Benign – authorized activity");
  });

  it("never offers a containment state or claims anything was blocked", () => {
    for (const dict of [tr.incidents, en.incidents]) {
      expect(Object.keys(dict.status)).not.toContain("contained");
      for (const s of strings(dict.status)) expect(s).not.toMatch(/contained|içerildi|izole edildi|engellendi|blocked/i);
    }
    expect(tr.incidents.notCompromise).toMatch(/kanıtı değildir/);
    expect(en.incidents.notCompromise).toMatch(/not proof of compromise/);
  });
});
