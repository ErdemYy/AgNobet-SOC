import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";
import { isUuid } from "@/lib/incidents";
import {
  ALLOWED_ALL,
  ANALYST_REF,
  ASSIGNEES,
  DETAIL,
  EVIDENCE,
  INCIDENT_ID,
  RELATED_ID,
  TIMELINE,
} from "@/lib/incidents.fixtures";
import { headerOf, json, renderWithSession, stubFetch, type Route } from "@/test-utils";

import { IncidentDetailView } from "./incident-detail-view";

vi.mock("next/navigation", () => ({ usePathname: () => `/incidents/${INCIDENT_ID}` }));

const BASE = `/api/v1/incidents/${INCIDENT_ID}`;
const XSS = "<script>alert(1)</script><img src=x onerror=alert(2)>";

const allowed = (over: Record<string, unknown> = {}) => ({ ...ALLOWED_ALL, ...over });
const detail = (over: Record<string, unknown> = {}) => ({ ...DETAIL, ...over });

function routes(overrides: Record<string, Route> = {}): Record<string, Route> {
  return {
    [`GET ${BASE}`]: () => json(200, DETAIL),
    [`GET ${BASE}/timeline`]: () => json(200, TIMELINE),
    [`GET ${BASE}/evidence`]: () => json(200, EVIDENCE),
    "GET /api/v1/incidents/assignees": () => json(200, ASSIGNEES),
    ...overrides,
  };
}

function ui(r: Record<string, Route>, { role = "admin", locale = "tr", id = INCIDENT_ID }: { role?: "admin" | "analyst"; locale?: "tr" | "en"; id?: string } = {}) {
  const f = stubFetch(r);
  renderWithSession(<IncidentDetailView id={id} labels={locale === "en" ? en.incidents : tr.incidents} locale={locale} />, role, f as unknown as typeof fetch);
  return f;
}

const ready = () => screen.findByTestId("incident-header");
const calls = (f: ReturnType<typeof stubFetch>, method: string, path: string) =>
  f.mock.calls.filter((c) => (c[1]?.method ?? "GET").toUpperCase() === method && new URL(String(c[0]), "http://x").pathname === path);
const bodyOf = (call: ReturnType<typeof calls>[number]) => JSON.parse(String(call[1]?.body)) as Record<string, unknown>;

describe("IncidentDetailView: page states", () => {
  it("shows the loading state first, without invented content", () => {
    ui(routes({ [`GET ${BASE}`]: () => new Promise<Response>(() => {}) }));
    expect(screen.getByTestId("incident-state")).toHaveAttribute("data-state", "loading");
    expect(screen.getByTestId("incident-loading")).toBeInTheDocument();
    expect(screen.queryByTestId("incident-header")).toBeNull();
    expect(screen.queryByTestId("incident-actions")).toBeNull();
  });

  it("does not call the API for an id that is not a UUID", () => {
    const f = ui(routes(), { id: "../../admin/users" });
    expect(screen.getByTestId("incident-not-found")).toBeInTheDocument();
    expect(f).not.toHaveBeenCalled();
  });

  it("answers 404 (also used for hidden incidents) with the not-found state", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(404, { error: "not_found" }) }));
    expect(await screen.findByTestId("incident-not-found")).toHaveTextContent(tr.incidents.detail.notFoundTitle);
    expect(screen.getByTestId("incident-back")).toHaveAttribute("href", "/incidents");
    expect(screen.queryByTestId("incident-actions")).toBeNull();
  });

  it("distinguishes an unavailable backend and can retry", async () => {
    let n = 0;
    ui(routes({ [`GET ${BASE}`]: () => (++n === 1 ? json(503, { error: "incidents_unavailable" }) : json(200, DETAIL)) }));
    expect(await screen.findByTestId("incident-unavailable")).toHaveTextContent(tr.incidents.detail.unavailableTitle);
    fireEvent.click(screen.getByTestId("incident-retry"));
    expect(await ready()).toBeInTheDocument();
  });

  it("shows a mapped error for other failures and for malformed responses", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, { ...DETAIL, score_breakdown: null }) }));
    expect(await screen.findByTestId("incident-error")).toHaveTextContent(tr.incidents.errors.malformed_response);
  });
});

/** A case as the Windows engine writes it when an alert opens one (soc_engine._live_incident). */
const LIVE_CASE = {
  origin: "lab_live", is_synthetic: false, rule_id: "live_alert_escalation", rules: ["live_alert_escalation"], detectors: ["distributed_flood"],
  title_en: "Isolated virtual lab: distributed_dos_candidate from 10.30.0.66", title_tr: "İzole sanal laboratuvar: 10.30.0.66 kaynağından distributed_dos_candidate",
  summary_en: "Opened by rule live_alert_escalation from a high lab_live alert (distributed_flood 1.1.0).",
  summary_tr: "live_alert_escalation kuralıyla lab_live kaynaklı high alarmdan açıldı (distributed_flood 1.1.0).",
  score_breakdown: { ...DETAIL.score_breakdown, components: [
    { id: "max_signal_severity", points: 65, max: 85, inputs: { max_severity: "high" } }, { id: "repeated_alerts", points: 5, max: 15, inputs: { alerts: 2 } },
    { id: "from_a_newer_version", points: 0, max: 5, inputs: { some_new_input: 1 } }] },
};

describe("B15: a case opened from an alert is told in words", () => {
  const CODE = /[a-z]+(?:_[a-z0-9]+)+/;
  it.each([
    ["tr", "Güvenli deneme: 10.30.0.66 kaynağından Çok kaynaktan yoğun paket (DDoS adayı)", "Bir uyarıdan açıldı. Önem: Yüksek · Kaynak: Güvenli deneme · Kontrol: Çok kaynaktan yoğun paket (DDoS) 1.1.0", "En yüksek önem", "en yüksek önem: Yüksek"],
    ["en", "Safe test: Many packets from many sources (DDoS candidate) from 10.30.0.66", "Opened from an alert. Severity: High · Source: Safe test · Check: Many packets from many sources (DDoS) 1.1.0", "Highest severity", "highest severity: High"],
  ] as const)("%s", async (locale, title, summary, component, input) => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail(LIVE_CASE)) }), { locale });
    const header = await ready();
    expect(within(header).getByTestId("incident-title")).toHaveTextContent(title);
    expect(within(header).getByTestId("incident-summary")).toHaveTextContent(summary);
    expect(header.textContent).not.toMatch(CODE);
    expect(header.querySelector("[data-code=live_alert_escalation]")).not.toBeNull();
    const parts = screen.getAllByTestId("risk-component");
    expect(parts[0]).toHaveTextContent(component);
    expect(parts[0]).toHaveTextContent(input);
    for (const part of parts) {
      expect(part.textContent).not.toMatch(CODE);
      expect(within(part).getByRole("meter").getAttribute("aria-label")).not.toMatch(CODE);
    }
    expect(parts[2]).toHaveAttribute("data-id", "from_a_newer_version");   // unknown: a plain word, the code stays in the data
  });
});

describe("IncidentDetailView: case content", () => {
  it("renders the header, summary and basis", async () => {
    ui(routes());
    const header = await ready();
    expect(within(header).getByTestId("incident-title")).toHaveTextContent(DETAIL.title_tr);
    expect(within(header).getByTestId("incident-status")).toHaveAttribute("data-value", "new");
    expect(within(header).getByTestId("incident-severity")).toHaveAttribute("data-value", "high");
    expect(within(header).getByTestId("incident-lab")).toBeInTheDocument();
    expect(within(header).getByTestId("incident-risk")).toHaveTextContent("77.5 · sezgisel");
    expect(within(header).getByTestId("incident-evidence-strength")).toHaveTextContent("0.62 · sezgisel");
    expect(within(header).getByTestId("incident-assignee")).toHaveTextContent(tr.incidents.unassigned);
    expect(within(header).getByTestId("incident-version")).toHaveTextContent("sürüm 3");
    expect(within(header).getByTestId("incident-summary")).toHaveTextContent("Olay bir inceleme dosyasıdır");
    const basis = within(header).getByTestId("incident-basis");
    expect(basis).toHaveTextContent("Keşif → SSH denemesi (sürüm 1.0.0) · yapılandırma 2026.11.1");
    expect(basis).toHaveAttribute("data-code", "recon_to_ssh");
    expect(within(header).queryByTestId("incident-overridden")).toBeNull();
    expect(screen.getByTestId("incident-not-compromise")).toHaveTextContent("kanıtı değildir");
    expect(screen.getByTestId("incident-lab-note")).toBeInTheDocument();
    expect(screen.getByTestId("incident-back")).toHaveAttribute("href", "/incidents");
  });

  it("marks an overridden severity and shows the computed one", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ severity: "low", severity_override: "low", severity_overridden: true })) }));
    expect(await screen.findByTestId("incident-overridden")).toHaveTextContent("analist tarafından değiştirildi");
    expect(screen.getByTestId("incident-overridden")).toHaveTextContent("Hesaplanan: Yüksek");
  });

  it("explains the risk score component by component", async () => {
    ui(routes());
    const box = await screen.findByTestId("risk-breakdown");
    const comps = within(box).getAllByTestId("risk-component");
    expect(comps.map((c) => c.getAttribute("data-id"))).toEqual(["impact", "confidence", "independent", "diversity", "correlation", "temporal", "repetition"]);
    expect(comps[0]).toHaveAttribute("data-points", "40");
    expect(comps[0]).toHaveTextContent("40 / 55");
    expect(comps[0]).toHaveTextContent(tr.incidents.risk.components.impact.hint);
    expect(within(comps[0]!).getByRole("meter")).toHaveAttribute("aria-valuenow", "40");
    expect(comps[5]).toHaveTextContent("4.5 / 5");
    expect(within(box).getByTestId("risk-raw")).toHaveTextContent("77.50");
    expect(within(box).getByTestId("risk-factor")).toHaveTextContent("iç ağda (×1.00)");
    expect(within(box).getByTestId("risk-score")).toHaveTextContent("77.5");
    expect(within(box).getByTestId("risk-band")).toHaveTextContent("Yüksek");
    expect(within(box).getByTestId("risk-bands")).toHaveTextContent("Kritik ≥ 80");
    expect(within(box).getByTestId("risk-heuristic-note")).toHaveTextContent("saldırı olasılığı değildir");
    const sigs = within(box).getAllByTestId("risk-signal");
    expect(sigs).toHaveLength(3);
    expect(sigs[2]).toHaveAttribute("data-counted", "false");
    expect(sigs[2]).toHaveTextContent("yinelenen – sayılmadı");
    expect(sigs[0]).toHaveTextContent("sayıldı");
  });

  it("marks signature matches with their Suricata SID and keeps behavior signals separate", async () => {
    const sig = { ...DETAIL.signals[1]!, id: "77777777-7777-5777-8777-777777777777", detector: "ids_signature",
      rule: "suricata_sid_9000001", mitre_techniques: [], rule_id: "signature_with_behavior", relation: null };
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ signals: [DETAIL.signals[0], sig] })) }));
    const rows = await screen.findAllByTestId("incident-signal-row");
    expect(within(rows[0]!).getByTestId("incident-signal-kind")).toHaveAttribute("data-value", "behavioral");
    expect(within(rows[0]!).queryByTestId("incident-signal-sid")).toBeNull();
    expect(within(rows[1]!).getByTestId("incident-signal-kind")).toHaveTextContent("İmza");
    expect(within(rows[1]!).getByTestId("incident-signal-sid")).toHaveTextContent("SID 9000001");
    expect(rows[1]).toHaveTextContent("İmza eşleşmesi + davranış");
  });

  it("lists associated signals with role, relation and independence", async () => {
    ui(routes());
    const rows = await screen.findAllByTestId("incident-signal-row");
    expect(rows).toHaveLength(3);
    expect(rows.map((r) => r.getAttribute("data-role"))).toEqual(["seed", "member", "duplicate"]);
    expect(within(rows[1]!).getByTestId("incident-signal-title")).toHaveTextContent("Olası SSH kaba kuvvet");
    expect(rows[1]).toHaveTextContent("ssh_bruteforce.failed_authentication");
    expect(rows[1]).toHaveTextContent("Keşif → SSH denemesi");
    expect(rows[1]).toHaveTextContent("Aynı hedefe tarama ve erişim");
    expect(rows[1]).toHaveTextContent("10.30.0.66 → 10.30.0.80:22");
    expect(rows[1]).toHaveTextContent("0.84 · sezgisel");
    expect(rows[2]).toHaveTextContent("yinelenen – sayılmadı");
    expect(within(rows[2]!).getByTestId("incident-signal-independence")).toHaveAttribute("data-counted", "false");
    expect(screen.getByTestId("incident-duplicates")).toHaveTextContent("1 yinelenen sinyal");
  });

  it("groups entities by role and links ATT&CK techniques safely", async () => {
    ui(routes());
    const entities = await screen.findAllByTestId("incident-entity");
    expect(entities.map((e) => [e.getAttribute("data-role"), e.getAttribute("data-kind")])).toEqual([
      ["actor", "ip"], ["target", "ip"], ["destination", "ip"], ["domain", "domain"],
    ]);
    const mitre = screen.getByTestId("incident-mitre");
    const links = within(mitre).getAllByTestId("incident-mitre-link");
    expect(links.map((a) => a.getAttribute("href"))).toEqual([
      "https://attack.mitre.org/techniques/T1046/",
      "https://attack.mitre.org/techniques/T1110/",
      "https://attack.mitre.org/techniques/T1071/004/",
    ]);
    for (const a of links) {
      expect(a).toHaveAttribute("target", "_blank");
      expect(a.getAttribute("rel")).toBe("noreferrer noopener");
    }
    expect(mitre).toHaveTextContent("T1071.004");
  });

  it("explains a missing technique mapping instead of inventing one", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ mitre_techniques: [] })) }));
    expect(await screen.findByTestId("incident-mitre-none")).toHaveTextContent(tr.incidents.mitre.none);
  });

  it("links a related closed incident", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ related_incident_id: RELATED_ID })) }));
    expect(await screen.findByTestId("incident-related-link")).toHaveAttribute("href", `/incidents/${RELATED_ID}`);
  });

  it("shows disposition and closure data of a closed incident", async () => {
    ui(
      routes({
        [`GET ${BASE}`]: () =>
          json(200, detail({ status: "closed", disposition: "benign_authorized", disposition_by: ANALYST_REF, disposition_at: "2026-11-15T09:00:00Z", closure_reason: "Pen-test window", closed_at: "2026-11-15T10:00:00Z", allowed: allowed({ transitions: [], assign: null, disposition: false, severity: false }) })),
      }),
    );
    expect(await screen.findByTestId("incident-disposition")).toHaveTextContent("Zararsız – yetkili etkinlik");
    expect(screen.getByTestId("incident-disposition")).toHaveTextContent("Ana Analist");
    expect(screen.getByTestId("incident-closure-reason")).toHaveTextContent("Pen-test window");
  });

  it("renders English text for the English locale", async () => {
    ui(routes(), { locale: "en" });
    expect(await screen.findByTestId("incident-title")).toHaveTextContent(DETAIL.title_en);
    expect(screen.getByTestId("incident-summary")).toHaveTextContent("not proof of compromise");
    expect(screen.getByTestId("incident-risk")).toHaveTextContent("77.5 · heuristic");
    expect(screen.getByTestId("risk-breakdown")).toHaveTextContent("Independent signals");
    const basis = await screen.findAllByTestId("timeline-basis");
    expect(basis.map((b) => b.textContent)).toContain("Event time");
    expect(screen.getByTestId("incident-actions")).toHaveTextContent("Analyst actions");
  });
});

describe("IncidentDetailView: timeline", () => {
  it("labels the time basis of every entry and localizes correlation explanations", async () => {
    ui(routes());
    const entries = await screen.findAllByTestId("timeline-entry");
    expect(entries.map((e) => [e.getAttribute("data-kind"), e.getAttribute("data-basis")])).toEqual([
      ["observations", "event"],
      ["signal_detected", "processing"],
      ["incident_created", "processing"],
      ["correlation_matched", "processing"],
      ["score_set", "processing"],
      ["score_changed", "processing"],
      ["assigned", "analyst"],
      ["note", "analyst"],
    ]);
    const basis = (i: number) => within(entries[i]!).getByTestId("timeline-basis");
    expect(basis(0)).toHaveTextContent("Olay zamanı");
    expect(basis(1)).toHaveTextContent("İşlem zamanı");
    expect(basis(6)).toHaveTextContent("Analist işlemi");
    expect(within(entries[0]!).getByTestId("timeline-time")).toHaveTextContent("2026-02-01 09:00:01 UTC → 2026-02-01 09:00:05 UTC");
    expect(entries[3]).toHaveTextContent("adresi 10.30.0.80 hedefini taradı");
    expect(entries[3]).toHaveTextContent("Aynı hedefe tarama ve erişim");
    expect(entries[4]).toHaveTextContent("Puan 77.5 · Yüksek");
    expect(entries[5]).toHaveTextContent("Puan 60.5 → 77.5");
    expect(entries[5]).toHaveTextContent("Önem Orta → Yüksek");
    expect(entries[6]).toHaveTextContent("Ada Admin");
    expect(entries[6]).toHaveTextContent("Atanan: Ana Analist");
    expect(within(entries[2]!).queryByTestId("timeline-actor")).toHaveTextContent("AğNöbet (otomatik)");
  });

  it("shows English correlation explanations in the English locale", async () => {
    ui(routes(), { locale: "en" });
    const entries = await screen.findAllByTestId("timeline-entry");
    expect(entries[3]).toHaveTextContent("scanned 10.30.0.80");
  });

  it("renders analyst notes as literal text, never as HTML", async () => {
    const body = `${XSS}\nsecond line`;
    ui(routes({ [`GET ${BASE}/timeline`]: () => json(200, { ...TIMELINE, entries: [...TIMELINE.entries.slice(0, -1), { ...TIMELINE.entries.at(-1), body }] }) }));
    const note = await screen.findByTestId("timeline-note-body");
    expect(note.textContent).toBe(body);
    expect(note.className).toContain("whitespace-pre-wrap");
    const timeline = screen.getByTestId("incident-timeline");
    expect(timeline.querySelector("script")).toBeNull();
    expect(timeline.querySelector("img")).toBeNull();
    expect(document.body.querySelector("script, img")).toBeNull();
  });

  it("renders a Windows note_added entry with a body and deduplicates repeated note IDs", async () => {
    const note = { ...TIMELINE.entries.at(-1), kind: "note_added", body: "Windows analyst note" };
    ui(routes({ [`GET ${BASE}/timeline`]: () => json(200, { ...TIMELINE, entries: [note, note] }) }));
    expect(await screen.findByTestId("timeline-note-body")).toHaveTextContent("Windows analyst note");
    expect(screen.getAllByTestId("timeline-note-body")).toHaveLength(1);
  });

  it("states a truncated timeline and has its own error state with retry", async () => {
    let n = 0;
    ui(routes({ [`GET ${BASE}/timeline`]: () => (++n === 1 ? json(500, { error: "boom" }) : json(200, { ...TIMELINE, truncated: true })) }));
    expect(await screen.findByTestId("timeline-error")).toHaveTextContent(tr.incidents.errors.unknown);
    expect(screen.getByTestId("incident-header")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("timeline-retry"));
    expect(await screen.findByTestId("timeline-truncated")).toBeInTheDocument();
    expect(screen.getAllByTestId("timeline-entry").length).toBeGreaterThan(0);
  });

  it("keeps unknown entry kinds visible instead of dropping them", async () => {
    ui(routes({ [`GET ${BASE}/timeline`]: () => json(200, { ...TIMELINE, entries: [{ ...TIMELINE.entries[1], kind: "future_kind" }] }) }));
    const entry = await screen.findByTestId("timeline-entry");
    expect(entry).toHaveAttribute("data-kind", "future_kind");
    expect(entry).toHaveTextContent(tr.incidents.unknownValue);
    expect(entry).not.toHaveTextContent("future_kind");
  });
});

describe("IncidentDetailView: evidence and provenance", () => {
  it("shows the chain, the PCAP run and listed/unavailable observations", async () => {
    ui(routes());
    const box = await screen.findByTestId("incident-evidence");
    await within(box).findByTestId("evidence-chain");
    const steps = within(within(box).getByTestId("evidence-chain")).getAllByRole("listitem").filter((li) => li.hasAttribute("data-step"));
    expect(steps.map((s) => s.getAttribute("data-step"))).toEqual(["pcap", "engine_record", "network_event", "detection_signal", "incident"]);
    expect(steps[0]).toHaveTextContent("PCAP");
    const run = within(box).getByTestId("evidence-run");
    expect(within(run).getByTestId("evidence-pcap")).toHaveTextContent("agnobet-correlation-scenarios.pcap");
    const hash = within(run).getByTestId("evidence-pcap-hash");
    expect(within(hash).getByText(`${"cd".repeat(8)}…`)).toBeVisible();
    expect(within(hash).getByRole("button")).toHaveAccessibleName(expect.stringContaining("cd".repeat(32)));
    expect(hash).toHaveAttribute("title", "cd".repeat(32));
    expect(run).toHaveTextContent("Suricata 7.0.8 · Zeek 7.0.4");
    expect(run).toHaveTextContent("Deneme kaydı");
    expect(within(box).getByTestId("evidence-sensors")).toHaveTextContent("lab-sensor-1");
    expect(within(box).getByTestId("evidence-count")).toHaveTextContent("1 / 80 listelenen gözlem");
    expect(within(box).getByTestId("evidence-unavailable")).toHaveTextContent("2 gözlem artık mevcut değil");
    const row = within(box).getByTestId("evidence-observation-row");
    expect(row).toHaveTextContent("zeek · flow/conn");
    expect(within(row).getByTestId("evidence-source")).toHaveTextContent("conn.log:7");
    expect(within(within(row).getByTestId("evidence-hash")).getByText(`${"ab".repeat(6)}…`)).toBeVisible();
    expect(within(row).getByTestId("evidence-hash")).toHaveAttribute("title", "ab".repeat(32));
    expect(row).toHaveTextContent("10.30.0.66:40000 → 10.30.0.80:20");
  });

  it("loads evidence with its own request and its own error state", async () => {
    let n = 0;
    const f = ui(routes({ [`GET ${BASE}/evidence`]: () => (++n === 1 ? json(503, { error: "incidents_unavailable" }) : json(200, EVIDENCE)) }));
    expect(await screen.findByTestId("evidence-error")).toHaveTextContent(tr.incidents.errors.incidents_unavailable);
    expect(screen.getByTestId("incident-risk")).toBeInTheDocument();
    expect(screen.getByTestId("incident-actions")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("evidence-retry"));
    expect(await screen.findByTestId("evidence-chain")).toBeInTheDocument();
    expect(calls(f, "GET", `${BASE}/evidence`)).toHaveLength(2);
  });

  it("shows the evidence loading state without blocking the page", async () => {
    ui(routes({ [`GET ${BASE}/evidence`]: () => new Promise<Response>(() => {}) }));
    await ready();
    expect(screen.getByTestId("evidence-loading")).toBeInTheDocument();
    expect(screen.getByTestId("risk-breakdown")).toBeInTheDocument();
  });
});

describe("IncidentDetailView: analyst actions are gated by `allowed`", () => {
  it("offers nothing but notes when only notes are allowed", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ allowed: allowed({ transitions: [], assign: null, disposition: false, severity: false }) })) }));
    await screen.findByTestId("incident-actions");
    expect(screen.getByTestId("action-note-body")).toBeInTheDocument();
    expect(screen.queryByTestId("action-assign")).toBeNull();
    expect(screen.queryByTestId("action-transition")).toBeNull();
    expect(screen.queryByTestId("action-disposition")).toBeNull();
    expect(screen.queryByTestId("action-severity")).toBeNull();
  });

  it("offers nothing at all when nothing is allowed", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ allowed: allowed({ transitions: [], assign: null, disposition: false, severity: false, note: false }) })) }));
    const panel = await screen.findByTestId("incident-actions");
    expect(panel).toHaveTextContent(tr.incidents.actions.none);
    expect(within(panel).queryByRole("button")).toBeNull();
  });

  it("admins may assign anyone: the select lists the users and an unassigned option", async () => {
    const f = ui(routes());
    const select = (await screen.findByTestId("action-assign-select")) as HTMLSelectElement;
    await waitFor(() => expect(within(select).getAllByRole("option")).toHaveLength(3));
    expect(within(select).getAllByRole("option").map((o) => o.textContent)).toEqual(["Atanmamış", "Ada Admin", "Ana Analist"]);
    expect(screen.queryByTestId("action-claim")).toBeNull();
    expect(screen.queryByTestId("action-release")).toBeNull();
    expect(screen.getByTestId("action-assign-submit")).toBeDisabled();

    f.mockClear();
    fireEvent.change(select, { target: { value: ANALYST_REF.id } });
    const updated = detail({ assignee: ANALYST_REF, version: 4 });
    f.mockImplementationOnce(async () => json(200, updated));
    fireEvent.click(screen.getByTestId("action-assign-submit"));
    expect(await screen.findByTestId("action-success")).toHaveTextContent(tr.incidents.actions.success.assign);
    const post = calls(f, "POST", `${BASE}/assign`)[0]!;
    expect(bodyOf(post)).toEqual({ expected_version: 3, assignee_id: ANALYST_REF.id });
    expect(headerOf(post[1], "X-CSRF-Token")).toBe("csrf-admin");
    expect(screen.getByTestId("incident-assignee")).toHaveTextContent("Ana Analist");
    expect(screen.getByTestId("incident-version")).toHaveTextContent("sürüm 4");
  });

  it("assigning 'Unassigned' sends null", async () => {
    const f = ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ assignee: ANALYST_REF })), [`POST ${BASE}/assign`]: () => json(200, detail({ version: 4 })) }));
    const select = (await screen.findByTestId("action-assign-select")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe(ANALYST_REF.id));
    fireEvent.change(select, { target: { value: "" } });
    fireEvent.click(screen.getByTestId("action-assign-submit"));
    await screen.findByTestId("action-success");
    expect(bodyOf(calls(f, "POST", `${BASE}/assign`)[0]!)).toEqual({ expected_version: 3, assignee_id: null });
  });

  it("analysts may claim an unassigned incident for themselves", async () => {
    const f = ui(
      routes({
        [`GET ${BASE}`]: () => json(200, detail({ allowed: allowed({ assign: "claim", transitions: [], disposition: false, severity: false }) })),
        [`POST ${BASE}/assign`]: () => json(200, detail({ assignee: ANALYST_REF, version: 4, allowed: allowed({ assign: "release" }) })),
      }),
      { role: "analyst" },
    );
    const claim = await screen.findByTestId("action-claim");
    expect(screen.queryByTestId("action-assign-select")).toBeNull();
    fireEvent.click(claim);
    expect(await screen.findByTestId("action-release")).toBeInTheDocument();
    expect(bodyOf(calls(f, "POST", `${BASE}/assign`)[0]!)).toEqual({ expected_version: 3, assignee_id: ANALYST_REF.id });
    expect(screen.queryByTestId("action-claim")).toBeNull();
  });

  it("analysts may release their own assignment", async () => {
    const f = ui(
      routes({
        [`GET ${BASE}`]: () => json(200, detail({ assignee: ANALYST_REF, allowed: allowed({ assign: "release", transitions: [], disposition: false, severity: false }) })),
        [`POST ${BASE}/assign`]: () => json(200, detail({ version: 4, allowed: allowed({ assign: "claim" }) })),
      }),
      { role: "analyst" },
    );
    fireEvent.click(await screen.findByTestId("action-release"));
    expect(await screen.findByTestId("action-claim")).toBeInTheDocument();
    expect(bodyOf(calls(f, "POST", `${BASE}/assign`)[0]!)).toEqual({ expected_version: 3, assignee_id: null });
  });

  it("offers only the server's transitions and labels reopening", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ status: "resolved", disposition: "false_positive", allowed: allowed({ transitions: ["closed", "investigating"], resolve_requires_disposition: false, assign: null }) })) }));
    const select = (await screen.findByTestId("action-transition-select")) as HTMLSelectElement;
    const labels = within(select).getAllByRole("option").map((o) => o.textContent);
    expect(labels).toEqual([tr.incidents.actions.transition.placeholder, "Kapatıldı", "Yeniden aç → İnceleniyor"]);
    expect(within(select).queryByRole("option", { name: "Yeni" })).toBeNull();
    expect(JSON.stringify(labels)).not.toMatch(/contain|engel|izole/i);
  });

  it("requires a reason to close, then sends the expected version and refreshes the case", async () => {
    const resolved = detail({ status: "resolved", disposition: "false_positive", allowed: allowed({ transitions: ["closed", "investigating"], resolve_requires_disposition: false, assign: null }) });
    const closed = detail({ status: "closed", version: 4, closure_reason: "Done", allowed: allowed({ transitions: ["investigating"], assign: null, disposition: false, severity: false }) });
    const f = ui(routes({ [`GET ${BASE}`]: () => json(200, resolved), [`POST ${BASE}/transition`]: () => json(200, closed) }));
    await screen.findByTestId("action-transition-select");
    await waitFor(() => expect(calls(f, "GET", `${BASE}/timeline`)).toHaveLength(1));

    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "closed" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    expect(await screen.findByText(tr.incidents.actions.reasonRequired)).toBeInTheDocument();
    expect(calls(f, "POST", `${BASE}/transition`)).toHaveLength(0);

    fireEvent.change(screen.getByTestId("action-transition-reason"), { target: { value: "  Done  " } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    expect(await screen.findByTestId("action-success")).toHaveTextContent(tr.incidents.actions.success.transition);
    expect(bodyOf(calls(f, "POST", `${BASE}/transition`)[0]!)).toEqual({ expected_version: 3, to_status: "closed", reason: "Done" });
    expect(screen.getByTestId("incident-status")).toHaveAttribute("data-value", "closed");
    expect(screen.getByTestId("incident-closure-reason")).toHaveTextContent("Done");
    await waitFor(() => expect(calls(f, "GET", `${BASE}/timeline`)).toHaveLength(2));
  });

  it("requires a reason to reopen but not for an ordinary triage", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ status: "resolved", disposition: "false_positive", allowed: allowed({ transitions: ["closed", "investigating"], resolve_requires_disposition: false, assign: null }) })) }));
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "investigating" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    expect(await screen.findByText(tr.incidents.actions.reasonRequired)).toBeInTheDocument();
  });

  it("sends an ordinary transition without a reason", async () => {
    const f = ui(routes({ [`POST ${BASE}/transition`]: () => json(200, detail({ status: "triaged", version: 4 })) }));
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "triaged" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    await screen.findByTestId("action-success");
    expect(bodyOf(calls(f, "POST", `${BASE}/transition`)[0]!)).toEqual({ expected_version: 3, to_status: "triaged" });
  });

  it("blocks resolving until a disposition is set", async () => {
    const f = ui(routes());
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "resolved" } });
    expect(screen.getByTestId("action-transition-hint")).toHaveTextContent(tr.incidents.actions.transition.needDisposition);
    expect(screen.getByTestId("action-transition-submit")).toBeDisabled();
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "triaged" } });
    expect(screen.queryByTestId("action-transition-hint")).toBeNull();
    expect(screen.getByTestId("action-transition-submit")).toBeEnabled();
    expect(calls(f, "POST", `${BASE}/transition`)).toHaveLength(0);
  });

  it("allows resolving once the disposition exists", async () => {
    ui(routes({ [`GET ${BASE}`]: () => json(200, detail({ disposition: "inconclusive", allowed: allowed({ resolve_requires_disposition: false }) })) }));
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "resolved" } });
    expect(screen.queryByTestId("action-transition-hint")).toBeNull();
    expect(screen.getByTestId("action-transition-submit")).toBeEnabled();
  });

  it("records an analyst disposition with a mandatory reason and says it is not a check conclusion", async () => {
    const f = ui(routes({ [`POST ${BASE}/disposition`]: () => json(200, detail({ disposition: "benign_authorized", disposition_by: ANALYST_REF, disposition_at: "2026-11-15T09:00:00Z", version: 4, allowed: allowed({ resolve_requires_disposition: false }) })) }));
    const block = await screen.findByTestId("action-disposition");
    expect(block).toHaveTextContent("kontrolün sonucu değildir");
    const options = within(screen.getByTestId("action-disposition-select")).getAllByRole("option").map((o) => o.textContent);
    expect(options.slice(1)).toEqual(["Doğru pozitif", "Yanlış uyarı", "Zararsız – yetkili etkinlik", "Belirsiz"]);

    fireEvent.click(screen.getByTestId("action-disposition-submit"));
    expect(await screen.findByText(tr.incidents.actions.selectRequired)).toBeInTheDocument();
    fireEvent.change(screen.getByTestId("action-disposition-select"), { target: { value: "benign_authorized" } });
    fireEvent.click(screen.getByTestId("action-disposition-submit"));
    expect(await screen.findByText(tr.incidents.actions.reasonRequired)).toBeInTheDocument();
    expect(calls(f, "POST", `${BASE}/disposition`)).toHaveLength(0);

    fireEvent.change(screen.getByTestId("action-disposition-reason"), { target: { value: "Authorized pen-test" } });
    fireEvent.click(screen.getByTestId("action-disposition-submit"));
    expect(await screen.findByTestId("action-success")).toHaveTextContent(tr.incidents.actions.success.disposition);
    expect(bodyOf(calls(f, "POST", `${BASE}/disposition`)[0]!)).toEqual({ expected_version: 3, disposition: "benign_authorized", reason: "Authorized pen-test" });
    expect(screen.getByTestId("incident-disposition")).toHaveTextContent("Zararsız – yetkili etkinlik");
    // resolving is now possible
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "resolved" } });
    expect(screen.queryByTestId("action-transition-hint")).toBeNull();
  });

  it("overrides the severity, and reverting to the computed value sends null", async () => {
    const f = ui(
      routes({
        [`POST ${BASE}/severity`]: (_url, init) => {
          const sent = JSON.parse(String(init.body)) as { severity: string | null };
          return json(200, sent.severity === null ? detail({ version: 5 }) : detail({ severity: "low", severity_override: "low", severity_overridden: true, version: 4 }));
        },
      }),
    );
    const select = (await screen.findByTestId("action-severity-select")) as HTMLSelectElement;
    expect(within(select).getAllByRole("option")[0]).toHaveTextContent("Hesaplanan (Yüksek)");
    expect(screen.getByTestId("action-severity-submit")).toBeDisabled();

    fireEvent.change(select, { target: { value: "low" } });
    fireEvent.click(screen.getByTestId("action-severity-submit"));
    expect(await screen.findByText(tr.incidents.actions.reasonRequired)).toBeInTheDocument();
    fireEvent.change(screen.getByTestId("action-severity-reason"), { target: { value: "Lab traffic" } });
    fireEvent.click(screen.getByTestId("action-severity-submit"));
    await waitFor(() => expect(screen.getByTestId("incident-overridden")).toBeInTheDocument());
    expect(bodyOf(calls(f, "POST", `${BASE}/severity`)[0]!)).toEqual({ expected_version: 3, severity: "low", reason: "Lab traffic" });
    expect((screen.getByTestId("action-severity-select") as HTMLSelectElement).value).toBe("low");

    fireEvent.change(screen.getByTestId("action-severity-select"), { target: { value: "computed" } });
    fireEvent.change(screen.getByTestId("action-severity-reason"), { target: { value: "Back to computed" } });
    fireEvent.click(screen.getByTestId("action-severity-submit"));
    await waitFor(() => expect(screen.queryByTestId("incident-overridden")).toBeNull());
    expect(bodyOf(calls(f, "POST", `${BASE}/severity`)[1]!)).toEqual({ expected_version: 4, severity: null, reason: "Back to computed" });
  });
});

describe("IncidentDetailView: failures, conflicts and idempotent notes", () => {
  it("shows the conflict notice on a stale version, never retries on its own and reloads on request", async () => {
    let incidentGets = 0;
    const f = ui(
      routes({
        [`GET ${BASE}`]: () => json(200, ++incidentGets === 1 ? DETAIL : detail({ version: 4, status: "triaged" })),
        [`POST ${BASE}/transition`]: () => json(409, { error: "incident_conflict" }),
      }),
    );
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "triaged" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    const notice = await screen.findByTestId("incident-conflict");
    expect(notice).toHaveTextContent(tr.incidents.conflict.message);
    expect(screen.queryByTestId("action-error")).toBeNull();
    expect(calls(f, "POST", `${BASE}/transition`)).toHaveLength(1);
    expect(screen.getByTestId("incident-version")).toHaveTextContent("sürüm 3");

    const timelineBefore = calls(f, "GET", `${BASE}/timeline`).length;
    fireEvent.click(screen.getByTestId("incident-conflict-reload"));
    await waitFor(() => expect(screen.getByTestId("incident-version")).toHaveTextContent("sürüm 4"));
    expect(screen.queryByTestId("incident-conflict")).toBeNull();
    expect(calls(f, "GET", `${BASE}`)).toHaveLength(2);
    expect(calls(f, "GET", `${BASE}/timeline`).length).toBe(timelineBefore + 1);
    expect(calls(f, "GET", `${BASE}/evidence`)).toHaveLength(2);
    expect(calls(f, "POST", `${BASE}/transition`)).toHaveLength(1);
    expect(screen.getByTestId("incident-status")).toHaveAttribute("data-value", "triaged");
  });

  it("maps other errors to a localized message and keeps the form usable", async () => {
    ui(routes({ [`POST ${BASE}/transition`]: () => json(403, { error: "not_assignee" }) }));
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "triaged" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    expect(await screen.findByTestId("action-error")).toHaveTextContent(tr.incidents.errors.not_assignee);
    expect(screen.queryByTestId("incident-conflict")).toBeNull();
    expect(screen.getByTestId("action-transition-submit")).toBeEnabled();
  });

  it("shows an unauthorized message for an unmapped 403", async () => {
    ui(routes({ [`POST ${BASE}/transition`]: () => json(403, { error: "something_new" }) }));
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "triaged" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    expect(await screen.findByTestId("action-error")).toHaveTextContent(tr.incidents.errors.forbidden);
  });

  it("disables every action while one is pending", async () => {
    let release: (r: Response) => void = () => {};
    const f = ui(routes({ [`POST ${BASE}/transition`]: () => new Promise<Response>((resolve) => (release = resolve)) }));
    await screen.findByTestId("action-transition-select");
    fireEvent.change(screen.getByTestId("action-transition-select"), { target: { value: "triaged" } });
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    await waitFor(() => expect(screen.getByTestId("action-transition-submit")).toBeDisabled());
    expect(screen.getByTestId("action-transition-submit")).toHaveAttribute("aria-busy", "true");
    for (const id of ["action-assign-submit", "action-disposition-submit", "action-severity-submit", "action-note-submit"]) {
      expect(screen.getByTestId(id)).toBeDisabled();
    }
    // a second click cannot start a second request
    fireEvent.click(screen.getByTestId("action-transition-submit"));
    expect(calls(f, "POST", `${BASE}/transition`)).toHaveLength(1);
    release(json(200, detail({ status: "triaged", version: 4 })));
    await screen.findByTestId("action-success");
    expect(screen.getByTestId("action-note-submit")).toBeEnabled();
  });

  it("adds a note with a client request id, a counter and a length limit, then reloads the timeline", async () => {
    const f = ui(routes({ [`POST ${BASE}/notes`]: () => json(201, { id: "n-1", incident_id: INCIDENT_ID, author: ANALYST_REF, body: "hello", created_at: "2026-11-15T09:00:00Z", created: true }) }));
    const area = (await screen.findByTestId("action-note-body")) as HTMLTextAreaElement;
    expect(area).toHaveAttribute("maxlength", "4000");
    expect(screen.getByTestId("action-note-counter")).toHaveTextContent("0 / 4000");
    fireEvent.click(screen.getByTestId("action-note-submit"));
    expect(await screen.findByText(tr.incidents.actions.notes.empty)).toBeInTheDocument();
    expect(calls(f, "POST", `${BASE}/notes`)).toHaveLength(0);

    const timelineBefore = calls(f, "GET", `${BASE}/timeline`).length;
    fireEvent.change(area, { target: { value: "hello" } });
    expect(screen.getByTestId("action-note-counter")).toHaveTextContent("5 / 4000");
    fireEvent.click(screen.getByTestId("action-note-submit"));
    expect(await screen.findByTestId("action-success")).toHaveTextContent(tr.incidents.actions.success.note);
    const sent = bodyOf(calls(f, "POST", `${BASE}/notes`)[0]!);
    expect(sent.body).toBe("hello");
    expect(isUuid(sent.client_request_id)).toBe(true);
    expect(sent).not.toHaveProperty("expected_version");
    expect(area.value).toBe("");
    await waitFor(() => expect(calls(f, "GET", `${BASE}/timeline`).length).toBe(timelineBefore + 1));
  });

  it("reuses the same client_request_id when a draft is retried after a network failure, and a new one after success", async () => {
    let n = 0;
    const ok = (body: string) => json(201, { id: "n-1", incident_id: INCIDENT_ID, author: ANALYST_REF, body, created_at: "2026-11-15T09:00:00Z", created: true });
    const f = ui(routes({ [`POST ${BASE}/notes`]: () => (++n === 1 ? Promise.reject(new TypeError("offline")) : ok("same text")) }));
    const area = (await screen.findByTestId("action-note-body")) as HTMLTextAreaElement;
    fireEvent.change(area, { target: { value: "same text" } });
    fireEvent.click(screen.getByTestId("action-note-submit"));
    expect(await screen.findByTestId("action-error")).toHaveTextContent(tr.incidents.errors.network_error);
    expect(area.value).toBe("same text");

    fireEvent.click(screen.getByTestId("action-note-submit"));
    expect(await screen.findByTestId("action-success")).toBeInTheDocument();
    const [first, second] = calls(f, "POST", `${BASE}/notes`).map((c) => bodyOf(c));
    expect(first!.client_request_id).toBe(second!.client_request_id);

    fireEvent.change(area, { target: { value: "next note" } });
    fireEvent.click(screen.getByTestId("action-note-submit"));
    await waitFor(() => expect(calls(f, "POST", `${BASE}/notes`)).toHaveLength(3));
    expect(bodyOf(calls(f, "POST", `${BASE}/notes`)[2]!).client_request_id).not.toBe(first!.client_request_id);
  });

  it("starts a new idempotency key when the text of a failed draft is edited", async () => {
    const f = ui(routes({ [`POST ${BASE}/notes`]: () => Promise.reject(new TypeError("offline")) }));
    const area = (await screen.findByTestId("action-note-body")) as HTMLTextAreaElement;
    fireEvent.change(area, { target: { value: "first" } });
    fireEvent.click(screen.getByTestId("action-note-submit"));
    await screen.findByTestId("action-error");
    fireEvent.change(area, { target: { value: "first, edited" } });
    fireEvent.click(screen.getByTestId("action-note-submit"));
    await waitFor(() => expect(calls(f, "POST", `${BASE}/notes`)).toHaveLength(2));
    const [a, b] = calls(f, "POST", `${BASE}/notes`).map((c) => bodyOf(c));
    expect(a!.client_request_id).not.toBe(b!.client_request_id);
  });

  it("uses English action text in the English locale", async () => {
    ui(routes(), { locale: "en" });
    await screen.findByTestId("action-transition-select");
    expect(screen.getByTestId("action-note")).toHaveTextContent("Add a note");
    expect(screen.getByTestId("action-disposition")).toHaveTextContent("not a check conclusion");
    expect(screen.getByTestId("action-severity-select")).toHaveTextContent("Computed (High)");
    const options = within(screen.getByTestId("action-disposition-select")).getAllByRole("option").map((o) => o.textContent);
    expect(options.slice(1)).toEqual(["True positive", "False alert", "Normal – authorized activity", "Inconclusive"]);
  });
});
