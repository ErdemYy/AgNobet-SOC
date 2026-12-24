import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import {
  DETAIL,
  DETAIL_XSS,
  IND_IP,
  IND_XSS,
  LIMITATIONS,
  MATCH_NETWORK_WITHDRAWN,
  MATCH_SUBDOMAIN,
  SHA,
  SOURCE_LAB,
  SOURCE_REVOKED,
  XSS_CLASSIFICATION,
} from "@/lib/intelligence.fixtures";
import { json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { IndicatorDetailView } from "./indicator-detail-view";

vi.mock("next/navigation", () => ({ usePathname: () => `/intelligence/indicators/${IND_IP}` }));

const route = (id: string, r: Route): Record<string, Route> => ({ [`GET /api/v1/intelligence/indicators/${id}`]: r });

function ui(r: Record<string, Route>, { id = IND_IP, locale = "tr", role = "analyst" }: { id?: string; locale?: "tr" | "en"; role?: "admin" | "analyst" } = {}) {
  const f = stubFetch(r);
  const view = renderWithSession(
    <IndicatorDetailView id={id} labels={locale === "en" ? en.intelligence : tr.intelligence} locale={locale} />,
    role,
    f as unknown as typeof fetch,
  );
  return { f, view };
}

describe("IndicatorDetailView", () => {
  it("starts loading without inventing data", () => {
    ui(route(IND_IP, () => new Promise<Response>(() => {})));
    expect(screen.getByTestId("indicator-state")).toHaveAttribute("data-state", "loading");
    expect(screen.queryByTestId("indicator-value")).toBeNull();
  });

  it("renders the header facts with the provider's own confidence value", async () => {
    ui(route(IND_IP, () => json(200, DETAIL)));
    expect(await screen.findByTestId("indicator-header")).toBeInTheDocument();
    expect(screen.getByTestId("indicator-value")).toHaveTextContent("203.0.113.50");
    expect(screen.getByTestId("indicator-value").className).toMatch(/break-all/);
    expect(screen.getByTestId("indicator-type")).toHaveAttribute("data-value", "ipv4");
    expect(screen.getByTestId("indicator-status")).toHaveAttribute("data-value", "active");
    expect(screen.getByTestId("indicator-providers")).toHaveTextContent("AğNöbet laboratory fixture (synthetic)");
    expect(screen.getByTestId("indicator-classification")).toHaveTextContent("botnet_cc");
    expect(screen.getByTestId("indicator-confidence")).toHaveTextContent("90 (sağlayıcının kendi değeri; olasılık değil)");
    expect(screen.getByTestId("indicator-matchable")).toHaveTextContent(tr.intelligence.detail.matchableYes);
    expect(screen.getByTestId("indicator-expires")).toHaveTextContent("2026-12-01 00:00:00 UTC");
    expect(screen.queryByTestId("indicator-not-matchable")).toBeNull();
    expect(within(screen.getByTestId("indicator-header")).getByTestId("intel-lab-badge")).toBeInTheDocument();
    expect(screen.getByTestId("indicator-not-proof")).toHaveTextContent("itibar bağlamıdır");
    expect(screen.getByTestId("indicator-back")).toHaveAttribute("href", "/intelligence#indicators");
  });

  it("flags an indicator that can never be matched and one without a published confidence", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, matchable: false, max_provider_confidence: null, expires_at: null })));
    expect(await screen.findByTestId("indicator-not-matchable")).toHaveTextContent(tr.intelligence.notMatchable);
    expect(screen.getByTestId("indicator-matchable")).toHaveTextContent(tr.intelligence.detail.matchableNo);
    expect(screen.getByTestId("indicator-confidence")).toHaveTextContent(tr.intelligence.detail.confidenceNotPublished);
    expect(screen.getByTestId("indicator-expires")).toHaveTextContent(tr.intelligence.detail.expiresNone);
  });

  it("shows every source with provenance: record id, reference link, confidence with scale, tags, attributes, raw digest", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, sources_detail: [SOURCE_LAB, SOURCE_REVOKED] })));
    await screen.findByTestId("sources-table");
    const rows = screen.getAllByTestId("source-row");
    expect(rows).toHaveLength(2);
    const [lab, revoked] = rows as [HTMLElement, HTMLElement];

    expect(within(lab).getByTestId("source-provider")).toHaveTextContent("AğNöbet laboratory fixture (synthetic)");
    expect(within(lab).getByTestId("source-record-id")).toHaveTextContent("lab-0001");
    const ref = within(lab).getByTestId("source-reference");
    expect(ref).toHaveAttribute("href", "https://example.test/lab/records/lab-0001");
    expect(ref).toHaveAttribute("target", "_blank");
    expect(ref.getAttribute("rel")).toContain("noreferrer");
    expect(ref.getAttribute("rel")).toContain("noopener");
    expect(within(lab).getByTestId("source-confidence")).toHaveTextContent("90 (0-100)");
    expect(within(lab).getByTestId("source-classification")).toHaveTextContent("botnet_cc");
    expect(within(lab).getAllByTestId("source-tag").map((t) => t.textContent)).toEqual(["lab", "c2"]);
    expect(within(lab).getAllByTestId("source-attribute").map((a) => a.textContent)).toEqual(["lab-bot", "443", '{"a":1}']);
    expect(lab.textContent).toContain(SHA.slice(0, 16));
    expect(within(lab).getByTestId("source-status")).toHaveAttribute("data-value", "active");
    expect(within(lab).getByTestId("intel-lab-badge")).toBeInTheDocument();
    expect(lab).toHaveTextContent("2026-11-15 08:00:05 UTC");

    expect(within(revoked).getByTestId("source-status")).toHaveAttribute("data-value", "revoked");
    expect(within(revoked).getByTestId("source-revocation")).toHaveTextContent("false_positive");
    expect(within(revoked).getByTestId("source-confidence")).toHaveTextContent(tr.intelligence.detail.sources.confidenceNotPublished);
    expect(within(revoked).getByTestId("source-no-reference")).toBeInTheDocument();
    expect(within(revoked).queryByTestId("source-reference")).toBeNull();
    expect(revoked).toHaveTextContent("2026-11-10 00:00:00 UTC");
  });

  it("states an unknown confidence scale instead of guessing one", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, sources_detail: [{ ...SOURCE_LAB, confidence_scale: null }] })));
    expect(await screen.findByTestId("source-confidence")).toHaveTextContent(`90 (${tr.intelligence.detail.sources.scaleUnknown})`);
  });

  it("never turns a hostile source reference into a link", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, sources_detail: [{ ...SOURCE_LAB, source_reference: "javascript:alert(1)" }] })));
    await screen.findByTestId("source-row");
    expect(screen.queryByTestId("source-reference")).toBeNull();
    expect(document.querySelector('a[href^="javascript:"]')).toBeNull();
    expect(screen.getByTestId("source-no-reference")).toBeInTheDocument();
  });

  it("renders the timeline in order with localized kind labels", async () => {
    ui(route(IND_IP, () => json(200, DETAIL)));
    await screen.findByTestId("indicator-timeline");
    const entries = screen.getAllByTestId("timeline-entry");
    expect(entries.map((e) => e.getAttribute("data-kind"))).toEqual(["provider_first_seen", "provider_last_seen", "last_fetched", "first_match_recorded", "expires"]);
    expect(entries[0]).toHaveTextContent(tr.intelligence.detail.timeline.kinds.provider_first_seen);
    expect(entries[0]).toHaveTextContent("2026-10-01 00:00:00 UTC");
    expect(entries[0]).toHaveTextContent("AğNöbet laboratory fixture (synthetic)");
    expect(entries[3]).toHaveTextContent(tr.intelligence.detail.timeline.kinds.first_match_recorded);
    expect(entries[3]).not.toHaveTextContent("kaynak:");
  });

  it("keeps an unknown timeline kind as a plain entry rather than dropping it", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, timeline: [{ time: "2026-11-01T00:00:00Z", kind: "something_new", provider_id: null }] })));
    const entry = await screen.findByTestId("timeline-entry");
    expect(entry).toHaveTextContent(tr.intelligence.unknownValue);
    expect(entry).not.toHaveTextContent("something_new");
    expect(entry).toHaveAttribute("data-kind", "something_new");
  });

  it("shows an empty timeline note", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, timeline: [] })));
    expect(await screen.findByTestId("indicator-timeline-empty")).toBeInTheDocument();
  });

  it("shows the localized limitations and the confidence caveat from the server", async () => {
    ui(route(IND_IP, () => json(200, DETAIL)));
    expect(await screen.findByTestId("indicator-limitation")).toHaveTextContent(LIMITATIONS.tr);
    expect(screen.getByTestId("indicator-confidence-note")).toHaveTextContent(LIMITATIONS.confidence_tr);
  });

  it("shows the English limitations in the English locale", async () => {
    ui(route(IND_IP, () => json(200, DETAIL)), { locale: "en" });
    expect(await screen.findByTestId("indicator-limitation")).toHaveTextContent(LIMITATIONS.en);
    expect(screen.getByTestId("indicator-confidence-note")).toHaveTextContent(LIMITATIONS.confidence_en);
    expect(screen.getByTestId("indicator-confidence")).toHaveTextContent("90 (provider's own value; not a probability)");
    expect(screen.getByTestId("indicator-back")).toHaveTextContent("All intelligence");
    expect(screen.getByTestId("indicator-matches-visible")).toHaveTextContent("1 visible matches");
    expect(screen.getAllByTestId("timeline-entry")[0]).toHaveTextContent("Provider first saw it");
  });

  it("lists the scoped recent matches and the visible match count", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, matches_visible: 7, recent_matches: [DETAIL.recent_matches[0], MATCH_SUBDOMAIN, MATCH_NETWORK_WITHDRAWN] })));
    await screen.findByTestId("indicator-matches-table");
    expect(screen.getByTestId("indicator-matches-visible")).toHaveTextContent("7 görünür eşleşme");
    const rows = screen.getAllByTestId("match-row");
    expect(rows).toHaveLength(3);
    expect(within(rows[0]!).getByTestId("match-method")).toHaveAttribute("data-value", "exact");
    expect(within(rows[1]!).getByTestId("match-method")).toHaveAttribute("data-value", "subdomain");
    expect(within(rows[2]!).getByTestId("match-status")).toHaveAttribute("data-value", "withdrawn");
    // The detail page already is about this indicator: no indicator column.
    expect(within(rows[0]!).queryByTestId("match-indicator")).toBeNull();
    expect(within(rows[0]!).getByTestId("match-signal")).toHaveAttribute("href", "/detections");
  });

  it("says so when the viewer can see no matches for the indicator", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, matches_visible: 0, recent_matches: [] })));
    expect(await screen.findByTestId("indicator-matches-empty")).toHaveTextContent(tr.intelligence.detail.matches.none);
    expect(screen.queryByTestId("indicator-matches-table")).toBeNull();
  });

  it("renders hostile feed strings (classification, tags, attributes) as literal text", async () => {
    const { view } = ui(route(IND_XSS, () => json(200, DETAIL_XSS)), { id: IND_XSS });
    await screen.findByTestId("source-row");
    // Header + source classification are the exact hostile string, as text nodes.
    expect(screen.getByTestId("indicator-classification").textContent).toBe(XSS_CLASSIFICATION);
    expect(screen.getByTestId("source-classification").textContent).toBe(XSS_CLASSIFICATION);
    expect(screen.getByTestId("source-tag").textContent).toBe("<script>alert(2)</script>");
    expect(screen.getByTestId("source-attribute").textContent).toBe("<b onmouseover=alert(3)>x</b>");
    expect(view.container.querySelector("img")).toBeNull();
    expect(view.container.querySelector("script")).toBeNull();
    expect(view.container.querySelector("b")).toBeNull();
    expect(view.container.querySelector("[onerror], [onmouseover]")).toBeNull();
  });

  it("treats an invalid id as not found without calling the API", async () => {
    const { f } = ui({}, { id: "not-a-uuid" });
    expect(await screen.findByTestId("indicator-not-found")).toHaveTextContent(tr.intelligence.detail.notFoundTitle);
    expect(f).not.toHaveBeenCalled();
    expect(screen.getByTestId("indicator-back")).toBeInTheDocument();
  });

  it("shows not found for a 404", async () => {
    ui(route(IND_IP, () => json(404, { error: "not_found" })));
    expect(await screen.findByTestId("indicator-not-found")).toBeInTheDocument();
    expect(screen.getByTestId("indicator-state")).toHaveAttribute("data-state", "not_found");
  });

  it("distinguishes an unavailable backend (503) and retries", async () => {
    let n = 0;
    ui(route(IND_IP, () => (++n === 1 ? json(503, { error: "intelligence_unavailable" }) : json(200, DETAIL))));
    expect(await screen.findByTestId("indicator-unavailable")).toHaveTextContent(tr.intelligence.detail.unavailableTitle);
    fireEvent.click(screen.getByTestId("indicator-retry"));
    await waitFor(() => expect(screen.getByTestId("indicator-header")).toBeInTheDocument());
  });

  it("shows a mapped message for other errors and rejects a malformed body", async () => {
    ui(route(IND_IP, () => json(200, { ...DETAIL, limitations: null })));
    expect(await screen.findByTestId("indicator-error")).toHaveTextContent(tr.intelligence.errors.malformed_response);
    expect(screen.queryByTestId("indicator-value")).toBeNull();
  });

  it("treats a telemetry_disabled 503 as unavailable", async () => {
    ui(route(IND_IP, () => json(503, { error: "telemetry_disabled" })));
    expect(await screen.findByTestId("indicator-unavailable")).toBeInTheDocument();
    expect(screen.getByTestId("indicator-retry")).toBeInTheDocument();
  });
});
