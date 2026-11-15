/**
 * Unit-test payloads shaped exactly like the incident API responses.
 * Test fixtures only (never rendered by the app). The values mirror a case
 * the correlator built from the lab scenario PCAP (port scan -> SSH brute force).
 */
export const INCIDENT_ID = "a1111111-1111-4111-8111-111111111111";
export const INCIDENT_ID_B = "b2222222-2222-4222-8222-222222222222";
export const SIGNAL_SEED = "c3333333-3333-4333-8333-333333333333";
export const SIGNAL_MEMBER = "d4444444-4444-4444-8444-444444444444";
export const SIGNAL_DUP = "e5555555-5555-4555-8555-555555555555";
export const RELATED_ID = "f6666666-6666-4666-8666-666666666666";
export const RUN_ID = "07777777-7777-4777-8777-777777777777";
export const SENSOR_ID = "18888888-8888-4888-8888-888888888888";

export const ADMIN_REF = { id: "00000000-0000-4000-8000-0000000000a1", display_name: "Ada Admin", role: "admin" };
export const ANALYST_REF = { id: "00000000-0000-4000-8000-0000000000b2", display_name: "Ana Analist", role: "analyst" };

export const ITEM_LAB = {
  id: INCIDENT_ID,
  title_en: "Possible scan followed by SSH brute force from 10.30.0.66",
  title_tr: "10.30.0.66 adresinden olası tarama ve ardından SSH kaba kuvvet",
  status: "new",
  severity: "high",
  computed_severity: "high",
  severity_overridden: false,
  risk_score: 77.5,
  evidence_strength: 0.62,
  score_basis: "heuristic",
  rule_id: "recon_to_ssh",
  rules: ["recon_to_ssh"],
  detectors: ["port_scan", "ssh_bruteforce"],
  anchor_ip: "10.30.0.66",
  first_observed_at: "2026-02-01T09:00:01Z",
  last_observed_at: "2026-02-01T09:03:00Z",
  created_at: "2026-11-15T07:31:00Z",
  updated_at: "2026-11-15T07:31:00Z",
  assignee: null,
  signal_count: 3,
  disposition: null,
  mitre_techniques: ["T1046", "T1110", "T1071.004"],
  origin: "lab_simulation",
  is_synthetic: true,
  version: 3,
};

export const ITEM_REAL = {
  ...ITEM_LAB,
  id: INCIDENT_ID_B,
  title_en: "Possible beaconing after SSH activity on 10.30.0.99",
  title_tr: "10.30.0.99 üzerinde SSH etkinliği sonrası olası beacon",
  status: "investigating",
  severity: "medium",
  computed_severity: "medium",
  risk_score: 44,
  evidence_strength: 0.4,
  rule_id: "ssh_to_beacon",
  rules: ["ssh_to_beacon"],
  detectors: ["ssh_bruteforce", "beaconing"],
  anchor_ip: "10.30.0.99",
  assignee: ANALYST_REF,
  signal_count: 2,
  mitre_techniques: [],
  origin: "derived",
  is_synthetic: false,
  version: 5,
};

export const COMPONENTS = [
  { id: "impact", points: 40, max: 55, inputs: { highest_severity: "high" } },
  { id: "confidence", points: 12, max: 15, inputs: { weighted_mean_confidence: 0.8, basis: "heuristic" } },
  { id: "independent", points: 5, max: 15, inputs: { effective_signals: 2, signals: 3, duplicates: 1 } },
  { id: "diversity", points: 4, max: 8, inputs: { detectors: "port_scan,ssh_bruteforce" } },
  { id: "correlation", points: 12, max: 15, inputs: { rule: "recon_to_ssh" } },
  { id: "temporal", points: 4.5, max: 5, inputs: { best_closeness: 0.9 } },
  { id: "repetition", points: 0, max: 6, inputs: { repeated_windows: 0 } },
];

export const BREAKDOWN = {
  model: "agnobet-risk-1",
  config_version: "2026.11.1",
  components: COMPONENTS,
  raw: 77.5,
  entity_factor: 1.0,
  anchor_internal: true,
  score: 77.5,
  severity: "high",
  bands: { low: 20, medium: 40, high: 60, critical: 80 },
  signals: [
    { signal_id: SIGNAL_SEED, role: "seed", independence: 1, counted: true },
    { signal_id: SIGNAL_MEMBER, role: "member", independence: 1, counted: true },
    { signal_id: SIGNAL_DUP, role: "duplicate", independence: 0, counted: false },
  ],
  basis: "heuristic",
};

const signal = (over: Record<string, unknown>) => ({
  id: SIGNAL_SEED,
  detector: "port_scan",
  rule: "vertical",
  title_en: "Possible vertical port scan",
  title_tr: "Olası dikey port taraması",
  severity: "medium",
  confidence: 0.76,
  src_ip: "10.30.0.66",
  dst_ip: "10.30.0.80",
  dst_port: null,
  domain: null,
  first_observed_at: "2026-02-01T09:00:01Z",
  last_observed_at: "2026-02-01T09:00:05Z",
  detected_at: "2026-11-15T07:30:00Z",
  evidence_count: 80,
  mitre_techniques: ["T1046"],
  role: "seed",
  rule_id: null,
  relation: null,
  partner_signal_id: null,
  duplicate_of: null,
  independence: 1,
  attached_at: "2026-11-15T07:31:00Z",
  ...over,
});

export const SIGNALS = [
  signal({}),
  signal({
    id: SIGNAL_MEMBER,
    detector: "ssh_bruteforce",
    rule: "failed_authentication",
    title_en: "Possible SSH brute force",
    title_tr: "Olası SSH kaba kuvvet",
    severity: "high",
    confidence: 0.84,
    dst_port: 22,
    first_observed_at: "2026-02-01T09:02:00Z",
    last_observed_at: "2026-02-01T09:03:00Z",
    evidence_count: 30,
    mitre_techniques: ["T1110"],
    role: "member",
    rule_id: "recon_to_ssh",
    relation: "scan_target_match",
    partner_signal_id: SIGNAL_SEED,
  }),
  signal({
    id: SIGNAL_DUP,
    role: "duplicate",
    independence: 0,
    duplicate_of: SIGNAL_SEED,
    title_en: "Possible vertical port scan (replay)",
    title_tr: "Olası dikey port taraması (tekrar)",
  }),
];

export const ALLOWED_ALL = {
  transitions: ["resolved", "triaged", "investigating"],
  resolve_requires_disposition: true,
  assign: "any",
  disposition: true,
  severity: true,
  note: true,
};

export const DETAIL = {
  ...ITEM_LAB,
  summary_en: "10.30.0.66 scanned 10.30.0.80 and SSH activity from the same address followed within 2 min. An incident is an investigation case, not proof of compromise.",
  summary_tr: "10.30.0.66 adresi 10.30.0.80 hedefini taradı; 2 dk içinde aynı adresten SSH etkinliği görüldü. Olay bir inceleme dosyasıdır, ele geçirilmenin kanıtı değildir.",
  rule_version: "1.0.0",
  config_version: "2026.11.1",
  score_breakdown: BREAKDOWN,
  severity_override: null,
  entities: [
    { kind: "ip", value: "10.30.0.66", role: "actor" },
    { kind: "ip", value: "10.30.0.80", role: "target" },
    { kind: "ip", value: "198.51.100.25", role: "destination" },
    { kind: "domain", value: "c2.example.test", role: "domain" },
  ],
  signals: SIGNALS,
  duplicate_count: 1,
  related_incident_id: null,
  disposition_by: null,
  disposition_at: null,
  closure_reason: null,
  resolved_at: null,
  closed_at: null,
  allowed: ALLOWED_ALL,
};

const entry = (over: Record<string, unknown>) => ({
  kind: "observations",
  time: "2026-02-01T09:00:01Z",
  time_basis: "event",
  end_time: null,
  actor: null,
  actor_type: null,
  signal_id: null,
  from_status: null,
  to_status: null,
  version: null,
  details: {},
  note_id: null,
  body: null,
  ...over,
});

export const TIMELINE = {
  incident_id: INCIDENT_ID,
  truncated: false,
  users: [ADMIN_REF, ANALYST_REF],
  entries: [
    entry({
      kind: "observations",
      time: "2026-02-01T09:00:01Z",
      end_time: "2026-02-01T09:00:05Z",
      signal_id: SIGNAL_SEED,
      details: { detector: "port_scan", rule: "vertical", role: "seed", title_en: "Possible vertical port scan", title_tr: "Olası dikey port taraması", evidence_count: 80, src_ip: "10.30.0.66", dst_ip: "10.30.0.80" },
    }),
    entry({
      kind: "signal_detected",
      time: "2026-11-15T07:30:00Z",
      time_basis: "processing",
      signal_id: SIGNAL_SEED,
      details: { detector: "port_scan", rule: "vertical", role: "seed", title_en: "Possible vertical port scan", title_tr: "Olası dikey port taraması", evidence_count: 80, src_ip: "10.30.0.66", dst_ip: "10.30.0.80" },
    }),
    entry({
      kind: "incident_created",
      time: "2026-11-15T07:31:00Z",
      time_basis: "processing",
      actor_type: "system",
      to_status: "new",
      version: 1,
      details: { rule: "recon_to_ssh", rule_version: "1.0.0", config_version: "2026.11.1", relation: "scan_target_match" },
    }),
    entry({
      kind: "correlation_matched",
      time: "2026-11-15T07:31:00Z",
      time_basis: "processing",
      actor_type: "system",
      version: 1,
      details: {
        rule: "recon_to_ssh", relation: "scan_target_match", gap_seconds: 115,
        explanation_en: "10.30.0.66 scanned 10.30.0.80 and SSH activity from the same address to that target followed within 1 min 55 s.",
        explanation_tr: "10.30.0.66 adresi 10.30.0.80 hedefini taradı; 1 dk 55 sn içinde aynı adresten bu hedefe SSH etkinliği görüldü.",
      },
    }),
    entry({
      kind: "score_set",
      time: "2026-11-15T07:31:00Z",
      time_basis: "processing",
      actor_type: "system",
      version: 1,
      details: { score: 77.5, severity: "high", reason: "incident_created" },
    }),
    entry({
      kind: "score_changed",
      time: "2026-11-15T07:32:00Z",
      time_basis: "processing",
      actor_type: "system",
      version: 2,
      details: { from_score: 60.5, to_score: 77.5, from_severity: "medium", to_severity: "high", reason: "signals_attached" },
    }),
    entry({
      kind: "assigned",
      time: "2026-11-15T08:00:00Z",
      time_basis: "analyst",
      actor: ADMIN_REF,
      actor_type: "user",
      version: 3,
      details: { from_assignee: null, to_assignee: ANALYST_REF.id },
    }),
    entry({
      kind: "note",
      time: "2026-11-15T08:05:00Z",
      time_basis: "analyst",
      actor: ANALYST_REF,
      actor_type: "user",
      note_id: "29999999-9999-4999-8999-999999999999",
      body: "Checked the scan source with the asset owner.\nSecond line.",
    }),
  ],
};

export const EVIDENCE_OBS = {
  id: "39999999-9999-4999-8999-999999999999",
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
  run_id: RUN_ID,
  sensor_id: SENSOR_ID,
  log_file: "conn.log",
  line_number: 7,
  record_sha256: "ab".repeat(32),
};

export const EVIDENCE = {
  incident_id: INCIDENT_ID,
  chain: ["pcap", "engine_record", "network_event", "detection_signal", "incident"],
  runs: [
    {
      id: RUN_ID,
      pcap_name: "agnobet-correlation-scenarios.pcap",
      pcap_sha256: "cd".repeat(32),
      classification: "lab_fixture",
      origin: "lab_simulation",
      suricata_version: "7.0.8",
      zeek_version: "7.0.4",
      analyzed_at: "2026-11-15T07:20:00Z",
      persisted_at: "2026-11-15T07:25:00Z",
    },
  ],
  sensors: [{ id: SENSOR_ID, name: "lab-sensor-1", kind: "pcap_replay" }],
  signals: [
    {
      ...SIGNALS[0],
      run_ids: [RUN_ID],
      sensor_ids: [SENSOR_ID],
      producer: "agnobet-detector",
      producer_version: "1.0.0",
      config_version: "2026.11.1",
      observations: [EVIDENCE_OBS],
      observations_listed: 80,
      observations_unavailable: 2,
    },
  ],
};

export const SUMMARY = {
  total: 2,
  open: 2,
  by_status: { new: 1, triaged: 0, investigating: 1, resolved: 0, closed: 0 },
  by_severity: { info: 0, low: 0, medium: 1, high: 1, critical: 0 },
  open_by_severity: { info: 0, low: 0, medium: 1, high: 1, critical: 0 },
  by_origin: { derived: 1, lab_simulation: 1 },
  assigned_to_me: 1,
  unassigned_open: 1,
  recent_changes: [
    { incident_id: INCIDENT_ID, title_en: ITEM_LAB.title_en, title_tr: ITEM_LAB.title_tr, action: "incident_created", actor_type: "system", occurred_at: "2026-11-15T07:31:00Z" },
    { incident_id: INCIDENT_ID_B, title_en: ITEM_REAL.title_en, title_tr: ITEM_REAL.title_tr, action: "assigned", actor_type: "user", occurred_at: "2026-11-15T08:00:00Z" },
  ],
  correlator: { state: "idle", last_heartbeat_at: "2026-11-15T07:35:00Z", config_version: "2026.11.1" },
};

export const EMPTY_SUMMARY = {
  ...SUMMARY,
  total: 0,
  open: 0,
  by_status: { new: 0, triaged: 0, investigating: 0, resolved: 0, closed: 0 },
  by_severity: { info: 0, low: 0, medium: 0, high: 0, critical: 0 },
  open_by_severity: { info: 0, low: 0, medium: 0, high: 0, critical: 0 },
  by_origin: { derived: 0, lab_simulation: 0 },
  assigned_to_me: 0,
  unassigned_open: 0,
  recent_changes: [],
  correlator: { state: "never_run", last_heartbeat_at: null, config_version: null },
};

export const ASSIGNEES = { items: [ADMIN_REF, ANALYST_REF] };
