/**
 * Test-only payload builders shaped like the real telemetry API responses.
 * Imported by unit tests exclusively; never by application code.
 */
import type { EventDetail, EventItem, RunItem, TelemetryHealth, TelemetrySummary } from "./telemetry";

export const RUN: RunItem = {
  id: "596049a4-2fd3-4173-b3c3-377437254190",
  status: "persisted",
  classification: "lab_fixture",
  origin: "lab_simulation",
  pcap_name: "agnobet-lab-fixture.pcap",
  pcap_sha256: "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c",
  pcap_size_bytes: 3136,
  pcap_format: "pcap",
  packet_count: 36,
  started_at: "2026-11-14T15:05:33.896361Z",
  analyzed_at: "2026-11-14T15:05:35.847012Z",
  published_at: "2026-11-14T15:05:35.880775Z",
  persisted_at: "2026-11-14T15:06:00.371120Z",
  suricata_version: "8.0.8",
  zeek_version: "9.0.1",
  suricata_status: "succeeded",
  zeek_status: "succeeded",
  ruleset: "agnobet-local-fixture-v1@sha256:502d69d60071",
  expected_events: 24,
  published_events: 24,
  persisted_events: 24,
  error_code: null,
};

export const HEALTH: TelemetryHealth = {
  state: "connected",
  database: "up",
  stream: { reachable: true, length: 24, lag: 0, pending: 0, consumers: 1, dead_letter_length: 0 },
  total_events: 24,
  last_persisted_at: "2026-11-14T15:06:00.348282Z",
  mode: "offline_pcap",
};

export const SUMMARY: TelemetrySummary = {
  total_events: 24,
  synthetic_events: 24,
  by_engine: { suricata: 13, zeek: 11 },
  by_kind: { flow: 12, dns: 6, http: 2, ssh: 2, tls: 1, ids_alert: 1 },
  by_app_protocol: { dns: 10, http: 5, ssh: 3, tls: 3 },
  first_observed_at: "2026-01-15T10:00:00.002000Z",
  last_observed_at: "2026-01-15T10:00:00.322003Z",
  runs_total: 2,
  last_run: RUN,
};

export const EVENT_FLOW: EventItem = {
  id: "f9b057bf-217b-5b89-9fec-872e8d5dab46",
  observed_at: "2026-01-15T10:00:00.322003Z",
  engine: "suricata",
  kind: "flow",
  engine_event_type: "flow",
  app_protocol: "tls",
  transport: "tcp",
  src_ip: "10.20.0.10",
  src_port: 41001,
  dst_ip: "10.20.0.43",
  dst_port: 443,
  run_id: RUN.id,
  origin: "lab_simulation",
  is_synthetic: true,
  alert_signature: null,
  alert_category: null,
};

export const EVENT_ALERT: EventItem = {
  ...EVENT_FLOW,
  id: "38ebadd8-4d31-5037-9041-5ed5f0c38618",
  observed_at: "2026-01-15T10:00:00.068001Z",
  kind: "ids_alert",
  engine_event_type: "alert",
  app_protocol: "http",
  src_port: 41000,
  dst_ip: "10.20.0.80",
  dst_port: 80,
  alert_signature: "AGNOBET FIXTURE canary URI (harmless local test rule)",
  alert_category: "Misc activity",
};

export const DETAIL_ALERT: EventDetail = {
  ...EVENT_ALERT,
  schema_version: "1.1",
  community_id: "1:Dfa1DQr76BZouE0pazjAlwsTQVg=",
  attributes: { "http.url": "/agnobet-fixture-canary", "alert.signature_id": 9000001, "alert.severity": 3 },
  source: {
    engine: "suricata",
    engine_version: "8.0.8",
    engine_event_type: "alert",
    engine_record_id: "240521558116335",
    run_id: RUN.id,
    log_file: "eve.json",
    line_number: 3,
    record_sha256: "96d54ed017d5633ff5b416dbbd47304623eb91c1aa4323b49806aaec6938474a",
    ruleset: RUN.ruleset,
    evidence_path: "runs/596049a42fd34173b3c3377437254190/suricata/eve.json",
  },
  provenance: {
    origin: "lab_simulation",
    is_synthetic: true,
    producer: "suricata-offline",
    producer_version: "8.0.8",
    sensor_id: "26621e02-ded9-5401-aa85-74ef5cf2ebb2",
    ingested_at: "2026-11-14T15:05:35.847012Z",
    persisted_at: "2026-11-14T15:06:00.348282Z",
  },
  pcap_name: RUN.pcap_name,
  pcap_sha256: RUN.pcap_sha256,
};
