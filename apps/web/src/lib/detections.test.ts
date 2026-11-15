import { describe, expect, it } from "vitest";

import { buildSignalQuery, EMPTY_FILTERS, parseCatalog, parseSignalDetail, parseSignalItem, parseSignalPage, parseSummary, pick, titleOf } from "./detections";
import { CATALOG_ADMIN, DETAIL, SIGNAL_LAB, SIGNAL_REAL, SUMMARY } from "./detections.fixtures";

describe("detection API parsing", () => {
  it("parses a signal and its page", () => {
    const s = parseSignalItem(SIGNAL_LAB);
    expect(s?.severity).toBe("medium");
    expect(s?.is_synthetic).toBe(true);
    const page = parseSignalPage({ items: [SIGNAL_LAB, SIGNAL_REAL], total: 2, limit: 25, offset: 0 });
    expect(page?.items.map((i) => i.origin)).toEqual(["lab_simulation", "derived"]);
  });

  it("refuses a synthetic flag that contradicts the origin", () => {
    expect(parseSignalItem({ ...SIGNAL_LAB, is_synthetic: false })).toBeNull();
    expect(parseSignalItem({ ...SIGNAL_REAL, is_synthetic: true })).toBeNull();
  });

  it("refuses unknown severities, origins and wrong types", () => {
    expect(parseSignalItem({ ...SIGNAL_LAB, severity: "urgent" })).toBeNull();
    expect(parseSignalItem({ ...SIGNAL_LAB, origin: "rumour" })).toBeNull();
    expect(parseSignalItem({ ...SIGNAL_LAB, confidence: "high" })).toBeNull();
    expect(parseSignalItem({ ...SIGNAL_LAB, mitre_techniques: [1] })).toBeNull();
    expect(parseSignalPage({ items: [{}], total: 1, limit: 25, offset: 0 })).toBeNull();
  });

  it("parses the detail with context, conditions and evidence", () => {
    const d = parseSignalDetail(DETAIL);
    expect(d?.context.conditions).toHaveLength(2);
    expect(d?.context.mitre[0]?.technique).toBe("T1046");
    expect(d?.evidence[0]?.log_file).toBe("conn.log");
    expect(parseSignalDetail({ ...DETAIL, context: { ...DETAIL.context, explanation: { en: "x" } } })).toBeNull();
    expect(parseSignalDetail({ ...DETAIL, evidence: [{ id: 1 }] })).toBeNull();
  });

  it("parses summary and catalog, rejecting missing counts", () => {
    expect(parseSummary(SUMMARY)?.by_origin.lab_simulation).toBe(1);
    expect(parseSummary({ ...SUMMARY, by_severity: { low: 1 } })).toBeNull();
    const c = parseCatalog(CATALOG_ADMIN);
    expect(c?.detectors).toHaveLength(6);
    expect(c?.detectors[0]?.config).not.toBeNull();
    expect(c?.detectors[1]?.config).toBeNull();
    expect(parseCatalog({ ...CATALOG_ADMIN, worker: { state: "running" } })).toBeNull();
  });

  it("picks the locale's text", () => {
    const s = parseSignalItem(SIGNAL_LAB)!;
    expect(titleOf(s, "tr")).toBe("Olası dikey port taraması");
    expect(titleOf(s, "en")).toBe("Possible vertical port scan");
    expect(pick({ en: "a", tr: "b" }, "en")).toBe("a");
  });
});

describe("signal query", () => {
  it("only sends set filters, converts local datetimes to UTC and fixes sorting", () => {
    expect(buildSignalQuery(EMPTY_FILTERS, 0)).toBe("sort=window_end&order=desc&limit=25&offset=0");
    const q = new URLSearchParams(
      buildSignalQuery({ ...EMPTY_FILTERS, detector: "dga", severity: "high", origin: "derived", src_ip: " 10.0.0.1 ",
        since: "2026-02-01T09:00", until: "2026-02-01T10:30" }, 50),
    );
    expect(q.get("detector")).toBe("dga");
    expect(q.get("severity")).toBe("high");
    expect(q.get("origin")).toBe("derived");
    expect(q.get("src_ip")).toBe("10.0.0.1");
    expect(q.get("since")).toBe("2026-02-01T09:00:00Z");
    expect(q.get("until")).toBe("2026-02-01T10:30:00Z");
    expect(q.get("offset")).toBe("50");
  });
});
