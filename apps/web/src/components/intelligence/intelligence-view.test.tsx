import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import {
  INDICATOR_TYPES,
  MATCH_FIELDS,
  MATCH_METHODS,
  PROVIDER_STATUSES,
  REFRESH_STATUSES,
  SOURCE_STATUSES,
} from "@/lib/intelligence";
import {
  EMPTY_SUMMARY,
  forAnalyst,
  IND_DOMAIN,
  IND_IP,
  indicatorPage,
  INDICATOR_DOMAIN,
  INDICATOR_IP,
  INDICATOR_UNMATCHABLE,
  INDICATOR_XSS,
  MATCH_A,
  MATCH_ITEM,
  MATCH_NETWORK_WITHDRAWN,
  MATCH_SUBDOMAIN,
  matchPage,
  PROVIDER_DISABLED,
  PROVIDER_FEODO,
  PROVIDER_LAB,
  PROVIDER_OTX,
  PROVIDERS_ADMIN,
  PROVIDERS_ANALYST,
  provider_detail,
  REFRESH_FAILED,
  REFRESH_OK,
  REFRESH_QUEUED,
  SHA,
  SIGNAL_ID,
  SUMMARY,
  VULN_KNOWN,
  VULN_UNKNOWN,
  vulnPage,
  XSS_CLASSIFICATION,
} from "@/lib/intelligence.fixtures";
import { headerOf, json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { IntelligenceView } from "./intelligence-view";

vi.mock("next/navigation", () => ({ usePathname: () => "/intelligence" }));

const P = "/api/v1/intelligence";

afterEach(() => {
  window.history.replaceState(null, "", window.location.pathname);
});

function routes(overrides: Record<string, Route> = {}, role: "admin" | "analyst" = "admin"): Record<string, Route> {
  return {
    [`GET ${P}/summary`]: () => json(200, SUMMARY),
    [`GET ${P}/providers`]: () => json(200, role === "admin" ? PROVIDERS_ADMIN : PROVIDERS_ANALYST),
    [`GET ${P}/indicators`]: () => json(200, indicatorPage([INDICATOR_IP, INDICATOR_DOMAIN, INDICATOR_UNMATCHABLE])),
    [`GET ${P}/matches`]: () => json(200, matchPage([MATCH_ITEM, MATCH_SUBDOMAIN, MATCH_NETWORK_WITHDRAWN])),
    [`GET ${P}/vulnerabilities`]: () => json(200, vulnPage([VULN_KNOWN, VULN_UNKNOWN], 2)),
    ...overrides,
  };
}

function ui(r: Record<string, Route>, { role = "admin", locale = "tr" }: { role?: "admin" | "analyst"; locale?: "tr" | "en" } = {}) {
  const f = stubFetch(r);
  const view = renderWithSession(<IntelligenceView labels={locale === "en" ? en.intelligence : tr.intelligence} />, role, f as unknown as typeof fetch);
  return { f, view };
}

const calls = (f: ReturnType<typeof stubFetch>, path: string, method = "GET") =>
  f.mock.calls
    .filter((c) => (c[1]?.method ?? "GET").toUpperCase() === method && new URL(String(c[0]), "http://x").pathname === path)
    .map((c) => new URL(String(c[0]), "http://x"));

const openTab = async (id: string) => {
  fireEvent.click(screen.getByTestId(`intel-tab-${id}`));
  await waitFor(() => expect(screen.getByTestId("intel-panel")).toHaveAttribute("data-panel", id));
};

describe("Overview", () => {
  it("starts loading without inventing numbers, then shows the real summary", async () => {
    ui(routes({ [`GET ${P}/summary`]: () => new Promise<Response>(() => {}) }));
    expect(screen.getByTestId("intel-loading")).toBeInTheDocument();
    expect(screen.queryByTestId("summary-active-indicators")).toBeNull();
  });

  it("renders summary figures, provider health, stale warning, lab note and recent matches", async () => {
    ui(routes());
    expect(await screen.findByTestId("intel-summary")).toBeInTheDocument();
    expect(screen.getByTestId("summary-active-indicators")).toHaveTextContent("18");
    expect(screen.getByTestId("summary-matches")).toHaveTextContent("2");
    expect(screen.getByTestId("summary-signals")).toHaveTextContent("1");
    expect(screen.getByTestId("summary-vulns")).toHaveTextContent("1200");
    expect(screen.getByTestId("summary-last-update")).toHaveTextContent("2026-11-15 08:00:05 UTC");

    const health = within(screen.getByTestId("provider-health")).getAllByRole("listitem");
    expect(health.map((li) => [li.getAttribute("data-status"), li.getAttribute("data-count")])).toEqual([
      ["unconfigured", "1"], ["configured", "0"], ["healthy", "2"], ["degraded", "1"], ["failed", "0"], ["disabled", "1"],
    ]);

    expect(screen.getByTestId("intel-stale-warning")).toHaveTextContent("abuse.ch ThreatFox (IOCs)");
    expect(screen.getByTestId("intel-stale-warning")).toHaveTextContent("2026-10-01 08:00:00 UTC");
    expect(screen.getByTestId("intel-lab-note")).toHaveTextContent(tr.intelligence.labNote);
    expect(screen.getByTestId("intel-not-proof")).toHaveTextContent("itibar bağlamıdır");
    expect(screen.getByTestId("intel-not-proof")).toHaveTextContent("hiçbir şeyi engellemez");
    expect(screen.queryByTestId("intel-empty-hint")).toBeNull();

    const recent = screen.getAllByTestId("recent-match");
    expect(recent).toHaveLength(2);
    expect(within(recent[0]!).getByTestId("match-method")).toHaveAttribute("data-value", "exact");
    expect(within(recent[1]!).getByTestId("match-method")).toHaveAttribute("data-value", "subdomain");
    expect(within(recent[1]!).getByTestId("match-method")).not.toHaveTextContent(tr.intelligence.matches.methods.exact);
    expect(within(recent[1]!).getByTestId("recent-match-indicator")).toHaveAttribute("href", `/intelligence/indicators/${IND_DOMAIN}`);
  });

  it("shows no lab note, no stale warning and the refresh hint when nothing has been fetched", async () => {
    ui(routes({ [`GET ${P}/summary`]: () => json(200, EMPTY_SUMMARY), [`GET ${P}/providers`]: () => json(200, { items: [PROVIDER_OTX, PROVIDER_DISABLED] }) }));
    expect(await screen.findByTestId("summary-active-indicators")).toHaveTextContent("0");
    expect(screen.getByTestId("summary-last-update")).toHaveTextContent(tr.intelligence.never);
    expect(screen.queryByTestId("intel-stale-warning")).toBeNull();
    expect(screen.queryByTestId("intel-lab-note")).toBeNull();
    expect(screen.getByTestId("intel-empty-hint")).toHaveTextContent("uv run agnobet-intel refresh --all");
    expect(screen.getByTestId("recent-matches-empty")).toBeInTheDocument();
    expect(screen.getByTestId("summary-by-type-empty")).toBeInTheDocument();
  });

  it("shows the lab note for synthetic matches even when no synthetic provider is enabled", async () => {
    ui(routes({ [`GET ${P}/providers`]: () => json(200, { items: [{ ...PROVIDER_LAB, enabled: false, status: "disabled" }] }) }));
    expect(await screen.findByTestId("intel-lab-note")).toBeInTheDocument();
  });

  it("shows no lab note when neither the providers nor the recent matches are synthetic", async () => {
    ui(
      routes({
        [`GET ${P}/summary`]: () => json(200, { ...SUMMARY, recent_matches: [MATCH_NETWORK_WITHDRAWN] }),
        [`GET ${P}/providers`]: () => json(200, { items: [PROVIDER_FEODO] }),
      }),
    );
    await screen.findByTestId("intel-summary");
    await waitFor(() => expect(screen.getAllByTestId("recent-match")).toHaveLength(1));
    expect(screen.queryByTestId("intel-lab-note")).toBeNull();
  });

  it("reports an unavailable backend and recovers on retry", async () => {
    let n = 0;
    ui(routes({ [`GET ${P}/summary`]: () => (++n === 1 ? json(503, { error: "intelligence_unavailable" }) : json(200, SUMMARY)) }));
    expect(await screen.findByTestId("intel-unavailable")).toHaveTextContent(tr.intelligence.providers.states.unavailableTitle);
    fireEvent.click(screen.getByTestId("intel-retry"));
    expect(await screen.findByTestId("intel-summary")).toBeInTheDocument();
  });

  it("treats a malformed summary as an error, never as zeros", async () => {
    ui(routes({ [`GET ${P}/summary`]: () => json(200, { indicators_total: 1 }) }));
    expect(await screen.findByTestId("intel-error")).toHaveTextContent(tr.intelligence.errors.malformed_response);
    expect(screen.queryByTestId("summary-active-indicators")).toBeNull();
  });

  it("jumps to the matches section from the recent-matches link", async () => {
    ui(routes());
    fireEvent.click(await screen.findByTestId("intel-view-matches"));
    expect(await screen.findByTestId("matches-table")).toBeInTheDocument();
  });
});

describe("Tabs", () => {
  it("uses tablist semantics with a labelled tabpanel", async () => {
    ui(routes());
    const list = screen.getByRole("tablist");
    expect(list).toHaveAccessibleName(tr.intelligence.tabs.label);
    const tabs = within(list).getAllByRole("tab");
    expect(tabs.map((t) => t.getAttribute("data-testid"))).toEqual([
      "intel-tab-overview", "intel-tab-providers", "intel-tab-indicators", "intel-tab-matches", "intel-tab-vulnerabilities",
    ]);
    expect(tabs.map((t) => t.getAttribute("aria-selected"))).toEqual(["true", "false", "false", "false", "false"]);
    expect(tabs.map((t) => t.getAttribute("tabindex"))).toEqual(["0", "-1", "-1", "-1", "-1"]);
    const panel = screen.getByRole("tabpanel");
    expect(panel).toHaveAttribute("aria-labelledby", "intel-tab-overview");
    expect(tabs[0]).toHaveAttribute("aria-controls", panel.id);
    await screen.findByTestId("intel-summary");
  });

  it("moves with the arrow, Home and End keys and wraps around", async () => {
    ui(routes());
    await screen.findByTestId("intel-summary");
    const overview = screen.getByTestId("intel-tab-overview");
    overview.focus();
    fireEvent.keyDown(overview, { key: "ArrowRight" });
    expect(screen.getByTestId("intel-tab-providers")).toHaveAttribute("aria-selected", "true");
    expect(document.activeElement).toBe(screen.getByTestId("intel-tab-providers"));
    fireEvent.keyDown(screen.getByTestId("intel-tab-providers"), { key: "End" });
    expect(screen.getByTestId("intel-tab-vulnerabilities")).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByTestId("intel-tab-vulnerabilities"), { key: "ArrowRight" });
    expect(screen.getByTestId("intel-tab-overview")).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByTestId("intel-tab-overview"), { key: "ArrowLeft" });
    expect(screen.getByTestId("intel-tab-vulnerabilities")).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(screen.getByTestId("intel-tab-vulnerabilities"), { key: "Home" });
    expect(screen.getByTestId("intel-tab-overview")).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveAttribute("aria-labelledby", "intel-tab-overview");
  });

  it("opens the section named in the URL hash and keeps the hash in sync", async () => {
    window.history.replaceState(null, "", "#indicators");
    ui(routes());
    expect(await screen.findByTestId("indicators-table")).toBeInTheDocument();
    expect(screen.getByTestId("intel-tab-indicators")).toHaveAttribute("aria-selected", "true");
    fireEvent.click(screen.getByTestId("intel-tab-matches"));
    expect(window.location.hash).toBe("#matches");
  });

  it("ignores an unknown hash", async () => {
    window.history.replaceState(null, "", "#nonsense");
    ui(routes());
    expect(await screen.findByTestId("intel-summary")).toBeInTheDocument();
    expect(screen.getByTestId("intel-tab-overview")).toHaveAttribute("aria-selected", "true");
  });
});

describe("Providers", () => {
  it("lists every provider with status, license, terms link and badges", async () => {
    ui(routes());
    await openTab("providers");
    await screen.findByTestId("providers-table");
    const rows = screen.getAllByTestId("provider-row");
    expect(rows.map((r) => [r.getAttribute("data-id"), r.getAttribute("data-status")])).toEqual([
      ["abusech-feodo", "healthy"], ["alienvault-otx", "unconfigured"], ["lab-fixture", "healthy"], ["cisa-kev", "disabled"], ["abusech-threatfox", "degraded"],
    ]);

    const feodo = rows[0]!;
    expect(within(feodo).getByTestId("provider-name")).toHaveTextContent("abuse.ch Feodo Tracker");
    expect(within(feodo).getByTestId("provider-license")).toHaveTextContent("CC0");
    const terms = within(feodo).getByTestId("provider-terms");
    expect(terms).toHaveAttribute("href", "https://abuse.ch/terms-of-use/");
    expect(terms).toHaveAttribute("target", "_blank");
    expect(terms.getAttribute("rel")).toContain("noreferrer");
    expect(terms.getAttribute("rel")).toContain("noopener");
    expect(within(feodo).getByTestId("provider-indicator-count")).toHaveTextContent("12");
    expect(within(feodo).queryByTestId("provider-stale")).toBeNull();
    expect(within(feodo).queryByTestId("intel-lab-badge")).toBeNull();

    expect(within(rows[2]!).getByTestId("intel-lab-badge")).toBeInTheDocument();
    expect(within(rows[4]!).getByTestId("provider-stale")).toBeInTheDocument();
    expect(within(rows[3]!).getByTestId("provider-hint")).toHaveTextContent(tr.intelligence.providers.disabledHint);
    expect(within(rows[0]!).getByTestId("provider-last-success")).toHaveTextContent("2026-11-15 08:00:05 UTC");
    expect(within(rows[1]!).getByTestId("provider-last-success")).toHaveTextContent(tr.intelligence.never);
  });

  it("tells the admin which environment variable an unconfigured provider needs", async () => {
    ui(routes());
    await openTab("providers");
    const otx = (await screen.findAllByTestId("provider-row"))[1]!;
    expect(within(otx).getByTestId("provider-hint")).toHaveTextContent("AGNOBET_INTEL_OTX_API_KEY");
    expect(within(otx).getByTestId("provider-hint")).toHaveTextContent("AGNOBET_INTEL_ABUSECH_AUTH_KEY");
    expect(within(otx).getByTestId("provider-detail")).toHaveTextContent("missing_api_key");
    expect(within(otx).queryByTestId("provider-refresh")).toBeNull();
  });

  it("offers Refresh only for enabled and configured providers (admin)", async () => {
    ui(routes());
    await openTab("providers");
    const rows = await screen.findAllByTestId("provider-row");
    const withButton = rows.filter((r) => within(r).queryByTestId("provider-refresh") !== null).map((r) => r.getAttribute("data-id"));
    expect(withButton).toEqual(["abusech-feodo", "lab-fixture", "abusech-threatfox"]);
    expect(screen.getAllByTestId("provider-history-toggle")).toHaveLength(5);
    expect(screen.queryByTestId("providers-admin-note")).toBeNull();
  });

  it("gives analysts no refresh, no history and an explanation; the server sends no admin fields", async () => {
    const { f } = ui(routes({}, "analyst"), { role: "analyst" });
    await openTab("providers");
    await screen.findByTestId("providers-table");
    expect(screen.queryByTestId("provider-refresh")).toBeNull();
    expect(screen.queryByTestId("provider-history-toggle")).toBeNull();
    expect(screen.getByTestId("providers-admin-note")).toHaveTextContent(tr.intelligence.providers.adminOnly);
    expect(screen.getAllByTestId("provider-row")).toHaveLength(5);
    expect(calls(f, `${P}/providers/abusech-feodo`)).toHaveLength(0);
  });

  it("hides the admin controls when the server withheld the admin fields, whatever the client role says", async () => {
    ui(routes({ [`GET ${P}/providers`]: () => json(200, { items: [forAnalyst(PROVIDER_FEODO)] }) }), { role: "admin" });
    await openTab("providers");
    await screen.findByTestId("providers-table");
    expect(screen.queryByTestId("provider-refresh")).toBeNull();
    expect(screen.queryByTestId("provider-history-toggle")).toBeNull();
  });

  it("queues a refresh with the CSRF token, says it only queued, and reloads the history", async () => {
    let history: unknown[] = [REFRESH_OK];
    const { f } = ui(
      routes({
        [`POST ${P}/providers/abusech-feodo/refresh`]: () => {
          history = [REFRESH_QUEUED, REFRESH_OK];
          return json(202, { refresh_id: REFRESH_QUEUED.id, provider_id: "abusech-feodo", status: "queued" });
        },
        [`GET ${P}/providers/abusech-feodo`]: () => json(200, provider_detail(PROVIDER_FEODO, history)),
      }),
    );
    await openTab("providers");
    const row = (await screen.findAllByTestId("provider-row"))[0]!;
    fireEvent.click(within(row).getByTestId("provider-refresh"));

    const result = await screen.findByTestId("refresh-result");
    expect(result).toHaveTextContent("Kuyruğa alındı");
    expect(result).toHaveTextContent("agnobet-intel run / refresh");
    expect(result).toHaveTextContent("henüz çalıştırılmadı");
    expect(screen.getByTestId("refresh-live")).toHaveAttribute("aria-live", "polite");
    expect(screen.getByTestId("refresh-live")).toContainElement(result);

    const posts = f.mock.calls.filter((c) => (c[1]?.method ?? "GET") === "POST");
    expect(posts).toHaveLength(1);
    expect(String(posts[0]![0])).toBe(`${P}/providers/abusech-feodo/refresh`);
    expect(headerOf(posts[0]![1], "X-CSRF-Token")).toBe("csrf-admin");
    expect(posts[0]![1]?.body).toBeNull();

    const rows = await screen.findAllByTestId("refresh-row");
    expect(rows.map((r) => r.getAttribute("data-status"))).toEqual(["queued", "success"]);
    expect(within(rows[0]!).getByTestId("refresh-status")).toHaveTextContent(tr.intelligence.providers.refreshStatus.queued);
    expect(screen.getByTestId("provider-history")).toHaveAttribute("data-provider", "abusech-feodo");
  });

  it.each([
    ["provider_disabled", 409],
    ["provider_unconfigured", 409],
    ["refresh_in_progress", 409],
    ["forbidden", 403],
    ["not_found", 404],
  ] as const)("shows a specific message for %s", async (code, status) => {
    ui(
      routes({
        [`POST ${P}/providers/abusech-feodo/refresh`]: () => json(status, { error: code }),
        [`GET ${P}/providers/abusech-feodo`]: () => json(200, provider_detail(PROVIDER_FEODO, [REFRESH_QUEUED])),
      }),
    );
    await openTab("providers");
    const row = (await screen.findAllByTestId("provider-row"))[0]!;
    fireEvent.click(within(row).getByTestId("provider-refresh"));
    const result = await screen.findByTestId("refresh-result");
    expect(result).toHaveTextContent((tr.intelligence.errors as Record<string, string>)[code]!);
    expect(result).toHaveAttribute("data-tone", "danger");
    expect(result).toHaveAttribute("role", "alert");
    expect(screen.queryByText(/Kuyruğa alındı/)).toBeNull();
  });

  it("shows the in-flight job when a refresh is already running", async () => {
    ui(
      routes({
        [`POST ${P}/providers/abusech-feodo/refresh`]: () => json(409, { error: "refresh_in_progress" }),
        [`GET ${P}/providers/abusech-feodo`]: () => json(200, provider_detail(PROVIDER_FEODO, [REFRESH_QUEUED])),
      }),
    );
    await openTab("providers");
    fireEvent.click(within((await screen.findAllByTestId("provider-row"))[0]!).getByTestId("provider-refresh"));
    expect(await screen.findAllByTestId("refresh-row")).toHaveLength(1);
  });

  it("shows the network failure of a refresh request, never a fake success", async () => {
    ui(routes({ [`POST ${P}/providers/abusech-feodo/refresh`]: () => json(500, { error: "weird" }) }));
    await openTab("providers");
    fireEvent.click(within((await screen.findAllByTestId("provider-row"))[0]!).getByTestId("provider-refresh"));
    expect(await screen.findByTestId("refresh-result")).toHaveTextContent(tr.intelligence.errors.unknown);
    expect(screen.queryByTestId("provider-history")).toBeNull();
  });

  it("expands the refresh history with counts, error codes and rejections", async () => {
    ui(routes({ [`GET ${P}/providers/abusech-feodo`]: () => json(200, provider_detail(PROVIDER_FEODO, [REFRESH_OK, REFRESH_FAILED])) }));
    await openTab("providers");
    const row = (await screen.findAllByTestId("provider-row"))[0]!;
    const toggle = within(row).getByTestId("provider-history-toggle");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");

    const rows = await screen.findAllByTestId("refresh-row");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByTestId("refresh-counts")).toHaveTextContent("okunan 14 · kabul 12 · ret 2 · yeni 10 · güncellenen 2 · süresi dolan 1 · iptal 0");
    expect(within(rows[0]!).getByTestId("refresh-rejections")).toHaveTextContent("invalid_ip: 1, bogon: 1");
    expect(within(rows[1]!).getByTestId("refresh-error")).toHaveTextContent("rate_limited");
    expect(within(rows[1]!).getByTestId("refresh-status")).toHaveAttribute("data-value", "failed");

    fireEvent.click(toggle);
    expect(screen.queryByTestId("provider-history")).toBeNull();
  });

  it("explains an empty history and a failed history load", async () => {
    let n = 0;
    ui(routes({ [`GET ${P}/providers/abusech-feodo`]: () => (++n === 1 ? json(500, { error: "oops" }) : json(200, provider_detail(PROVIDER_FEODO, []))) }));
    await openTab("providers");
    fireEvent.click(within((await screen.findAllByTestId("provider-row"))[0]!).getByTestId("provider-history-toggle"));
    expect(await screen.findByTestId("provider-history-error")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("provider-history-retry"));
    expect(await screen.findByTestId("provider-history-empty")).toHaveTextContent(tr.intelligence.providers.historyEmpty);
  });

  it("shows the empty state with the command to fetch the feeds", async () => {
    ui(routes({ [`GET ${P}/providers`]: () => json(200, { items: [] }) }));
    await openTab("providers");
    expect(await screen.findByTestId("providers-empty")).toHaveTextContent("uv run agnobet-intel refresh --all");
  });

  it("distinguishes an unavailable backend and retries", async () => {
    let n = 0;
    ui(routes({ [`GET ${P}/providers`]: () => (++n === 1 ? json(503, { error: "intelligence_unavailable" }) : json(200, PROVIDERS_ADMIN)) }));
    await openTab("providers");
    expect(await screen.findByTestId("providers-unavailable")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("providers-retry"));
    expect(await screen.findByTestId("providers-table")).toBeInTheDocument();
  });
});

describe("Indicator explorer", () => {
  it("renders rows with type, value, providers, confidence, classification, expiry and status", async () => {
    ui(routes());
    await openTab("indicators");
    await screen.findByTestId("indicators-table");
    const rows = screen.getAllByTestId("indicator-row");
    expect(rows).toHaveLength(3);
    const [ip, domain, hash] = rows as [HTMLElement, HTMLElement, HTMLElement];
    expect(ip).toHaveAttribute("data-id", IND_IP);
    expect(within(ip).getByTestId("indicator-type")).toHaveTextContent("IPv4");
    expect(within(ip).getByTestId("indicator-value")).toHaveTextContent("203.0.113.50");
    expect(within(ip).getByTestId("indicator-value").className).toMatch(/break-all/);
    expect(within(ip).getByTestId("indicator-confidence")).toHaveTextContent("90 (sağlayıcının kendi değeri)");
    expect(within(ip).getByTestId("indicator-confidence")).not.toHaveTextContent("%");
    expect(within(ip).getByTestId("indicator-classification")).toHaveTextContent("botnet_cc");
    expect(within(ip).getByTestId("indicator-status")).toHaveAttribute("data-value", "active");
    expect(within(ip).getByTestId("indicator-expires")).toHaveTextContent("2026-12-01 00:00:00 UTC");
    expect(within(ip).queryByTestId("indicator-not-matchable")).toBeNull();

    expect(within(domain).getByTestId("indicator-confidence")).toHaveTextContent(tr.intelligence.indicators.confidenceNotPublished);
    expect(within(domain).getByTestId("indicator-expires")).toHaveTextContent(tr.intelligence.indicators.expiresNone);
    expect(within(domain).getByTestId("indicator-providers")).toHaveTextContent("AğNöbet laboratory fixture (synthetic), lab-fixture-b");

    expect(within(hash).getByTestId("indicator-not-matchable")).toHaveTextContent(tr.intelligence.notMatchable);
    expect(within(hash).getByTestId("indicator-status")).toHaveAttribute("data-value", "inactive");
    expect(screen.getAllByTestId("indicator-open").map((a) => a.getAttribute("href"))).toEqual([
      `/intelligence/indicators/${IND_IP}`, `/intelligence/indicators/${INDICATOR_DOMAIN.id}`, `/intelligence/indicators/${INDICATOR_UNMATCHABLE.id}`,
    ]);
    expect(screen.getByTestId("indicators-page-summary")).toHaveTextContent("1–3 / 3");
  });

  it("uses provider names from the provider list in the provider filter", async () => {
    ui(routes());
    await openTab("indicators");
    await screen.findByTestId("indicators-table");
    const options = within(screen.getByTestId("filter-provider")).getAllByRole("option").map((o) => o.textContent);
    expect(options).toEqual([tr.intelligence.indicators.filters.any, ...PROVIDERS_ADMIN.items.map((p) => p.name)]);
  });

  it("sends the filters to the API as a query string and resets them", async () => {
    const { f } = ui(routes());
    await openTab("indicators");
    await screen.findByTestId("indicators-table");
    expect(screen.getByRole("search")).toHaveAttribute("data-testid", "indicator-filters");
    expect(calls(f, `${P}/indicators`)[0]!.search).toBe("?status=active&sort=updated_at&limit=25&offset=0");

    fireEvent.change(screen.getByTestId("filter-type"), { target: { value: "domain" } });
    fireEvent.change(screen.getByTestId("filter-provider"), { target: { value: "lab-fixture" } });
    fireEvent.change(screen.getByTestId("filter-status"), { target: { value: "any" } });
    fireEvent.change(screen.getByTestId("filter-sort"), { target: { value: "value" } });
    fireEvent.change(screen.getByTestId("filter-q"), { target: { value: "  evil.test  " } });
    fireEvent.click(screen.getByTestId("filter-apply"));

    await waitFor(() => expect(calls(f, `${P}/indicators`).length).toBeGreaterThan(1));
    const last = calls(f, `${P}/indicators`).at(-1)!;
    expect(Object.fromEntries(last.searchParams)).toEqual({ type: "domain", provider: "lab-fixture", status: "any", sort: "value", q: "evil.test", limit: "25", offset: "0" });

    fireEvent.click(screen.getByTestId("filter-reset"));
    await waitFor(() => expect(calls(f, `${P}/indicators`).at(-1)!.search).toBe("?status=active&sort=updated_at&limit=25&offset=0"));
    expect((screen.getByTestId("filter-q") as HTMLInputElement).value).toBe("");
    expect((screen.getByTestId("filter-type") as HTMLSelectElement).value).toBe("");
  });

  it("validates the search text client side and never sends what the server would reject", async () => {
    const { f } = ui(routes());
    await openTab("indicators");
    await screen.findByTestId("indicators-table");
    const before = calls(f, `${P}/indicators`).length;
    const input = screen.getByTestId("filter-q");
    fireEvent.change(input, { target: { value: "<script>" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByText(tr.intelligence.indicators.filters.qInvalid)).toBeInTheDocument();
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(calls(f, `${P}/indicators`)).toHaveLength(before);

    fireEvent.change(input, { target: { value: "a".repeat(254) } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(calls(f, `${P}/indicators`)).toHaveLength(before);

    fireEvent.change(input, { target: { value: "evil.test" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    await waitFor(() => expect(calls(f, `${P}/indicators`)).toHaveLength(before + 1));
    expect(screen.queryByText(tr.intelligence.indicators.filters.qInvalid)).toBeNull();
  });

  it("pages with stable offsets", async () => {
    const { f } = ui(routes({ [`GET ${P}/indicators`]: (url) => json(200, indicatorPage([INDICATOR_IP], 60, Number(url.searchParams.get("offset")))) }));
    await openTab("indicators");
    await screen.findByTestId("indicators-table");
    expect(screen.getByTestId("indicators-prev")).toBeDisabled();
    fireEvent.click(screen.getByTestId("indicators-next"));
    await waitFor(() => expect(screen.getByTestId("indicators-page-summary")).toHaveTextContent("26–26 / 60"));
    expect(calls(f, `${P}/indicators`).at(-1)!.searchParams.get("offset")).toBe("25");
    fireEvent.click(screen.getByTestId("indicators-next"));
    await waitFor(() => expect(screen.getByTestId("indicators-next")).toBeDisabled());
  });

  it("explains how to fetch feeds when there are no indicators at all", async () => {
    ui(routes({ [`GET ${P}/indicators`]: () => json(200, indicatorPage([])) }));
    await openTab("indicators");
    expect(await screen.findByTestId("indicators-empty")).toHaveTextContent("uv run agnobet-intel refresh --all");
  });

  it("shows no-match for an empty filtered result", async () => {
    ui(routes({ [`GET ${P}/indicators`]: (url) => (url.searchParams.get("type") === "url" ? json(200, indicatorPage([])) : json(200, indicatorPage([INDICATOR_IP]))) }));
    await openTab("indicators");
    await screen.findByTestId("indicators-table");
    fireEvent.change(screen.getByTestId("filter-type"), { target: { value: "url" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByTestId("indicators-no-match")).toHaveTextContent(tr.intelligence.indicators.states.noMatchTitle);
  });

  it("shows unavailable (503) with retry, and a malformed page as an error", async () => {
    let n = 0;
    ui(routes({ [`GET ${P}/indicators`]: () => (++n === 1 ? json(503, { error: "intelligence_unavailable" }) : json(200, { items: [{ id: "x" }], total: 1, limit: 25, offset: 0 })) }));
    await openTab("indicators");
    expect(await screen.findByTestId("indicators-unavailable")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("indicators-retry"));
    expect(await screen.findByTestId("indicators-error")).toHaveTextContent(tr.intelligence.errors.malformed_response);
    expect(screen.queryByTestId("indicator-row")).toBeNull();
  });

  it("renders feed-derived classifications as literal text, never as markup", async () => {
    const { view } = ui(routes({ [`GET ${P}/indicators`]: () => json(200, indicatorPage([INDICATOR_XSS])) }));
    await openTab("indicators");
    const cell = await screen.findByTestId("indicator-classification");
    expect(cell.textContent).toBe(XSS_CLASSIFICATION);
    expect(view.container.querySelector("img")).toBeNull();
    expect(document.body.querySelector("img")).toBeNull();
    expect(cell.children).toHaveLength(0);
  });
});

describe("Match explorer", () => {
  it("renders matched entity, indicator, method and provenance for every row", async () => {
    ui(routes());
    await openTab("matches");
    await screen.findByTestId("matches-table");
    const rows = screen.getAllByTestId("match-row");
    expect(rows).toHaveLength(3);
    const [exact, sub, net] = rows as [HTMLElement, HTMLElement, HTMLElement];

    expect(within(exact).getByTestId("match-entity")).toHaveTextContent("203.0.113.50");
    expect(within(exact).getByTestId("match-field")).toHaveTextContent(tr.intelligence.matches.fields.dst_ip);
    expect(within(exact).getByTestId("match-indicator")).toHaveAttribute("href", `/intelligence/indicators/${IND_IP}`);
    expect(within(exact).getByTestId("match-method")).toHaveTextContent(tr.intelligence.matches.methods.exact);
    const prov = within(exact).getByTestId("match-provenance");
    expect(prov).toHaveTextContent("zeek · conn");
    expect(prov).toHaveTextContent("conn.log:42");
    expect(prov).toHaveTextContent("sha256 d2c1b0a9f8e7…");
    expect(prov.querySelector("[title]")).toHaveAttribute("title", SHA);
    expect(prov).toHaveTextContent("lab-scenario-1.pcap");
    expect(prov).toHaveTextContent("lab-sensor-1");
    expect(prov).toHaveTextContent("10.30.0.66 → 203.0.113.50:443");
    expect(within(exact).getByTestId("match-observed-at")).toHaveTextContent("2026-02-01 09:02:10 UTC");
    expect(within(exact).getByTestId("intel-lab-badge")).toBeInTheDocument();
    expect(exact).toHaveAttribute("data-method", "exact");

    // Subdomain and network matches are never labelled "exact" and carry an explanation.
    expect(within(sub).getByTestId("match-method")).toHaveTextContent(tr.intelligence.matches.methods.subdomain);
    expect(within(sub).getByTestId("match-method")).not.toHaveTextContent(/^Birebir$/);
    expect(within(sub).getByText(tr.intelligence.matches.methodNotes.subdomain)).toBeInTheDocument();
    expect(within(sub).getByTestId("match-entity")).toHaveTextContent("cdn.evil.test");
    expect(within(sub).getByTestId("match-indicator")).toHaveTextContent("evil.test");
    expect(within(sub).getByTestId("match-indicator").parentElement).toHaveTextContent("AğNöbet laboratory fixture (synthetic), lab-fixture-b");
    expect(within(net).getByTestId("match-method")).toHaveTextContent(tr.intelligence.matches.methods.network);
    expect(within(net).getByText(tr.intelligence.matches.methodNotes.network)).toBeInTheDocument();
    expect(net).toHaveAttribute("data-method", "network");
  });

  it("shows withdrawn matches distinctly, with when and why", async () => {
    ui(routes());
    await openTab("matches");
    const rows = await screen.findAllByTestId("match-row");
    expect(within(rows[0]!).getByTestId("match-status")).toHaveAttribute("data-value", "active");
    expect(within(rows[0]!).queryByTestId("match-withdrawn")).toBeNull();
    const withdrawn = rows[2]!;
    expect(withdrawn).toHaveAttribute("data-status", "withdrawn");
    expect(within(withdrawn).getByTestId("match-status")).toHaveTextContent(tr.intelligence.matches.status.withdrawn);
    expect(within(withdrawn).getByTestId("match-withdrawn")).toHaveTextContent("2026-11-15 09:00:00 UTC");
    expect(within(withdrawn).getByTestId("match-withdrawn")).toHaveTextContent(tr.intelligence.matches.withdrawnNote);
    expect(within(withdrawn).queryByTestId("intel-lab-badge")).toBeNull();
    // No sensor or pcap name: falls back to the run id, never an empty cell.
    expect(within(withdrawn).getByTestId("match-provenance")).toHaveTextContent("Çalıştırma 88888888…");
  });

  it("links the related signal to the detections page and shows its id", async () => {
    ui(routes());
    await openTab("matches");
    const rows = await screen.findAllByTestId("match-row");
    const link = within(rows[0]!).getByTestId("match-signal");
    expect(link).toHaveAttribute("href", "/detections");
    expect(link).toHaveAttribute("title", SIGNAL_ID);
    expect(link).toHaveTextContent("77777777");
    expect(within(rows[1]!).queryByTestId("match-signal")).toBeNull();
    expect(within(rows[1]!).getByTestId("match-signal-none")).toBeInTheDocument();
  });

  it("sends field/method/status/origin/provider/type filters", async () => {
    const { f } = ui(routes());
    await openTab("matches");
    await screen.findByTestId("matches-table");
    expect(screen.getByRole("search")).toHaveAttribute("data-testid", "match-filters");
    expect(calls(f, `${P}/matches`)[0]!.search).toBe("?status=active&limit=25&offset=0");
    fireEvent.change(screen.getByTestId("filter-field"), { target: { value: "dns_query" } });
    fireEvent.change(screen.getByTestId("filter-method"), { target: { value: "subdomain" } });
    fireEvent.change(screen.getByTestId("filter-status"), { target: { value: "any" } });
    fireEvent.change(screen.getByTestId("filter-origin"), { target: { value: "lab_simulation" } });
    fireEvent.change(screen.getByTestId("filter-provider"), { target: { value: "lab-fixture" } });
    fireEvent.change(screen.getByTestId("filter-indicator-type"), { target: { value: "domain" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    await waitFor(() => expect(calls(f, `${P}/matches`).length).toBeGreaterThan(1));
    expect(Object.fromEntries(calls(f, `${P}/matches`).at(-1)!.searchParams)).toEqual({
      field: "dns_query", method: "subdomain", status: "any", origin: "lab_simulation", provider: "lab-fixture", indicator_type: "domain", limit: "25", offset: "0",
    });
    fireEvent.click(screen.getByTestId("filter-reset"));
    await waitFor(() => expect(calls(f, `${P}/matches`).at(-1)!.search).toBe("?status=active&limit=25&offset=0"));
  });

  it("covers empty, no-match, unavailable and malformed states", async () => {
    let mode = "empty";
    ui(
      routes({
        [`GET ${P}/matches`]: () => {
          if (mode === "unavailable") return json(503, { error: "intelligence_unavailable" });
          if (mode === "malformed") return json(200, { items: [{ method: "exact" }], total: 1, limit: 25, offset: 0 });
          return json(200, matchPage([]));
        },
      }),
    );
    await openTab("matches");
    expect(await screen.findByTestId("matches-empty")).toHaveTextContent(tr.intelligence.matches.states.emptyBody);
    fireEvent.change(screen.getByTestId("filter-method"), { target: { value: "network" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByTestId("matches-no-match")).toBeInTheDocument();
    mode = "unavailable";
    fireEvent.click(screen.getByTestId("filter-reset"));
    expect(await screen.findByTestId("matches-unavailable")).toBeInTheDocument();
    mode = "malformed";
    fireEvent.click(screen.getByTestId("matches-retry"));
    expect(await screen.findByTestId("matches-error")).toHaveTextContent(tr.intelligence.errors.malformed_response);
  });

  it("renders hostile observed values and indicator values as text", async () => {
    const hostile = { ...MATCH_ITEM, id: MATCH_A, observed_value: "<img src=x onerror=alert(1)>.evil.test", indicator_value: "<b>x</b>" };
    const { view } = ui(routes({ [`GET ${P}/matches`]: () => json(200, matchPage([hostile])) }));
    await openTab("matches");
    expect((await screen.findByTestId("match-entity")).textContent).toBe("<img src=x onerror=alert(1)>.evil.test");
    expect(view.container.querySelector("img")).toBeNull();
    expect(document.body.querySelector("b")).toBeNull();
  });
});

describe("KEV vulnerability catalog", () => {
  it("states that it is a vulnerability catalog, not network indicators", async () => {
    ui(routes());
    await openTab("vulnerabilities");
    await screen.findByTestId("vulns-table");
    expect(screen.getByTestId("vulns-note")).toHaveTextContent("zafiyet kataloğudur");
    expect(screen.getByTestId("vulns-note")).toHaveTextContent("ağ trafiğiyle eşleştirilmez");
  });

  it("renders CVE rows with ransomware use, dates and CWEs", async () => {
    ui(routes());
    await openTab("vulnerabilities");
    const rows = await screen.findAllByTestId("vuln-row");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByTestId("vuln-cve")).toHaveTextContent("CVE-2021-44228");
    expect(within(rows[0]!).getByTestId("vuln-ransomware")).toHaveAttribute("data-value", "Known");
    expect(within(rows[0]!).getByTestId("vuln-ransomware")).toHaveTextContent(tr.intelligence.vulns.ransomwareKnown);
    expect(rows[0]).toHaveTextContent("Apache");
    expect(rows[0]).toHaveTextContent("CWE-20, CWE-917");
    expect(rows[0]).toHaveTextContent("2021-12-10");
    expect(rows[0]).toHaveTextContent("2021-12-24");
    expect(within(rows[1]!).getByTestId("vuln-ransomware")).toHaveTextContent(tr.intelligence.vulns.ransomwareUnknown);
    expect(rows[1]).toHaveTextContent(`Son tarih: ${tr.intelligence.none}`);
    expect(screen.getByTestId("vulns-page-summary")).toHaveTextContent("1–2 / 2");
  });

  it("sends search and ransomware filters; validates the search text", async () => {
    const { f } = ui(routes());
    await openTab("vulnerabilities");
    await screen.findByTestId("vulns-table");
    const before = calls(f, `${P}/vulnerabilities`).length;
    fireEvent.change(screen.getByTestId("filter-q"), { target: { value: "bad value!" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByText(tr.intelligence.indicators.filters.qInvalid)).toBeInTheDocument();
    expect(calls(f, `${P}/vulnerabilities`)).toHaveLength(before);

    fireEvent.change(screen.getByTestId("filter-q"), { target: { value: "CVE-2021-44228" } });
    fireEvent.change(screen.getByTestId("filter-ransomware"), { target: { value: "true" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    await waitFor(() => expect(calls(f, `${P}/vulnerabilities`)).toHaveLength(before + 1));
    expect(Object.fromEntries(calls(f, `${P}/vulnerabilities`).at(-1)!.searchParams)).toEqual({ q: "CVE-2021-44228", ransomware: "true", limit: "25", offset: "0" });

    fireEvent.change(screen.getByTestId("filter-ransomware"), { target: { value: "false" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    await waitFor(() => expect(calls(f, `${P}/vulnerabilities`).at(-1)!.searchParams.get("ransomware")).toBe("false"));
  });

  it("covers the empty, no-match and unavailable states", async () => {
    let mode = "empty";
    ui(routes({ [`GET ${P}/vulnerabilities`]: () => (mode === "down" ? json(503, { error: "intelligence_unavailable" }) : json(200, vulnPage([]))) }));
    await openTab("vulnerabilities");
    expect(await screen.findByTestId("vulns-empty")).toHaveTextContent("uv run agnobet-intel refresh --all");
    fireEvent.change(screen.getByTestId("filter-ransomware"), { target: { value: "true" } });
    fireEvent.click(screen.getByTestId("filter-apply"));
    expect(await screen.findByTestId("vulns-no-match")).toBeInTheDocument();
    mode = "down";
    fireEvent.click(screen.getByTestId("filter-reset"));
    expect(await screen.findByTestId("vulns-unavailable")).toBeInTheDocument();
  });
});

describe("Localization", () => {
  it("renders Turkish by default and English for the English dictionary", async () => {
    ui(
      routes({
        [`POST ${P}/providers/abusech-feodo/refresh`]: () => json(202, { refresh_id: REFRESH_QUEUED.id, provider_id: "abusech-feodo", status: "queued" }),
        [`GET ${P}/providers/abusech-feodo`]: () => json(200, provider_detail(PROVIDER_FEODO, [REFRESH_QUEUED])),
      }),
      { locale: "en" },
    );
    expect(await screen.findByTestId("intel-not-proof")).toHaveTextContent("reputation context, not a confirmed compromise");
    expect(screen.getByTestId("intel-not-proof")).toHaveTextContent("blocks nothing");
    expect(screen.getByTestId("intel-tab-providers")).toHaveTextContent("Providers");
    await screen.findByTestId("intel-summary");
    expect(screen.getByTestId("intel-stale-warning")).toHaveTextContent("Stale provider data");
    await openTab("providers");
    const otx = (await screen.findAllByTestId("provider-row"))[1]!;
    expect(within(otx).getByTestId("provider-hint")).toHaveTextContent("Needs an API key");
    fireEvent.click(within((await screen.findAllByTestId("provider-row"))[0]!).getByTestId("provider-refresh"));
    expect(await screen.findByTestId("refresh-result")).toHaveTextContent("Queued — the intelligence worker will run it");
    await openTab("matches");
    const rows = await screen.findAllByTestId("match-row");
    expect(within(rows[1]!).getByTestId("match-method")).toHaveTextContent("Subdomain");
    expect(within(rows[2]!).getByTestId("match-status")).toHaveTextContent("Withdrawn");
  });

  it("has a Turkish and an English label for every backend enum value", () => {
    for (const d of [tr.intelligence, en.intelligence]) {
      for (const k of INDICATOR_TYPES) expect(d.types[k]).toBeTruthy();
      for (const k of PROVIDER_STATUSES) expect(d.providerStatus[k]).toBeTruthy();
      for (const k of REFRESH_STATUSES) expect(d.providers.refreshStatus[k]).toBeTruthy();
      for (const k of MATCH_FIELDS) expect(d.matches.fields[k]).toBeTruthy();
      for (const k of MATCH_METHODS) {
        expect(d.matches.methods[k]).toBeTruthy();
        expect(d.matches.methodNotes[k]).toBeTruthy();
      }
      for (const k of SOURCE_STATUSES) expect(d.detail.sources.status[k]).toBeTruthy();
      for (const k of ["feodo", "threatfox", "otx", "kev", "lab_fixture"] as const) expect(d.kinds[k]).toBeTruthy();
      for (const k of ["provider_first_seen", "provider_last_seen", "last_fetched", "expires", "expired", "revoked", "first_matched_observation", "last_matched_observation", "first_match_recorded"] as const) {
        expect(d.detail.timeline.kinds[k]).toBeTruthy();
      }
      for (const k of ["provider_disabled", "provider_unconfigured", "refresh_in_progress", "forbidden", "not_found", "intelligence_unavailable", "network_error", "unknown", "malformed_response"] as const) {
        expect(d.errors[k]).toBeTruthy();
      }
    }
  });

  it("never claims anything was blocked or that a match proves compromise", () => {
    expect(tr.intelligence.notProof).toMatch(/engellemez/);
    expect(en.intelligence.notProof).toMatch(/blocks nothing/);
    expect(en.intelligence.matches.methods.subdomain).not.toMatch(/exact/i);
    expect(en.intelligence.matches.methods.network).not.toMatch(/exact/i);
    expect(tr.intelligence.matches.methods.subdomain).not.toMatch(/birebir/i);
    expect(tr.intelligence.matches.methods.network).not.toMatch(/birebir/i);
    expect(tr.nav.intelligence).toBe("Bilinen tehditler");
    expect(en.nav.intelligence).toBe("Known threats");
  });
});
