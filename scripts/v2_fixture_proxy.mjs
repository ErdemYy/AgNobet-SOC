#!/usr/bin/env node
/**
 * AğNöbet 2.0 — TEST FIXTURE / DEMO data proxy (design review only, never part of a deployment).
 *
 * Sits between the web app and a local, throwaway Windows-profile API:
 *   web (NEXT_PUBLIC_AGNOBET_DATA_PROFILE=fixture, AGNOBET_API_INTERNAL_URL=http://127.0.0.1:47633)
 *     -> this proxy :47633 -> real local API :47632
 * Start the API with scripts/v2_fixture_api.py and pass the profile folder it prints. The proxy is fail-closed:
 *   - the upstream must be loopback and must prove that it serves that throwaway profile (shared random token), at start
 *     and again before anything is forwarded, so an installed or production API is never read or written;
 *   - sign-in and sign-out are the only writes that are forwarded; every other write is answered 403 here.
 * Only the read endpoints listed in FIXTURE_ROUTES are answered here, with values that are visibly fixtures: documentation address ranges
 * (RFC 5737 203.0.113.0/24, private 10.20.0.0/24), deterministic series (no random numbers), and a
 * `fixture: "AGNOBET_TEST_FIXTURE"` marker in every body. The web build in this profile labels every screen DEMO.
 *
 * The shapes reuse the app's own unit-test fixtures (apps/web/src/lib/*.fixtures.ts) so they stay contract-valid.
 *
 *   node scripts/v2_fixture_proxy.mjs --profile <folder printed by v2_fixture_api.py>
 */
import { readFileSync } from "node:fs";
import http from "node:http";
import path from "node:path";

import * as det from "../apps/web/src/lib/detections.fixtures.ts";
import * as inc from "../apps/web/src/lib/incidents.fixtures.ts";
import * as ml from "../apps/web/src/lib/ml.fixtures.ts";

const arg = (name, fallback) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : fallback; };
const PORT = 47633;   // fixed: the web build's profile guard (src/lib/data-profile.ts) knows fixtures by this port
const UPSTREAM = new URL(arg("--upstream", "http://127.0.0.1:47632"));
const refuse = (why) => { console.error(`refused: ${why}`); process.exit(2); };
if (UPSTREAM.protocol !== "http:" || UPSTREAM.hostname !== "127.0.0.1") refuse("the upstream must be http://127.0.0.1");
const PROFILE = arg("--profile", null);
if (!PROFILE) refuse("--profile <folder printed by scripts/v2_fixture_api.py> is required");
let TOKEN = "";
try { TOKEN = readFileSync(path.join(PROFILE, "DISPOSABLE_FIXTURE_PROFILE"), "utf8").trim(); } catch { refuse("that folder is not a throwaway fixture profile"); }
if (!/^[0-9a-f]{32}$/.test(TOKEN)) refuse("that folder is not a throwaway fixture profile");
const MARK = "AGNOBET_TEST_FIXTURE";

const minutesAgo = (m) => new Date(Date.now() - m * 60_000).toISOString();
const uuid = (n) => `f1x70000-0000-4000-8000-${String(n).padStart(12, "0")}`.replace("f1x7", "f1a7");

// ---------- Signals (detections API) ----------
const SIGNAL_DEFS = [
  { n: 1, detector: "outbound_transfer", rule: "unusual_upload", severity: "critical", confidence: 0.91, src: "10.20.0.14", dst: "203.0.113.67", port: 443, ago: 6,
    en: "Unusual outbound transfer to an external endpoint", tr: "Harici uca olağandışı veri aktarımı",
    xen: "10.20.0.14 sent 1.9 GB to 203.0.113.67 in 10 minutes, 14× its 7-day median.", xtr: "10.20.0.14, 10 dakikada 203.0.113.67 adresine 1,9 GB gönderdi; 7 günlük ortancasının 14 katı." },
  { n: 2, detector: "dns_tunneling", rule: "long_labels", severity: "high", confidence: 0.82, src: "10.20.0.11", dst: "10.20.0.1", port: 53, ago: 15,
    en: "Unusual DNS queries (possible tunnelling)", tr: "Olağandışı DNS sorguları (olası tünelleme)",
    xen: "212 queries with 48+ character labels to one domain in 5 minutes.", xtr: "5 dakikada tek bir alan adına 48+ karakter etiketli 212 sorgu." },
  { n: 3, detector: "port_scan", rule: "vertical", severity: "high", confidence: 0.78, src: "10.20.0.10", dst: "10.20.0.20", port: null, ago: 28,
    en: "Possible vertical port scan", tr: "Olası dikey port taraması",
    xen: "10.20.0.10 tried 40 distinct ports on 10.20.0.20 within 60 s.", xtr: "10.20.0.10, 60 saniyede 10.20.0.20 üzerinde 40 farklı portu denedi." },
  { n: 4, detector: "beaconing", rule: "periodic", severity: "medium", confidence: 0.64, src: "10.20.0.30", dst: "203.0.113.90", port: 8443, ago: 41,
    en: "Periodic connections (possible beaconing)", tr: "Düzenli aralıklı bağlantılar (olası beacon)",
    xen: "Connections every 60 s ± 2 s for 35 minutes.", xtr: "35 dakika boyunca 60 sn ± 2 sn aralıklarla bağlantı." },
  { n: 5, detector: "dga", rule: "entropy", severity: "low", confidence: 0.55, src: "10.20.0.12", dst: "10.20.0.1", port: 53, ago: 52,
    en: "High-entropy domain lookups", tr: "Yüksek entropili alan adı sorguları",
    xen: "9 NXDOMAIN answers for random-looking names.", xtr: "Rastgele görünen adlar için 9 NXDOMAIN yanıtı." },
];
const signalItem = (d) => ({
  ...det.SIGNAL_REAL, id: uuid(d.n), detector: d.detector, rule: d.rule, title_en: d.en, title_tr: d.tr, severity: d.severity,
  confidence: d.confidence, src_ip: d.src, dst_ip: d.dst, dst_port: d.port, detected_at: minutesAgo(d.ago),
  window_start: minutesAgo(d.ago + 2), window_end: minutesAgo(d.ago), evidence_count: 12 + d.n, origin: "derived", is_synthetic: false,
  mitre_techniques: [],
});
const signalDetail = (d) => ({
  ...det.DETAIL, ...signalItem(d),
  first_observed_at: minutesAgo(d.ago + 2), last_observed_at: minutesAgo(d.ago),
  context: { ...det.CONTEXT, rule: d.rule, title: { en: d.en, tr: d.tr },
    conditions: [{ id: "fixture_condition", metric: "fixture_metric", operator: ">=", threshold: 1, observed: 1, met: true, required: true }],
    metrics: { fixture_metric: 1 }, explanation: { en: `[TEST FIXTURE] ${d.xen}`, tr: `[TEST FIXTURE] ${d.xtr}` },
    mitre: [], mitre_note: null, entity: { kind: "host_pair", src_ip: d.src, dst_ip: d.dst },
    window: { start: minutesAgo(d.ago + 2), end: minutesAgo(d.ago), first_observed_at: minutesAgo(d.ago + 2), last_observed_at: minutesAgo(d.ago) } },
  evidence: [], evidence_listed: 0, evidence_unavailable: 0,
});

function signalsPage(url) {
  const q = url.searchParams;
  const items = SIGNAL_DEFS.map(signalItem).filter(s =>
    (!q.get("severity") || s.severity === q.get("severity"))
    && (!q.get("origin") || s.origin === q.get("origin"))
    && (!q.get("detector") || s.detector === q.get("detector"))
    && (!q.get("src_ip") || s.src_ip === q.get("src_ip")) && within(q, s.detected_at));
  const limit = Number(q.get("limit") ?? 25), offset = Number(q.get("offset") ?? 0);
  return { items: items.slice(offset, offset + limit), total: items.length, limit, offset };
}
const detectionSummary = () => {
  const items = SIGNAL_DEFS.map(signalItem);
  const by = (k, keys) => Object.fromEntries(keys.map(v => [v, items.filter(s => s[k] === v).length]));
  return { ...det.SUMMARY, total: items.length, by_severity: by("severity", ["info", "low", "medium", "high", "critical"]),
    by_detector: { ...det.SUMMARY.by_detector, ...by("detector", ["port_scan", "beaconing", "dns_tunneling", "dga", "outbound_transfer"]) },
    by_origin: { derived: items.length, lab_simulation: 0 }, synthetic: 0, recent_detectors: ["outbound_transfer", "dns_tunneling"],
    range: { first_window_start: minutesAgo(54), last_window_end: minutesAgo(6), last_detected_at: minutesAgo(6) } };
};

// ---------- Incidents ----------
const INCIDENTS = [
  { n: 11, severity: "critical", status: "new", risk: 88, anchor: "10.20.0.14", ago: 5, rule: "repeated_activity", relation: "same_entity", en: "Data exfiltration suspicion on 10.20.0.14", tr: "10.20.0.14 üzerinde veri sızdırma şüphesi", signals: [1, 4] },
  { n: 12, severity: "high", status: "investigating", risk: 71, anchor: "10.20.0.11", ago: 14, rule: "dns_tunnel_to_outbound", relation: "same_internal_host", en: "DNS tunnelling followed by an outbound transfer", tr: "DNS tünelleme ardından dışa aktarım", signals: [2, 1] },
  { n: 13, severity: "high", status: "triaged", risk: 64, anchor: "10.20.0.10", ago: 27, rule: "recon_to_suspicious_comm", relation: "same_internal_host", en: "Reconnaissance against the file server", tr: "Dosya sunucusuna yönelik keşif", signals: [3] },
  { n: 14, severity: "medium", status: "investigating", risk: 47, anchor: "10.20.0.30", ago: 40, rule: "repeated_activity", relation: "same_entity", en: "Periodic outbound sessions", tr: "Düzenli dışa giden oturumlar", signals: [4] },
  { n: 15, severity: "low", status: "new", risk: 22, anchor: "10.20.0.12", ago: 51, rule: "dga_to_beacon", relation: "dns_resolution", en: "Suspicious domain lookups", tr: "Şüpheli alan adı sorguları", signals: [5] },
];
const defsOf = (d) => d.signals.map(n => SIGNAL_DEFS.find(x => x.n === n));
/** Score components scaled to the fixture's risk; the score is always the sum of what the screen lists. */
const breakdown = (d) => {
  const components = inc.COMPONENTS.map(c => ({ ...c, points: Math.min(c.max, Math.round(c.points * d.risk / 7.75) / 10),
    inputs: c.id === "impact" ? { highest_severity: d.severity } : c.id === "correlation" ? { rule: d.rule } : c.id === "diversity" ? { detectors: defsOf(d).map(x => x.detector).join(",") }
      : c.id === "independent" ? { effective_signals: d.signals.length, signals: d.signals.length, duplicates: 0 } : c.inputs }));
  const raw = Math.round(components.reduce((a, c) => a + c.points, 0) * 10) / 10;
  return { ...inc.BREAKDOWN, components, raw, score: raw, severity: d.severity,
    signals: d.signals.map((n, i) => ({ signal_id: uuid(n), role: i ? "member" : "seed", independence: 1, counted: true })) };
};
const incidentItem = (d) => ({
  ...inc.ITEM_REAL, id: uuid(d.n), title_en: d.en, title_tr: d.tr, status: d.status, severity: d.severity, computed_severity: d.severity,
  risk_score: breakdown(d).score, anchor_ip: d.anchor, detectors: [...new Set(defsOf(d).map(x => x.detector))], rules: [d.rule], rule_id: d.rule,
  first_observed_at: minutesAgo(d.ago + 6), last_observed_at: minutesAgo(d.ago), created_at: minutesAgo(d.ago), updated_at: minutesAgo(d.ago),
  assignee: d.status === "investigating" ? inc.ANALYST_REF : null, signal_count: d.signals.length, origin: "derived", is_synthetic: false,
});
const memberSignals = (d) => defsOf(d).map((x, i) => ({
  ...inc.SIGNALS[0], id: uuid(x.n), detector: x.detector, rule: x.rule, title_en: x.en, title_tr: x.tr, severity: x.severity, confidence: x.confidence,
  src_ip: x.src, dst_ip: x.dst, dst_port: x.port, first_observed_at: minutesAgo(x.ago + 2), last_observed_at: minutesAgo(x.ago), detected_at: minutesAgo(x.ago),
  evidence_count: 2, mitre_techniques: [], role: i ? "member" : "seed", rule_id: i ? d.rule : null, relation: i ? d.relation : null, partner_signal_id: i ? uuid(d.signals[0]) : null,
}));
const incidentDetail = (d) => ({
  ...inc.DETAIL, ...incidentItem(d),
  summary_en: `[TEST FIXTURE] ${defsOf(d)[0].xen} An incident is an investigation case, not proof of compromise.`,
  summary_tr: `[TEST FIXTURE] ${defsOf(d)[0].xtr} Olay bir inceleme dosyasıdır, ele geçirilmenin kanıtı değildir.`,
  score_breakdown: breakdown(d), signals: memberSignals(d), duplicate_count: 0,
  entities: [{ kind: "ip", value: d.anchor, role: "actor" }, ...[...new Set(defsOf(d).map(x => x.dst))].map(value => ({ kind: "ip", value, role: "destination" }))],
  // The proxy forwards no incident write, so the screen offers none.
  allowed: { transitions: [], resolve_requires_disposition: true, assign: null, disposition: false, severity: false, note: false },
});
const incidentTimeline = (d) => {
  const base = { end_time: null, actor: null, actor_type: null, signal_id: null, from_status: null, to_status: null, version: null, details: {}, note_id: null, body: null };
  const score = breakdown(d).score;
  return { incident_id: uuid(d.n), truncated: false, users: [inc.ANALYST_REF], entries: [
    ...defsOf(d).map(x => ({ ...base, kind: "observations", time: minutesAgo(x.ago + 2), end_time: minutesAgo(x.ago), time_basis: "event", signal_id: uuid(x.n),
      details: { detector: x.detector, rule: x.rule, title_en: x.en, title_tr: x.tr, evidence_count: 2, src_ip: x.src, dst_ip: x.dst } })),
    { ...base, kind: "incident_created", time: minutesAgo(d.ago), time_basis: "processing", actor_type: "system", to_status: "new", version: 1,
      details: { rule: d.rule, rule_version: "1.0.0", config_version: "2026.11.1" } },
    { ...base, kind: "score_set", time: minutesAgo(d.ago), time_basis: "processing", actor_type: "system", version: 1, details: { score, severity: d.severity } },
    ...(d.status === "investigating" ? [{ ...base, kind: "status_changed", time: minutesAgo(d.ago - 2), time_basis: "analyst", actor: inc.ANALYST_REF, actor_type: "user",
      from_status: "new", to_status: "investigating", version: 2, details: {} }] : []),
  ] };
};
const incidentEvidence = (d) => ({
  ...inc.EVIDENCE, incident_id: uuid(d.n),
  runs: [{ ...inc.EVIDENCE.runs[0], pcap_name: "TEST-FIXTURE-no-real-capture.pcap", analyzed_at: minutesAgo(d.ago), persisted_at: minutesAgo(d.ago) }],
  sensors: [{ ...inc.EVIDENCE.sensors[0], name: "TEST FIXTURE" }],
  signals: memberSignals(d).map((m) => ({ ...inc.EVIDENCE.signals[0], ...m, observations_listed: 2, observations_unavailable: 0,
    observations: [0, 1].map(i => ({ ...inc.EVIDENCE_OBS, id: uuid(Number(m.id.slice(-12)) * 100 + d.n * 10000 + i), observed_at: i ? m.last_observed_at : m.first_observed_at,
      src_ip: m.src_ip, src_port: 40000 + i, dst_ip: m.dst_ip, dst_port: m.dst_port, line_number: i + 1 })) })),
});
const within = (q, at) => (!q.get("since") || Date.parse(at) >= Date.parse(q.get("since"))) && (!q.get("until") || Date.parse(at) <= Date.parse(q.get("until")));
const RANK = ["info", "low", "medium", "high", "critical"];
function incidentsPage(url) {
  const q = url.searchParams;
  const statuses = q.getAll("status").flatMap(v => (v === "open" ? ["new", "triaged", "investigating"] : [v]));
  const sort = q.get("sort") ?? "last_observed_at";
  const key = (i) => (sort === "risk_score" ? i.risk_score : sort === "severity" ? RANK.indexOf(i.severity) : Date.parse(i[sort] ?? i.last_observed_at));
  const items = INCIDENTS.map(incidentItem).filter(i => (!statuses.length || statuses.includes(i.status))
    && (!q.get("severity") || i.severity === q.get("severity")) && (!q.get("origin") || i.origin === q.get("origin"))
    && (!q.get("rule") || i.rule_id === q.get("rule")) && (!q.get("detector") || i.detectors.includes(q.get("detector")))
    && (!q.get("assignee") || (q.get("assignee") === "unassigned" && !i.assignee))
    && (!q.get("signal_id") || INCIDENTS.find(d => uuid(d.n) === i.id).signals.some(n => uuid(n) === q.get("signal_id")))
    && within(q, i.last_observed_at)).sort((a, b) => key(b) - key(a));
  const limit = Number(q.get("limit") ?? 25), offset = Number(q.get("offset") ?? 0);
  return { items: items.slice(offset, offset + limit), total: items.length, limit, offset };
}
const incidentSummary = () => {
  const items = INCIDENTS.map(incidentItem);
  const sev = ["info", "low", "medium", "high", "critical"];
  const by = (k, keys, list = items) => Object.fromEntries(keys.map(v => [v, list.filter(s => s[k] === v).length]));
  const open = items.filter(i => ["new", "triaged", "investigating"].includes(i.status));
  return { ...inc.SUMMARY, total: items.length, open: open.length, by_status: by("status", ["new", "triaged", "investigating", "resolved", "closed"]),
    by_severity: by("severity", sev), open_by_severity: by("severity", sev, open), by_origin: { derived: items.length, lab_simulation: 0 },
    assigned_to_me: 0, unassigned_open: open.filter(i => !i.assignee).length,
    recent_changes: [
      { incident_id: uuid(11), title_en: INCIDENTS[0].en, title_tr: INCIDENTS[0].tr, action: "incident_created", actor_type: "system", occurred_at: minutesAgo(5) },
      { incident_id: uuid(12), title_en: INCIDENTS[1].en, title_tr: INCIDENTS[1].tr, action: "assigned", actor_type: "user", occurred_at: minutesAgo(12) },
    ],
    correlator: { state: "active", last_heartbeat_at: minutesAgo(1), config_version: "2026.11.1" } };
};

// ---------- Sensors, ML ----------
const sensor = (n, name, kind) => ({
  id: uuid(n), name, kind, mode: "remote", status: "active", status_reason: "recent_ingestion", engine_version: null, config_version: null,
  description: "TEST FIXTURE", hostname: null, network_scope: null, registered_at: minutesAgo(600), updated_at: minutesAgo(2),
  last_activity_at: minutesAgo(1), last_traffic_at: minutesAgo(1), observation_count: 18420 + n, enabled: true, analyst_visible: true,
});
const sensors = () => ({ items: [sensor(21, "yerel-sensor-01", "zeek"), sensor(22, "yerel-sensor-02", "suricata")], active_window_minutes: 15 });

// ---------- Live snapshot (agnobet.live.v1), deterministic ----------
const TAGS = { hub: "3fa27c01", gw: "0b19e4d2", pc1: "7c4e1a90", pc2: "a81f33c5", srv: "5d02b7e8", mob: "e6c9104b", ext: "9b7d2f60", ext2: "c4a85e13", mc: "f0e1d2c3" };
const DEVICES = [
  ["hub", "local", "private", 40210], ["gw", "local", "private", 21840], ["pc1", "local", "private", 9120], ["pc2", "local", "private", 7660],
  ["srv", "local", "private", 6410], ["mob", "local", "private", 2240], ["ext", "peer", "public", 15400], ["ext2", "peer", "public", 1830], ["mc", "peer", "multicast", 610],
];
function snapshot() {
  const now = Math.floor(Date.now() / 1000);
  const wave = (t) => Math.round(1900 + 420 * Math.sin(t / 9) + 260 * Math.sin(t / 3.7) + (t % 60 > 48 ? 520 : 0));
  const series = Array.from({ length: 60 }, (_, i) => { const t = now - 60 + i; const p = wave(t); return { t, packets: p, bytes: p * 640 }; });
  const last = series.at(-1);
  const devices = DEVICES.map(([k, role, cls, packets]) => ({ tag: TAGS[k], role, addressClass: cls, version: 4, packets, bytes: packets * 610, lastSeen: minutesAgo(0) }));
  const pairs = DEVICES.slice(1).map(([k, , , packets], i) => ({ source: TAGS.hub, destination: TAGS[k], connections: 3 + i * 2, packets: Math.round(packets * 0.8) }));
  const alertAt = minutesAgo(6);
  return {
    fixture: MARK, contract: "agnobet.live.v1", schemaVersion: 1, generatedAt: new Date().toISOString(), mode: "real_live",
    session: { state: "running", reason: null, captureSource: "live", dependency: "npcap", packets: 1284000, bytes: 821760000, elapsedSeconds: 1260,
      limitSeconds: 1800, maxPackets: null, selectedAdapter: { id: "fixture-adapter", name: "TEST FIXTURE adapter", kind: "physical" },
      payloadRetention: "none", snaplenBytes: 128, rawPcap: "not_recorded" },
    traffic: { pps: last.packets, bps: last.bytes, packets: 1284000, bytes: 821760000, series, seriesSeconds: 60 },
    protocols: [{ protocol: "tcp", packets: 812000, share: 0.63 }, { protocol: "udp", packets: 398000, share: 0.31 }, { protocol: "icmp", packets: 74000, share: 0.06 }],
    connections: { active: 42, items: [], restricted: false, evicted: 0 },
    devices: { count: 24, evicted: 0, byClass: { private: 18, public: 5, multicast: 1 }, local: 18, peer: 6, restricted: false, items: devices },
    pairs,
    events: {
      items: [{ id: uuid(31), source: "live", detector: "outbound_transfer", severity: "critical", status: "open", attackType: "exfiltration", rule: "unusual_upload",
        mitre: [], firstSeen: alertAt, lastSeen: alertAt, occurrences: 1, incidentId: uuid(11), destinationPort: 443, sourceEndpoint: TAGS.ext }],
      liveDetectors: [{ id: "port_scan", gate: "live_candidate", liveAlert: true }], counts: { alerts: 1 }, shadow: [],
    },
    timeline: [
      { at: minutesAgo(21), kind: "session_started", source: "live", reason: null, purpose: "fixture" },
      { at: alertAt, kind: "alert", detector: "outbound_transfer", severity: "critical", incidentId: uuid(11) },
    ],
    engines: { suricata: { state: "ready", expectedVersion: "8.0.8", mode: "offline", live: "blocked" }, zeek: { state: "ready", expectedVersion: "7.0", mode: "offline", live: "blocked" } },
    authorization: { physicalLive: "ACCEPTED", npcap: "1.80", canStart: false, canStop: true, autoStart: false },
    adapters: [], limits: { streamSeconds: 300 },
  };
}

// ---------- Routing ----------
const FIXTURE_ROUTES = [
  [/^\/api\/v1\/detections\/detectors$/, () => ({
    ...det.CATALOG_ANALYST,
    detectors: det.CATALOG_ANALYST.detectors.map(row => {
      const hits = SIGNAL_DEFS.filter(d => d.detector === row.id);
      return { ...row, status: "enabled", signals_visible: hits.length, signals_emitted: hits.length,
        windows_evaluated: hits.length, last_signal_at: hits.length ? minutesAgo(hits[0].ago) : null };
    }),
  })],
  [/^\/api\/v1\/detections\/summary$/, () => detectionSummary()],
  [/^\/api\/v1\/detections\/signals$/, (url) => signalsPage(url)],
  [/^\/api\/v1\/detections\/signals\/([\w-]+)$/, (_url, m) => { const d = SIGNAL_DEFS.find(x => uuid(x.n) === m[1]); return d ? signalDetail(d) : null; }],
  [/^\/api\/v1\/incidents\/summary$/, () => incidentSummary()],
  [/^\/api\/v1\/incidents$/, (url) => incidentsPage(url)],
  [/^\/api\/v1\/incidents\/([\w-]+)(?:\/(timeline|evidence))?$/, (_url, m) => {
    const d = INCIDENTS.find(x => uuid(x.n) === m[1]);
    return d ? (m[2] === "timeline" ? incidentTimeline(d) : m[2] === "evidence" ? incidentEvidence(d) : incidentDetail(d)) : null;
  }],
  [/^\/api\/v1\/sensors$/, () => sensors()],
  [/^\/api\/v1\/ml\/health$/, () => ml.HEALTH],
  [/^\/api\/v1\/live\/snapshot$/, () => snapshot()],
];

const send = (res, status, body) => {
  const payload = Buffer.from(JSON.stringify(typeof body === "object" && body && !Array.isArray(body) ? { ...body, fixture: MARK } : body));
  res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store", "X-AgNobet-Data-Profile": "fixture", "Content-Length": payload.length });
  res.end(payload);
};

/** True only while the upstream answers with the token stored in the throwaway profile. */
function disposable() {
  return new Promise((resolve) => {
    const up = http.request({ hostname: UPSTREAM.hostname, port: UPSTREAM.port, path: "/__fixture/disposable", headers: { host: UPSTREAM.host }, timeout: 3000 }, (r) => {
      let body = "";
      r.setEncoding("utf8").on("data", (c) => { if (body.length < 4096) body += c; }).on("end", () => {
        try { resolve(r.statusCode === 200 && JSON.parse(body).token === TOKEN); } catch { resolve(false); }
      });
    });
    up.on("timeout", () => up.destroy()).on("error", () => resolve(false));
    up.end();
  });
}

const FORWARDED_WRITES = new Set(["/api/v1/auth/login", "/api/v1/auth/logout"]);

async function forward(req, res) {
  const write = req.method !== "GET" && req.method !== "HEAD";
  if (write && !(req.method === "POST" && FORWARDED_WRITES.has(new URL(req.url, "http://fixture.local").pathname))) {
    req.resume();
    return send(res, 403, { error: "forbidden" });
  }
  if (!(await disposable())) { req.resume(); return send(res, 502, { error: "fixture_upstream_unverified" }); }
  const headers = { ...req.headers, host: UPSTREAM.host };
  const up = http.request({ hostname: UPSTREAM.hostname, port: UPSTREAM.port, path: req.url, method: req.method, headers }, (r) => {
    res.writeHead(r.statusCode ?? 502, r.headers);
    r.pipe(res);
  });
  up.on("error", () => { if (!res.headersSent) send(res, 502, { error: "fixture_upstream_unavailable" }); else res.end(); });
  req.pipe(up);
}

/** Every fixture read still needs a real session: the upstream API decides who may see the screen. */
async function authorised(req) {
  if (!(await disposable())) return false;
  return new Promise((resolve) => {
    const up = http.request({ hostname: UPSTREAM.hostname, port: UPSTREAM.port, path: "/api/v1/auth/session", method: "GET",
      headers: { cookie: req.headers.cookie ?? "", host: UPSTREAM.host } }, (r) => { r.resume(); resolve(r.statusCode === 200); });
    up.on("error", () => resolve(false));
    up.end();
  });
}

if (!(await disposable())) refuse("the upstream API did not prove that it serves that throwaway profile");

http.createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://fixture.local");
  if (req.method === "GET") {
    if (url.pathname === "/api/v1/live/stream") {
      if (!(await authorised(req))) return send(res, 401, { error: "unauthenticated" });
      res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-store, no-transform", "X-AgNobet-Data-Profile": "fixture" });
      let timer;
      const tick = async () => {
        if (!(await authorised(req))) return res.end('event: end\ndata: {"reason":"session_ended"}\n\n');
        if (res.destroyed) return;
        res.write(`event: snapshot\ndata: ${JSON.stringify(snapshot())}\n\n`);
        timer = setTimeout(tick, 1000);
      };
      res.on("close", () => clearTimeout(timer));
      await tick();
      return;
    }
    for (const [pattern, handler] of FIXTURE_ROUTES) {
      const m = url.pathname.match(pattern);
      if (!m) continue;
      if (!(await authorised(req))) return send(res, 401, { error: "unauthenticated" });
      const body = handler(url, m);
      return body ? send(res, 200, body) : send(res, 404, { error: "not_found" });
    }
  }
  await forward(req, res);
}).listen(PORT, "127.0.0.1", () => console.log(`TEST FIXTURE proxy on 127.0.0.1:${PORT} -> ${UPSTREAM.origin}`));
