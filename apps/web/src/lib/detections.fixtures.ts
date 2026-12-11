/**
 * Unit-test payloads shaped exactly like the detection API responses.
 * Test fixtures only (never rendered by the app). The values mirror a signal
 * the real engine produced from the lab scenario PCAP.
 */
export const SIGNAL_LAB = {
  id: "11111111-1111-5111-8111-111111111111",
  detector: "port_scan",
  detector_version: "1.0.0",
  rule: "vertical",
  title_en: "Possible vertical port scan",
  title_tr: "Olası dikey port taraması",
  severity: "medium",
  confidence: 0.756,
  confidence_basis: "heuristic",
  src_ip: "10.30.0.66",
  dst_ip: "10.30.0.80",
  dst_port: null,
  domain: null,
  entity_kind: "host_pair",
  window_start: "2026-02-01T09:00:00Z",
  window_end: "2026-02-01T09:01:00Z",
  detected_at: "2026-11-15T07:30:00Z",
  evidence_count: 80,
  mitre_techniques: ["T1046"],
  origin: "lab_simulation",
  is_synthetic: true,
  review_status: "unreviewed",
};

export const SIGNAL_REAL = {
  ...SIGNAL_LAB,
  id: "22222222-2222-5222-8222-222222222222",
  detector: "outbound_transfer",
  rule: "unusual_upload",
  title_en: "Unusual outbound transfer",
  title_tr: "Olağandışı dışa doğru veri aktarımı",
  severity: "high",
  src_ip: "10.30.0.99",
  dst_ip: "198.51.100.25",
  dst_port: 9443,
  entity_kind: "host_pair",
  evidence_count: 2,
  mitre_techniques: [],
  origin: "derived",
  is_synthetic: false,
};

export const CONTEXT = {
  rule: "vertical",
  config_version: "2026.11.1",
  conditions: [
    { id: "distinct_ports_on_target", metric: "distinct_ports_on_target", operator: ">=", threshold: 25, observed: 40, met: true, required: true },
    { id: "failed_ratio", metric: "failed_ratio", operator: ">=", threshold: 0.6, observed: 0.975, met: true, required: true },
  ],
  metrics: { distinct_ports_on_target: 40, attempts: 40, failed_ratio: 0.975, window_seconds: 60 },
  title: { en: "Possible vertical port scan", tr: "Olası dikey port taraması" },
  explanation: {
    en: "Source 10.30.0.66 attempted connections to 40 distinct ports on 10.30.0.80 within 60 s.",
    tr: "10.30.0.66 kaynağı 60 saniye içinde 10.30.0.80 hedefinde 40 farklı porta bağlantı denedi.",
  },
  mitre: [{ technique: "T1046", rationale: { en: "Matches Network Service Discovery.", tr: "Ağ Servis Keşfi ile uyumludur." } }],
  mitre_note: null,
  window: {
    start: "2026-02-01T09:00:00Z",
    end: "2026-02-01T09:01:00Z",
    first_observed_at: "2026-02-01T09:00:01Z",
    last_observed_at: "2026-02-01T09:00:05Z",
  },
  entity: { kind: "host_pair", src_ip: "10.30.0.66", dst_ip: "10.30.0.80" },
  evidence_count: 80,
  confidence_basis: "heuristic",
};

export const EVIDENCE = {
  id: "33333333-3333-5333-8333-333333333333",
  observed_at: "2026-02-01T09:00:01Z",
  engine: "zeek",
  kind: "flow",
  engine_event_type: "conn",
  transport: "tcp",
  src_ip: "10.30.0.66",
  src_port: 40000,
  dst_ip: "10.30.0.80",
  dst_port: 20,
  app_protocol: null,
  run_id: "44444444-4444-4444-8444-444444444444",
  log_file: "conn.log",
  line_number: 7,
  record_sha256: "a".repeat(64),
};

export const DETAIL = {
  ...SIGNAL_LAB,
  config_version: "2026.11.1",
  producer: "agnobet-detector",
  producer_version: "1.0.0",
  run_ids: ["44444444-4444-4444-8444-444444444444"],
  sensor_ids: ["55555555-5555-5555-8555-555555555555"],
  first_observed_at: "2026-02-01T09:00:01Z",
  last_observed_at: "2026-02-01T09:00:05Z",
  context: CONTEXT,
  evidence: [EVIDENCE],
  evidence_listed: 80,
  evidence_unavailable: 0,
};

export const SUMMARY = {
  total: 2,
  by_severity: { info: 0, low: 0, medium: 1, high: 1, critical: 0 },
  by_detector: { port_scan: 1, ssh_bruteforce: 0, beaconing: 0, dns_tunneling: 0, dga: 0, outbound_transfer: 1 },
  by_origin: { derived: 1, lab_simulation: 1 },
  synthetic: 1,
  recent_detectors: ["port_scan"],
  range: { first_window_start: "2026-02-01T09:00:00Z", last_window_end: "2026-02-01T10:00:00Z", last_detected_at: "2026-11-15T07:30:00Z" },
};

export const EMPTY_SUMMARY = {
  ...SUMMARY,
  total: 0,
  by_severity: { info: 0, low: 0, medium: 0, high: 0, critical: 0 },
  by_origin: { derived: 0, lab_simulation: 0 },
  synthetic: 0,
  recent_detectors: [],
  range: { first_window_start: null, last_window_end: null, last_detected_at: null },
};

const detector = (id: string, config: Record<string, unknown> | null) => ({
  id,
  version: "1.0.0",
  name: { en: `EN ${id}`, tr: `TR ${id}` },
  description: { en: `About ${id}`, tr: `${id} hakkında` },
  telemetry: ["zeek:conn", "suricata:flow"],
  rules: ["r1"],
  techniques: ["T1046"],
  status: config ? "enabled" : "not_deployed",
  config_version: config ? "2026.11.1" : null,
  config_sha256: config ? "b".repeat(64) : null,
  config,
  windows_evaluated: config ? 12 : 0,
  signals_emitted: config ? 1 : 0,
  late_observations: 0,
  overflow: 0,
  signals_visible: config ? 1 : 0,
  last_signal_at: null,
  updated_at: null,
});

export const CATALOG_ADMIN = {
  detectors: [
    detector("port_scan", { window_seconds: 60, vertical_min_ports: 25, allow_sources: [] }),
    ...["ssh_bruteforce", "beaconing", "dns_tunneling", "dga", "outbound_transfer"].map((d) => detector(d, null)),
  ],
  worker: { state: "idle", last_checkpoint_at: "2026-11-15T07:30:00Z", messages_committed: 861 },
};

export const CATALOG_ANALYST = {
  ...CATALOG_ADMIN,
  detectors: CATALOG_ADMIN.detectors.map((d) => ({ ...d, config: null })),
};

/** A Suricata rule match from the Windows offline engine (Faz 5A `ids_signature`). */
export const SIGNAL_SIGNATURE = {
  ...SIGNAL_LAB,
  id: "66666666-6666-5666-8666-666666666666",
  detector: "ids_signature",
  rule: "suricata_sid_9000001",
  title_en: "Suricata IDS Signature [SID 9000001]: AGNOBET FIXTURE canary URI (harmless local test rule)",
  title_tr: "Suricata IDS İmzası [SID 9000001]: AGNOBET FIXTURE canary URI (harmless local test rule)",
  severity: "low",
  confidence: 0.95,
  src_ip: "10.20.0.10",
  dst_ip: "10.20.0.80",
  dst_port: 80,
  entity_kind: "ip_pair",
  evidence_count: 1,
  mitre_techniques: [],
};

export const DETAIL_SIGNATURE = {
  ...DETAIL,
  ...SIGNAL_SIGNATURE,
  context: {
    ...CONTEXT,
    rule: "suricata_sid_9000001",
    conditions: [{ id: "suricata_sid", metric: "signature_id", operator: "==", threshold: 9000001, observed: 9000001, met: true, required: true }],
    metrics: { signature_id: 9000001, suricata_severity: 3, signature: "AGNOBET FIXTURE canary URI (harmless local test rule)",
      ruleset: "agnobet-local-fixture-v1", alert_action: "allowed", engine_records: 1 },
    title: { en: SIGNAL_SIGNATURE.title_en, tr: SIGNAL_SIGNATURE.title_tr },
    explanation: { en: "Verified offline Suricata 8.0.8 rule match (SID 9000001).", tr: "Doğrulanmış çevrimdışı Suricata 8.0.8 kural eşleşmesi (SID 9000001)." },
    mitre: [],
    mitre_note: { en: "Signature match. No ATT&CK technique is inferred from a rule id; the rule text names what matched.",
      tr: "İmza eşleşmesi. Kural kimliğinden ATT&CK tekniği çıkarılmaz; neyin eşleştiğini kural metni söyler." },
  },
  evidence: [{ ...EVIDENCE, engine: "suricata", kind: "ids_alert", engine_event_type: "alert", log_file: "eve.json", line_number: 3,
    src_ip: "10.20.0.10", dst_ip: "10.20.0.80", dst_port: 80 }],
  evidence_listed: 1,
};
