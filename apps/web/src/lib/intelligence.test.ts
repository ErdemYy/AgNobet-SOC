import { describe, expect, it } from "vitest";

import type { ApiCall, ApiResult, RequestFn } from "./api";
import {
  attributeText,
  buildIndicatorQuery,
  buildMatchQuery,
  buildVulnQuery,
  checkQuery,
  confidenceNoteOf,
  EMPTY_INDICATOR_FILTERS,
  EMPTY_MATCH_FILTERS,
  EMPTY_VULN_FILTERS,
  getIndicator,
  getProvider,
  getProviders,
  getSummary,
  isIndicatorFiltered,
  isMatchFiltered,
  isVulnFiltered,
  limitationOf,
  listIndicators,
  listMatches,
  listVulnerabilities,
  parseIndicatorDetail,
  parseIndicatorItem,
  parseIndicatorPage,
  parseMatchItem,
  parseMatchPage,
  parseProviderDetail,
  parseProviderItem,
  parseProviderList,
  parseQueued,
  parseSummary,
  parseVulnPage,
  queueRefresh,
  safeHttpUrl,
} from "./intelligence";
import {
  DETAIL,
  DETAIL_XSS,
  EMPTY_SUMMARY,
  forAnalyst,
  IND_IP,
  indicatorPage,
  INDICATOR_DOMAIN,
  INDICATOR_IP,
  INDICATOR_UNMATCHABLE,
  LIMITATIONS,
  MATCH_ITEM,
  MATCH_NETWORK_WITHDRAWN,
  MATCH_SUBDOMAIN,
  matchPage,
  PROVIDER_FEODO,
  PROVIDER_OTX,
  PROVIDERS_ADMIN,
  provider_detail,
  REFRESH_FAILED,
  REFRESH_ID,
  REFRESH_OK,
  SUMMARY,
  VULN_KNOWN,
  VULN_UNKNOWN,
  vulnPage,
  XSS_CLASSIFICATION,
} from "./intelligence.fixtures";

const without = (o: Record<string, unknown>, key: string) => {
  const copy = { ...o };
  delete copy[key];
  return copy;
};

describe("provider parsing", () => {
  it("parses the admin and the analyst view of a provider", () => {
    const admin = parseProviderItem(PROVIDER_FEODO);
    expect(admin?.url).toBe("https://feodotracker.abuse.ch/downloads/ipblocklist.json");
    expect(admin?.status).toBe("healthy");
    const analyst = parseProviderItem(forAnalyst(PROVIDER_FEODO));
    expect(analyst?.url).toBeNull();
    expect(analyst?.config_version).toBeNull();
    expect(parseProviderItem(PROVIDER_OTX)?.status_detail).toBe("missing_api_key");
    expect(parseProviderList(PROVIDERS_ADMIN)?.map((p) => p.id)).toEqual(["abusech-feodo", "alienvault-otx", "lab-fixture", "cisa-kev", "abusech-threatfox"]);
  });

  it("rejects malformed providers instead of rendering partial rows", () => {
    expect(parseProviderItem(null)).toBeNull();
    expect(parseProviderItem({ ...PROVIDER_FEODO, status: "ok" })).toBeNull();
    expect(parseProviderItem({ ...PROVIDER_FEODO, enabled: "yes" })).toBeNull();
    expect(parseProviderItem({ ...PROVIDER_FEODO, indicator_count: "12" })).toBeNull();
    expect(parseProviderItem({ ...PROVIDER_FEODO, last_success_at: 5 })).toBeNull();
    expect(parseProviderItem(without(PROVIDER_FEODO, "license"))).toBeNull();
    expect(parseProviderList({ items: [{ id: "x" }] })).toBeNull();
    expect(parseProviderList({})).toBeNull();
  });

  it("parses a provider with its refresh history", () => {
    const d = parseProviderDetail(provider_detail(PROVIDER_FEODO, [REFRESH_OK, REFRESH_FAILED]));
    expect(d?.refreshes.map((r) => r.status)).toEqual(["success", "failed"]);
    expect(d?.refreshes[0]?.rejections).toEqual({ invalid_ip: 1, bogon: 1 });
    expect(d?.refreshes[1]?.error_code).toBe("rate_limited");
    expect(parseProviderDetail(provider_detail(forAnalyst(PROVIDER_FEODO), []))?.refreshes).toEqual([]);
  });

  it("rejects a malformed refresh entry", () => {
    expect(parseProviderDetail(provider_detail(PROVIDER_FEODO, [{ ...REFRESH_OK, status: "done" }]))).toBeNull();
    expect(parseProviderDetail(provider_detail(PROVIDER_FEODO, [{ ...REFRESH_OK, rejections: { a: "1" } }]))).toBeNull();
    expect(parseProviderDetail(provider_detail(PROVIDER_FEODO, [{ ...REFRESH_OK, accepted: null }]))).toBeNull();
    expect(parseProviderDetail(provider_detail(PROVIDER_FEODO, [{ ...REFRESH_OK, id: "nope" }]))).toBeNull();
    expect(parseProviderDetail(PROVIDER_FEODO)).toBeNull();
  });

  it("only accepts a queued acknowledgement", () => {
    expect(parseQueued({ refresh_id: REFRESH_ID, provider_id: "abusech-feodo", status: "queued" })?.status).toBe("queued");
    expect(parseQueued({ refresh_id: REFRESH_ID, provider_id: "abusech-feodo", status: "success" })).toBeNull();
    expect(parseQueued({ refresh_id: "x", provider_id: "abusech-feodo", status: "queued" })).toBeNull();
    expect(parseQueued(null)).toBeNull();
  });
});

describe("indicator parsing", () => {
  it("parses items and pages, including nullable confidence and expiry", () => {
    const ip = parseIndicatorItem(INDICATOR_IP);
    expect(ip?.max_provider_confidence).toBe(90);
    const dom = parseIndicatorItem(INDICATOR_DOMAIN);
    expect(dom?.max_provider_confidence).toBeNull();
    expect(dom?.expires_at).toBeNull();
    expect(parseIndicatorItem(INDICATOR_UNMATCHABLE)?.matchable).toBe(false);
    const page = parseIndicatorPage(indicatorPage([INDICATOR_IP, INDICATOR_DOMAIN], 40));
    expect(page?.total).toBe(40);
    expect(page?.items).toHaveLength(2);
  });

  it("rejects malformed indicators", () => {
    expect(parseIndicatorItem({ ...INDICATOR_IP, type: "email" })).toBeNull();
    expect(parseIndicatorItem({ ...INDICATOR_IP, id: "not-a-uuid" })).toBeNull();
    expect(parseIndicatorItem({ ...INDICATOR_IP, status: "gone" })).toBeNull();
    expect(parseIndicatorItem({ ...INDICATOR_IP, max_provider_confidence: "90" })).toBeNull();
    expect(parseIndicatorItem({ ...INDICATOR_IP, providers: [1] })).toBeNull();
    expect(parseIndicatorItem({ ...INDICATOR_IP, matchable: 1 })).toBeNull();
    expect(parseIndicatorItem(without(INDICATOR_IP, "value"))).toBeNull();
    expect(parseIndicatorPage({ items: [{}], total: 1, limit: 25, offset: 0 })).toBeNull();
    expect(parseIndicatorPage({ items: [], total: "0", limit: 25, offset: 0 })).toBeNull();
  });

  it("parses the detail with sources, timeline, limitations and scoped matches", () => {
    const d = parseIndicatorDetail(DETAIL);
    expect(d?.sources_detail[0]?.attributes).toEqual({ family: "lab-bot", port: 443, nested: { a: 1 } });
    expect(d?.sources_detail[0]?.confidence_scale).toBe("0-100");
    expect(d?.timeline.map((e) => e.kind)).toContain("first_match_recorded");
    expect(d?.matches_visible).toBe(1);
    expect(d?.recent_matches[0]?.method).toBe("exact");
    expect(limitationOf(d!.limitations, "tr")).toBe(LIMITATIONS.tr);
    expect(limitationOf(d!.limitations, "en")).toBe(LIMITATIONS.en);
    expect(confidenceNoteOf(d!.limitations, "tr")).toBe(LIMITATIONS.confidence_tr);
    expect(confidenceNoteOf(d!.limitations, "en")).toBe(LIMITATIONS.confidence_en);
  });

  it("keeps hostile feed text intact as data (no sanitising, no markup meaning)", () => {
    const d = parseIndicatorDetail(DETAIL_XSS);
    expect(d?.classifications).toEqual([XSS_CLASSIFICATION]);
    expect(d?.sources_detail[0]?.classification).toBe(XSS_CLASSIFICATION);
    expect(d?.sources_detail[0]?.tags).toEqual(["<script>alert(2)</script>"]);
  });

  it("rejects a malformed detail", () => {
    expect(parseIndicatorDetail(INDICATOR_IP)).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, limitations: { en: "x" } })).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, sources_detail: [{ ...DETAIL.sources_detail[0], status: "weird" }] })).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, sources_detail: [{ ...DETAIL.sources_detail[0], tags: "lab" }] })).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, sources_detail: [{ ...DETAIL.sources_detail[0], attributes: [] }] })).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, timeline: [{ time: 5, kind: "x", provider_id: null }] })).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, matches_visible: "1" })).toBeNull();
    expect(parseIndicatorDetail({ ...DETAIL, recent_matches: [{ id: "x" }] })).toBeNull();
  });
});

describe("match parsing", () => {
  it("parses every method, status and the optional signal link", () => {
    expect(parseMatchItem(MATCH_ITEM)?.signal_id).toBe(MATCH_ITEM.signal_id);
    expect(parseMatchItem(MATCH_SUBDOMAIN)?.method).toBe("subdomain");
    const net = parseMatchItem(MATCH_NETWORK_WITHDRAWN);
    expect(net?.method).toBe("network");
    expect(net?.status).toBe("withdrawn");
    expect(net?.withdrawn_at).toBe("2026-11-15T09:00:00Z");
    expect(net?.sensor_name).toBeNull();
    expect(net?.pcap_name).toBeNull();
    expect(parseMatchPage(matchPage([MATCH_ITEM, MATCH_SUBDOMAIN], 2))?.items).toHaveLength(2);
  });

  it("rejects an unknown method rather than showing it as exact", () => {
    expect(parseMatchItem({ ...MATCH_ITEM, method: "fuzzy" })).toBeNull();
    expect(parseMatchItem({ ...MATCH_ITEM, method: undefined })).toBeNull();
  });

  it("rejects other malformed matches", () => {
    expect(parseMatchItem({ ...MATCH_ITEM, field: "src_port" })).toBeNull();
    expect(parseMatchItem({ ...MATCH_ITEM, status: "deleted" })).toBeNull();
    expect(parseMatchItem({ ...MATCH_ITEM, line_number: "42" })).toBeNull();
    expect(parseMatchItem({ ...MATCH_ITEM, providers: "lab" })).toBeNull();
    expect(parseMatchItem({ ...MATCH_ITEM, id: "x" })).toBeNull();
    expect(parseMatchItem(without(MATCH_ITEM, "record_sha256"))).toBeNull();
    expect(parseMatchPage({ items: [{}], total: 1, limit: 25, offset: 0 })).toBeNull();
  });

  it("refuses a synthetic flag that contradicts the origin", () => {
    expect(parseMatchItem({ ...MATCH_ITEM, is_synthetic: false })).toBeNull();
    expect(parseMatchItem({ ...MATCH_NETWORK_WITHDRAWN, is_synthetic: true })).toBeNull();
  });
});

describe("summary and vulnerabilities", () => {
  it("parses a populated and an empty summary", () => {
    const s = parseSummary(SUMMARY);
    expect(s?.indicators_active).toBe(18);
    expect(s?.stale_providers[0]?.id).toBe("abusech-threatfox");
    expect(s?.recent_matches).toHaveLength(2);
    expect(s?.kev_catalog_version).toBe("2026.11.10");
    const e = parseSummary(EMPTY_SUMMARY);
    expect(e?.last_update_at).toBeNull();
    expect(e?.kev_catalog_version).toBeNull();
  });

  it("rejects a summary with missing or wrongly typed counts", () => {
    expect(parseSummary(without(SUMMARY, "matches_total"))).toBeNull();
    expect(parseSummary({ ...SUMMARY, active_by_type: { ipv4: "12" } })).toBeNull();
    expect(parseSummary({ ...SUMMARY, stale_providers: [{ id: 1 }] })).toBeNull();
    expect(parseSummary({ ...SUMMARY, recent_matches: [{}] })).toBeNull();
    expect(parseSummary({ ...SUMMARY, last_update_at: 1 })).toBeNull();
    expect(parseSummary(null)).toBeNull();
  });

  it("parses the KEV catalog page", () => {
    const p = parseVulnPage(vulnPage([VULN_KNOWN, VULN_UNKNOWN], 1200));
    expect(p?.total).toBe(1200);
    expect(p?.items[0]?.known_ransomware_use).toBe("Known");
    expect(p?.items[1]?.due_date).toBeNull();
    expect(p?.items[1]?.cwes).toEqual([]);
    expect(parseVulnPage(vulnPage([{ ...VULN_KNOWN, cwes: "CWE-20" }]))).toBeNull();
    expect(parseVulnPage(vulnPage([{ ...VULN_KNOWN, withdrawn: "no" }]))).toBeNull();
    expect(parseVulnPage(vulnPage([without(VULN_KNOWN, "cve_id")]))).toBeNull();
  });
});

describe("search validation (mirrors the server's 422 rule)", () => {
  it("accepts the documented character set and trims", () => {
    expect(checkQuery("  203.0.113.50  ")).toEqual({ ok: true, value: "203.0.113.50" });
    expect(checkQuery("evil.test/path_1-2?x=1&y=%20[a]:80")).toEqual({ ok: true, value: "evil.test/path_1-2?x=1&y=%20[a]:80" });
    expect(checkQuery("")).toEqual({ ok: true, value: "" });
    expect(checkQuery("   ")).toEqual({ ok: true, value: "" });
    expect(checkQuery("a".repeat(253)).ok).toBe(true);
  });

  it("rejects anything the server would refuse", () => {
    expect(checkQuery("a".repeat(254)).ok).toBe(false);
    expect(checkQuery("<script>").ok).toBe(false);
    expect(checkQuery("a b").ok).toBe(false);
    expect(checkQuery("a;b").ok).toBe(false);
    expect(checkQuery("'or 1=1").ok).toBe(false);
    expect(checkQuery("évil").ok).toBe(false);
    expect(checkQuery("a\nb").ok).toBe(false);
  });
});

describe("query builders", () => {
  it("builds indicator queries with defaults and filters", () => {
    expect(buildIndicatorQuery(EMPTY_INDICATOR_FILTERS, 0)).toBe("status=active&sort=updated_at&limit=25&offset=0");
    const p = new URLSearchParams(
      buildIndicatorQuery({ type: "domain", provider: "lab-fixture", status: "any", q: "evil.test", sort: "last_seen" }, 50),
    );
    expect(Object.fromEntries(p)).toEqual({ type: "domain", provider: "lab-fixture", status: "any", q: "evil.test", sort: "last_seen", limit: "25", offset: "50" });
  });

  it("builds match queries (derived field names, only set filters)", () => {
    expect(buildMatchQuery(EMPTY_MATCH_FILTERS, 0)).toBe("status=active&limit=25&offset=0");
    const p = new URLSearchParams(
      buildMatchQuery({ field: "dns_query", method: "subdomain", status: "withdrawn", origin: "lab_simulation", provider: "lab-fixture", indicatorType: "domain" }, 25),
    );
    expect(Object.fromEntries(p)).toEqual({
      field: "dns_query", method: "subdomain", status: "withdrawn", origin: "lab_simulation", provider: "lab-fixture", indicator_type: "domain", limit: "25", offset: "25",
    });
  });

  it("builds vulnerability queries", () => {
    expect(buildVulnQuery(EMPTY_VULN_FILTERS, 0)).toBe("limit=25&offset=0");
    expect(Object.fromEntries(new URLSearchParams(buildVulnQuery({ q: "log4j", ransomware: "true" }, 0)))).toEqual({ q: "log4j", ransomware: "true", limit: "25", offset: "0" });
    expect(new URLSearchParams(buildVulnQuery({ q: "", ransomware: "false" }, 0)).get("ransomware")).toBe("false");
  });

  it("knows when a filter narrows the list (default status and sort do not)", () => {
    expect(isIndicatorFiltered(EMPTY_INDICATOR_FILTERS)).toBe(false);
    expect(isIndicatorFiltered({ ...EMPTY_INDICATOR_FILTERS, sort: "value" })).toBe(false);
    expect(isIndicatorFiltered({ ...EMPTY_INDICATOR_FILTERS, status: "any" })).toBe(true);
    expect(isIndicatorFiltered({ ...EMPTY_INDICATOR_FILTERS, q: "x" })).toBe(true);
    expect(isMatchFiltered(EMPTY_MATCH_FILTERS)).toBe(false);
    expect(isMatchFiltered({ ...EMPTY_MATCH_FILTERS, method: "network" })).toBe(true);
    expect(isMatchFiltered({ ...EMPTY_MATCH_FILTERS, status: "any" })).toBe(true);
    expect(isVulnFiltered(EMPTY_VULN_FILTERS)).toBe(false);
    expect(isVulnFiltered({ q: "", ransomware: "true" })).toBe(true);
  });
});

describe("requests", () => {
  function recorder() {
    const calls: { path: string; init: ApiCall<unknown> }[] = [];
    const request = (async (path: string, init: ApiCall<unknown>) => {
      calls.push({ path, init });
      return { ok: false, failure: { kind: "network" } } as ApiResult<never>;
    }) as unknown as RequestFn;
    return { calls, request };
  }

  it("hits the documented endpoints", async () => {
    const { calls, request } = recorder();
    await getSummary(request);
    await getProviders(request);
    await getProvider(request, "abusech-feodo");
    await getIndicator(request, IND_IP);
    await listIndicators(request, EMPTY_INDICATOR_FILTERS, 0);
    await listMatches(request, EMPTY_MATCH_FILTERS, 25);
    await listVulnerabilities(request, EMPTY_VULN_FILTERS, 0);
    expect(calls.map((c) => c.path)).toEqual([
      "/api/v1/intelligence/summary",
      "/api/v1/intelligence/providers",
      "/api/v1/intelligence/providers/abusech-feodo",
      `/api/v1/intelligence/indicators/${IND_IP}`,
      "/api/v1/intelligence/indicators?status=active&sort=updated_at&limit=25&offset=0",
      "/api/v1/intelligence/matches?status=active&limit=25&offset=25",
      "/api/v1/intelligence/vulnerabilities?limit=25&offset=0",
    ]);
    expect(calls.every((c) => c.init.method === undefined)).toBe(true);
  });

  it("queues a refresh with a body-less POST and never claims it ran", async () => {
    const { calls, request } = recorder();
    await queueRefresh(request, "abusech-feodo");
    expect(calls[0]?.path).toBe("/api/v1/intelligence/providers/abusech-feodo/refresh");
    expect(calls[0]?.init.method).toBe("POST");
    expect(calls[0]?.init.body).toBeUndefined();
  });

  it("encodes ids that are not plain slugs", async () => {
    const { calls, request } = recorder();
    await getProvider(request, "a/b?c");
    expect(calls[0]?.path).toBe("/api/v1/intelligence/providers/a%2Fb%3Fc");
  });
});

describe("text helpers", () => {
  it("renders feed attributes as plain text, truncated", () => {
    expect(attributeText("<b>x</b>")).toBe("<b>x</b>");
    expect(attributeText(443)).toBe("443");
    expect(attributeText(true)).toBe("true");
    expect(attributeText({ a: 1 })).toBe('{"a":1}');
    expect(attributeText("x".repeat(400), 10)).toBe(`${"x".repeat(10)}…`);
    expect(attributeText(undefined)).toBe("");
  });

  it("only makes http(s) references clickable", () => {
    expect(safeHttpUrl("https://example.test/a")).toBe("https://example.test/a");
    expect(safeHttpUrl("http://example.test/a")).toBe("http://example.test/a");
    expect(safeHttpUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpUrl("data:text/html,<script>1</script>")).toBeNull();
    expect(safeHttpUrl("fixture:lab.json")).toBeNull();
    expect(safeHttpUrl("not a url")).toBeNull();
    expect(safeHttpUrl(null)).toBeNull();
    expect(safeHttpUrl("")).toBeNull();
  });
});
