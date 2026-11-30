import { afterEach, describe, expect, it, vi } from "vitest";

import type { ApiCall, ApiResult, RequestFn } from "./api";
import {
  addNote,
  assignIncident,
  buildIncidentQuery,
  EMPTY_FILTERS,
  incidentPath,
  isFiltered,
  isReopen,
  isUuid,
  mitreUrl,
  newRequestId,
  parseAssignees,
  parseEvidence,
  parseIncidentDetail,
  parseIncidentItem,
  parseIncidentPage,
  parseNote,
  parseSummary,
  parseTimeline,
  readIncidentFilters,
  reasonRequired,
  setDisposition,
  setSeverity,
  summaryOf,
  titleOf,
  transitionIncident,
} from "./incidents";
import {
  ADMIN_REF,
  ASSIGNEES,
  DETAIL,
  EMPTY_SUMMARY,
  EVIDENCE,
  INCIDENT_ID,
  ITEM_LAB,
  ITEM_REAL,
  SUMMARY,
  TIMELINE,
} from "./incidents.fixtures";

describe("incident page scope", () => {
  it("preserves applied filters on a case link and rejects unknown values", () => {
    const filters = readIncidentFilters({
      signal: INCIDENT_ID, status: "open", origin: "lab_simulation", sort: "risk_score",
      since: "2026-03-01T09:50", until: "2026-03-01T10:00",
      severity: ["high", "critical"], return: "//example.invalid",
    });
    const target = new URL(incidentPath(filters, INCIDENT_ID), "http://127.0.0.1");
    expect(target.pathname).toBe(`/incidents/${INCIDENT_ID}`);
    expect(target.searchParams.has("return")).toBe(false);
    expect(target.searchParams.has("severity")).toBe(false);
    expect(readIncidentFilters(Object.fromEntries(target.searchParams))).toEqual(filters);
    expect(incidentPath(filters)).toBe(`/incidents${target.search}`);
    expect(readIncidentFilters({ since: "2026-02-30T00:00", status: "invalid" })).toEqual(EMPTY_FILTERS);
  });
});

describe("incident list parsing", () => {
  it("parses an item and a page", () => {
    const i = parseIncidentItem(ITEM_LAB);
    expect(i?.severity).toBe("high");
    expect(i?.risk_score).toBe(77.5);
    expect(i?.assignee).toBeNull();
    const page = parseIncidentPage({ items: [ITEM_LAB, ITEM_REAL], total: 2, limit: 25, offset: 0 });
    expect(page?.items.map((x) => x.origin)).toEqual(["lab_simulation", "derived"]);
    expect(page?.items[1]?.assignee?.display_name).toBe("Ana Analist");
  });

  it("rejects malformed items instead of rendering partial data", () => {
    expect(parseIncidentItem(null)).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, status: "contained" })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, severity: "urgent" })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, risk_score: "77" })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, id: "not-a-uuid" })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, score_basis: "probability" })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, mitre_techniques: [1] })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, assignee: { id: 1 } })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_LAB, disposition: "guilty" })).toBeNull();
    const missing: Record<string, unknown> = { ...ITEM_LAB };
    delete missing.title_tr;
    expect(parseIncidentItem(missing)).toBeNull();
    expect(parseIncidentPage({ items: [{}], total: 1, limit: 25, offset: 0 })).toBeNull();
    expect(parseIncidentPage({ items: [], total: "0", limit: 25, offset: 0 })).toBeNull();
  });

  it("refuses a synthetic flag that contradicts the origin", () => {
    expect(parseIncidentItem({ ...ITEM_LAB, is_synthetic: false })).toBeNull();
    expect(parseIncidentItem({ ...ITEM_REAL, is_synthetic: true })).toBeNull();
  });

  it("parses summary and assignees and rejects missing counts", () => {
    expect(parseSummary(SUMMARY)?.by_origin.lab_simulation).toBe(1);
    expect(parseSummary(EMPTY_SUMMARY)?.correlator.state).toBe("never_run");
    expect(parseSummary({ ...SUMMARY, by_status: { new: 1 } })).toBeNull();
    expect(parseSummary({ ...SUMMARY, correlator: { state: "running", last_heartbeat_at: null, config_version: null } })).toBeNull();
    expect(parseSummary({ ...SUMMARY, recent_changes: [{ incident_id: "x" }] })).toBeNull();
    expect(parseAssignees(ASSIGNEES)).toHaveLength(2);
    expect(parseAssignees({ items: [{ id: 1 }] })).toBeNull();
  });
});

describe("incident detail parsing", () => {
  it("parses the score breakdown, signals, entities and allowed actions", () => {
    const d = parseIncidentDetail(DETAIL);
    expect(d?.score_breakdown.components).toHaveLength(7);
    expect(d?.score_breakdown.bands.high).toBe(60);
    expect(d?.signals.map((s) => s.role)).toEqual(["seed", "member", "duplicate"]);
    expect(d?.entities.map((e) => e.role)).toContain("destination");
    expect(d?.allowed.assign).toBe("any");
    expect(d?.allowed.transitions).toEqual(["resolved", "triaged", "investigating"]);
    expect(d?.version).toBe(3);
  });

  it("rejects malformed details", () => {
    expect(parseIncidentDetail({ ...DETAIL, score_breakdown: { ...DETAIL.score_breakdown, basis: "probability" } })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, score_breakdown: { ...DETAIL.score_breakdown, components: [{ id: "x" }] } })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, score_breakdown: null })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, signals: [{ ...DETAIL.signals[0], role: "boss" }] })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, entities: [{ kind: "ip", value: "1.1.1.1", role: "owner" }] })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, allowed: { ...DETAIL.allowed, transitions: ["contained"] } })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, allowed: { ...DETAIL.allowed, assign: "everyone" } })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, related_incident_id: "nope" })).toBeNull();
    expect(parseIncidentDetail({ ...DETAIL, summary_en: 1 })).toBeNull();
  });

  it("parses timeline entries and tolerates unknown kinds but not unknown time bases", () => {
    const t = parseTimeline(TIMELINE);
    expect(t?.entries.map((e) => e.time_basis)).toContain("analyst");
    expect(t?.entries.find((e) => e.kind === "note")?.body).toContain("Second line");
    expect(parseTimeline({ ...TIMELINE, entries: [{ ...TIMELINE.entries[0], kind: "future_kind" }] })?.entries[0]?.kind).toBe("future_kind");
    expect(parseTimeline({ ...TIMELINE, entries: [{ ...TIMELINE.entries[0], details: null }] })?.entries[0]?.details).toEqual({});
    expect(parseTimeline({ ...TIMELINE, entries: [{ ...TIMELINE.entries[0], time_basis: "wall_clock" }] })).toBeNull();
    expect(parseTimeline({ ...TIMELINE, truncated: "no" })).toBeNull();
    // The referenced-users directory resolves assignee names in history entries.
    expect(parseTimeline(TIMELINE)?.users.map((u) => u.display_name)).toEqual(["Ada Admin", "Ana Analist"]);
    expect(parseTimeline({ ...TIMELINE, users: [{ id: 1 }] })).toBeNull();
    expect(parseTimeline({ ...TIMELINE, entries: [{ kind: "note" }] })).toBeNull();
  });

  it("parses the evidence chain and rejects broken observations", () => {
    const e = parseEvidence(EVIDENCE);
    expect(e?.chain).toEqual(["pcap", "engine_record", "network_event", "detection_signal", "incident"]);
    expect(e?.signals[0]?.observations[0]?.log_file).toBe("conn.log");
    expect(e?.signals[0]?.observations_unavailable).toBe(2);
    expect(e?.runs[0]?.pcap_sha256).toHaveLength(64);
    expect(parseEvidence({ ...EVIDENCE, signals: [{ ...EVIDENCE.signals[0], observations: [{ id: 1 }] }] })).toBeNull();
    expect(parseEvidence({ ...EVIDENCE, runs: [{ id: "x" }] })).toBeNull();
    expect(parseEvidence({ ...EVIDENCE, chain: "pcap" })).toBeNull();
  });

  it("parses a stored note", () => {
    const note = { id: "n1", incident_id: INCIDENT_ID, author: ADMIN_REF, body: "text", created_at: "2026-11-15T08:00:00Z", created: true };
    expect(parseNote(note)?.created).toBe(true);
    expect(parseNote({ ...note, created: "yes" })).toBeNull();
    expect(parseNote({ ...note, author: null })).toBeNull();
  });

  it("picks the locale's text", () => {
    const i = parseIncidentItem(ITEM_LAB)!;
    expect(titleOf(i, "tr")).toBe(ITEM_LAB.title_tr);
    expect(titleOf(i, "en")).toBe(ITEM_LAB.title_en);
    expect(summaryOf(DETAIL, "en")).toBe(DETAIL.summary_en);
    expect(summaryOf(DETAIL, "tr")).toBe(DETAIL.summary_tr);
  });
});

describe("incident query", () => {
  it("only sends set filters, fixes sorting and converts local datetimes to UTC", () => {
    expect(buildIncidentQuery(EMPTY_FILTERS, 0)).toBe("sort=last_observed_at&order=desc&limit=25&offset=0");
    const q = new URLSearchParams(
      buildIncidentQuery(
        { status: "investigating", severity: "high", assignee: "me", origin: "derived", rule: "recon_to_ssh", detector: "port_scan", since: "2026-02-01T09:00", until: "2026-02-01T10:30", sort: "risk_score" },
        50,
      ),
    );
    expect(q.getAll("status")).toEqual(["investigating"]);
    expect(q.get("severity")).toBe("high");
    expect(q.get("assignee")).toBe("me");
    expect(q.get("origin")).toBe("derived");
    expect(q.get("rule")).toBe("recon_to_ssh");
    expect(q.get("detector")).toBe("port_scan");
    expect(q.get("since")).toBe("2026-02-01T09:00:00Z");
    expect(q.get("until")).toBe("2026-02-01T10:30:00Z");
    expect(q.get("sort")).toBe("risk_score");
    expect(q.get("order")).toBe("desc");
    expect(q.get("offset")).toBe("50");
  });

  it("expands the open filter to every non-final status", () => {
    const q = new URLSearchParams(buildIncidentQuery({ ...EMPTY_FILTERS, status: "open" }, 0));
    expect(q.getAll("status")).toEqual(["new", "triaged", "investigating"]);
  });

  it("does not treat the sort order as a narrowing filter", () => {
    expect(isFiltered(EMPTY_FILTERS)).toBe(false);
    expect(isFiltered({ ...EMPTY_FILTERS, sort: "risk_score" })).toBe(false);
    expect(isFiltered({ ...EMPTY_FILTERS, rule: "dga_to_beacon" })).toBe(true);
  });
});

describe("lifecycle helpers", () => {
  it("knows when a reason is required", () => {
    expect(reasonRequired("new", "resolved")).toBe(true);
    expect(reasonRequired("investigating", "resolved")).toBe(true);
    expect(reasonRequired("resolved", "closed")).toBe(true);
    expect(reasonRequired("resolved", "investigating")).toBe(true);
    expect(reasonRequired("closed", "investigating")).toBe(true);
    expect(reasonRequired("new", "triaged")).toBe(false);
    expect(reasonRequired("triaged", "investigating")).toBe(false);
    expect(isReopen("resolved", "investigating")).toBe(true);
    expect(isReopen("closed", "investigating")).toBe(true);
    expect(isReopen("new", "investigating")).toBe(false);
  });

  it("builds attack.mitre.org links only for well-formed technique ids", () => {
    expect(mitreUrl("T1046")).toBe("https://attack.mitre.org/techniques/T1046/");
    expect(mitreUrl("T1071.004")).toBe("https://attack.mitre.org/techniques/T1071/004/");
    expect(mitreUrl("javascript:alert(1)")).toBeNull();
    expect(mitreUrl("T10")).toBeNull();
    expect(mitreUrl("T1046/../x")).toBeNull();
  });

  it("validates UUIDs strictly", () => {
    expect(isUuid(INCIDENT_ID)).toBe(true);
    expect(isUuid("a1111111-1111-4111-8111-11111111111")).toBe(false);
    expect(isUuid("../admin")).toBe(false);
    expect(isUuid(5)).toBe(false);
  });
});

describe("request ids", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("generates v4 UUIDs", () => {
    const id = newRequestId();
    expect(isUuid(id)).toBe(true);
    expect(newRequestId()).not.toBe(id);
  });

  it("falls back to getRandomValues where randomUUID is unavailable (insecure contexts)", () => {
    vi.stubGlobal("crypto", {
      getRandomValues: (b: Uint8Array) => {
        b.fill(0xab);
        return b;
      },
    });
    const id = newRequestId();
    expect(id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  });
});

describe("mutation requests", () => {
  function recorder() {
    const calls: { path: string; init: ApiCall<unknown> }[] = [];
    const request = (async (path: string, init: ApiCall<unknown>) => {
      calls.push({ path, init });
      return { ok: false, failure: { kind: "network" } } as ApiResult<never>;
    }) as unknown as RequestFn;
    return { calls, request };
  }

  it("names the expected version in every state change", async () => {
    const { calls, request } = recorder();
    await assignIncident(request, INCIDENT_ID, 3, ADMIN_REF.id);
    await assignIncident(request, INCIDENT_ID, 3, null);
    await transitionIncident(request, INCIDENT_ID, 4, "resolved", "  done  ");
    await transitionIncident(request, INCIDENT_ID, 4, "triaged", "   ");
    await setDisposition(request, INCIDENT_ID, 5, "false_positive", " scanner ");
    await setSeverity(request, INCIDENT_ID, 6, null, "revert");
    await setSeverity(request, INCIDENT_ID, 6, "low", "lab only");
    const bodies = calls.map((c) => c.init.body);
    expect(calls.every((c) => c.init.method === "POST")).toBe(true);
    expect(calls.map((c) => c.path)).toEqual([
      `/api/v1/incidents/${INCIDENT_ID}/assign`,
      `/api/v1/incidents/${INCIDENT_ID}/assign`,
      `/api/v1/incidents/${INCIDENT_ID}/transition`,
      `/api/v1/incidents/${INCIDENT_ID}/transition`,
      `/api/v1/incidents/${INCIDENT_ID}/disposition`,
      `/api/v1/incidents/${INCIDENT_ID}/severity`,
      `/api/v1/incidents/${INCIDENT_ID}/severity`,
    ]);
    expect(bodies).toEqual([
      { expected_version: 3, assignee_id: ADMIN_REF.id },
      { expected_version: 3, assignee_id: null },
      { expected_version: 4, to_status: "resolved", reason: "done" },
      { expected_version: 4, to_status: "triaged" },
      { expected_version: 5, disposition: "false_positive", reason: "scanner" },
      { expected_version: 6, severity: null, reason: "revert" },
      { expected_version: 6, severity: "low", reason: "lab only" },
    ]);
  });

  it("posts notes with the caller's idempotency key and the untouched text", async () => {
    const { calls, request } = recorder();
    await addNote(request, INCIDENT_ID, "11111111-1111-4111-8111-111111111111", "  line 1\nline 2 ");
    expect(calls[0]?.path).toBe(`/api/v1/incidents/${INCIDENT_ID}/notes`);
    expect(calls[0]?.init.body).toEqual({ client_request_id: "11111111-1111-4111-8111-111111111111", body: "  line 1\nline 2 " });
  });
});
