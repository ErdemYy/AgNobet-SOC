/**
 * Unit-test payloads shaped exactly like the intelligence API responses.
 * Test fixtures only (never rendered by the app). Values mirror the
 * synthetic laboratory fixtures (RFC 5737 addresses, `.test` domains) plus
 * real-looking public-feed provider rows.
 */
export const IND_IP = "11111111-aaaa-4aaa-8aaa-111111111111";
export const IND_DOMAIN = "22222222-bbbb-4bbb-8bbb-222222222222";
export const IND_XSS = "33333333-cccc-4ccc-8ccc-333333333333";
export const MATCH_A = "44444444-dddd-4ddd-8ddd-444444444444";
export const MATCH_B = "55555555-eeee-4eee-8eee-555555555555";
export const MATCH_C = "66666666-ffff-4fff-8fff-666666666666";
export const SIGNAL_ID = "77777777-1111-4111-8111-777777777777";
export const RUN_ID = "88888888-2222-4222-8222-888888888888";
export const SENSOR_ID = "99999999-3333-4333-8333-999999999999";
export const OBS_ID = "aaaaaaaa-4444-4444-8444-aaaaaaaaaaaa";
export const REFRESH_ID = "bbbbbbbb-5555-4555-8555-bbbbbbbbbbbb";
export const SHA = "d2c1b0a9f8e7d6c5b4a39281706f5e4d3c2b1a0f9e8d7c6b5a49382716f5e4d3";

/** The lab indicator whose classification is an HTML payload: must render as literal text. */
export const XSS_CLASSIFICATION = "<img src=x onerror=alert(1)>";

const base = {
  redistribution: "Redistribution allowed (CC0)",
  refresh_interval_seconds: 900,
  stale_after_seconds: 86400,
  status_detail: null,
  stale: false,
  is_synthetic: false,
  enabled: true,
  configured: true,
  requires_key: false,
  last_attempt_at: "2026-11-15T08:00:00Z",
  last_success_at: "2026-11-15T08:00:05Z",
};

/** Provider rows as an ADMIN sees them (`url` / `config_version` present). */
export const PROVIDER_FEODO = {
  ...base,
  id: "abusech-feodo",
  kind: "feodo",
  name: "abuse.ch Feodo Tracker (botnet C2 IPs)",
  status: "healthy",
  license: "CC0",
  terms_url: "https://abuse.ch/terms-of-use/",
  indicator_count: 12,
  url: "https://feodotracker.abuse.ch/downloads/ipblocklist.json",
  config_version: "2026.11.1",
};

export const PROVIDER_OTX = {
  ...base,
  id: "alienvault-otx",
  kind: "otx",
  name: "AlienVault OTX (subscribed pulses)",
  status: "unconfigured",
  requires_key: true,
  configured: false,
  status_detail: "missing_api_key",
  license: "OTX terms",
  terms_url: "https://otx.alienvault.com/terms-of-use",
  redistribution: "No redistribution",
  last_attempt_at: null,
  last_success_at: null,
  indicator_count: 0,
  url: "https://otx.alienvault.com/api/v1/pulses/subscribed",
  config_version: "2026.11.1",
};

export const PROVIDER_LAB = {
  ...base,
  id: "lab-fixture",
  kind: "lab_fixture",
  name: "AğNöbet laboratory fixture (synthetic)",
  status: "healthy",
  is_synthetic: true,
  license: "Synthetic",
  terms_url: "https://example.test/lab-terms",
  redistribution: "Internal fixture",
  indicator_count: 4,
  url: "fixture:lab-indicators-v1.json",
  config_version: "2026.11.1",
};

export const PROVIDER_DISABLED = {
  ...base,
  id: "cisa-kev",
  kind: "kev",
  name: "CISA Known Exploited Vulnerabilities",
  status: "disabled",
  enabled: false,
  license: "CC0",
  terms_url: "https://www.cisa.gov/",
  indicator_count: 0,
  url: "https://example.test/kev.json",
  config_version: "2026.11.1",
};

export const PROVIDER_STALE = {
  ...PROVIDER_FEODO,
  id: "abusech-threatfox",
  kind: "threatfox",
  name: "abuse.ch ThreatFox (IOCs)",
  status: "degraded",
  stale: true,
  requires_key: true,
  last_success_at: "2026-10-01T08:00:00Z",
  indicator_count: 3,
};

/** The analyst view of a provider row: the server nulls the admin-only fields. */
export const forAnalyst = <T extends Record<string, unknown>>(p: T): T => ({ ...p, url: null, config_version: null });

export const PROVIDERS_ADMIN = { items: [PROVIDER_FEODO, PROVIDER_OTX, PROVIDER_LAB, PROVIDER_DISABLED, PROVIDER_STALE] };
export const PROVIDERS_ANALYST = { items: PROVIDERS_ADMIN.items.map(forAnalyst) };

export const REFRESH_OK = {
  id: REFRESH_ID,
  trigger: "cli",
  status: "success",
  requested_at: "2026-11-15T08:00:00Z",
  started_at: "2026-11-15T08:00:01Z",
  finished_at: "2026-11-15T08:00:05Z",
  http_status: 200,
  response_bytes: 2048,
  records_seen: 14,
  accepted: 12,
  rejected: 2,
  created: 10,
  updated: 2,
  expired: 1,
  revoked: 0,
  encoding_repairs: 0,
  rejections: { invalid_ip: 1, bogon: 1 },
  error_code: null,
};

export const REFRESH_FAILED = {
  ...REFRESH_OK,
  id: "cccccccc-6666-4666-8666-cccccccccccc",
  trigger: "api",
  status: "failed",
  http_status: 429,
  response_bytes: null,
  records_seen: 0,
  accepted: 0,
  rejected: 0,
  created: 0,
  updated: 0,
  expired: 0,
  rejections: {},
  error_code: "rate_limited",
};

export const REFRESH_QUEUED = {
  ...REFRESH_OK,
  id: "dddddddd-7777-4777-8777-dddddddddddd",
  trigger: "api",
  status: "queued",
  started_at: null,
  finished_at: null,
  http_status: null,
  response_bytes: null,
  records_seen: 0,
  accepted: 0,
  rejected: 0,
  created: 0,
  updated: 0,
  expired: 0,
  rejections: {},
};

export const provider_detail = (p: Record<string, unknown>, refreshes: unknown[]) => ({ ...p, refreshes });

export const MATCH_ITEM = {
  id: MATCH_A,
  indicator_id: IND_IP,
  indicator_type: "ipv4",
  indicator_value: "203.0.113.50",
  field: "dst_ip",
  method: "exact",
  status: "active",
  observed_value: "203.0.113.50",
  observed_at: "2026-02-01T09:02:10Z",
  matched_at: "2026-11-15T08:10:00Z",
  withdrawn_at: null,
  providers: ["lab-fixture"],
  active_sources: 1,
  origin: "lab_simulation",
  is_synthetic: true,
  sensor_id: SENSOR_ID,
  sensor_name: "lab-sensor-1",
  run_id: RUN_ID,
  pcap_name: "lab-scenario-1.pcap",
  observation_id: OBS_ID,
  engine: "zeek",
  engine_event_type: "conn",
  log_file: "conn.log",
  line_number: 42,
  record_sha256: SHA,
  src_ip: "10.30.0.66",
  dst_ip: "203.0.113.50",
  dst_port: 443,
  signal_id: SIGNAL_ID,
};

export const MATCH_SUBDOMAIN = {
  ...MATCH_ITEM,
  id: MATCH_B,
  indicator_id: IND_DOMAIN,
  indicator_type: "domain",
  indicator_value: "evil.test",
  field: "dns_query",
  method: "subdomain",
  observed_value: "cdn.evil.test",
  providers: ["lab-fixture", "lab-fixture-b"],
  active_sources: 2,
  dst_port: 53,
  signal_id: null,
  log_file: "dns.log",
  line_number: 7,
};

export const MATCH_NETWORK_WITHDRAWN = {
  ...MATCH_ITEM,
  id: MATCH_C,
  indicator_type: "cidr",
  indicator_value: "198.51.100.0/24",
  field: "src_ip",
  method: "network",
  status: "withdrawn",
  withdrawn_at: "2026-11-15T09:00:00Z",
  observed_value: "198.51.100.7",
  active_sources: 0,
  origin: "derived",
  is_synthetic: false,
  sensor_name: null,
  pcap_name: null,
  signal_id: null,
};

export const matchPage = (items: unknown[], total = items.length, offset = 0) => ({ items, total, limit: 25, offset });

export const INDICATOR_IP = {
  id: IND_IP,
  type: "ipv4",
  value: "203.0.113.50",
  matchable: true,
  status: "active",
  active_sources: 1,
  sources: 1,
  providers: ["lab-fixture"],
  classifications: ["botnet_cc"],
  max_provider_confidence: 90,
  first_seen: "2026-10-01T00:00:00Z",
  last_seen: "2026-11-14T00:00:00Z",
  expires_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-11-15T08:00:05Z",
};

export const INDICATOR_DOMAIN = {
  ...INDICATOR_IP,
  id: IND_DOMAIN,
  type: "domain",
  value: "evil.test",
  active_sources: 2,
  sources: 2,
  providers: ["lab-fixture", "lab-fixture-b"],
  classifications: ["phishing", "malware"],
  max_provider_confidence: null,
  expires_at: null,
};

export const INDICATOR_XSS = {
  ...INDICATOR_IP,
  id: IND_XSS,
  type: "domain",
  value: "xss.test",
  classifications: [XSS_CLASSIFICATION],
  max_provider_confidence: 50,
};

export const INDICATOR_UNMATCHABLE = {
  ...INDICATOR_IP,
  id: "eeeeeeee-8888-4888-8888-eeeeeeeeeeee",
  type: "sha256",
  value: SHA,
  matchable: false,
  status: "inactive",
  active_sources: 0,
  classifications: [],
  max_provider_confidence: null,
  expires_at: null,
};

export const indicatorPage = (items: unknown[], total = items.length, offset = 0) => ({ items, total, limit: 25, offset });

export const SOURCE_LAB = {
  provider_id: "lab-fixture",
  provider_name: "AğNöbet laboratory fixture (synthetic)",
  is_synthetic: true,
  source_record_id: "lab-0001",
  source_reference: "https://example.test/lab/records/lab-0001",
  status: "active",
  first_seen: "2026-10-01T00:00:00Z",
  last_seen: "2026-11-14T00:00:00Z",
  last_fetched_at: "2026-11-15T08:00:05Z",
  expires_at: "2026-12-01T00:00:00Z",
  revoked_at: null,
  revocation_reason: null,
  provider_confidence: 90,
  confidence_scale: "0-100",
  classification: "botnet_cc",
  tags: ["lab", "c2"],
  match_subdomains: false,
  attributes: { family: "lab-bot", port: 443, nested: { a: 1 } },
  raw_sha256: SHA,
  license: "Synthetic",
};

export const SOURCE_REVOKED = {
  ...SOURCE_LAB,
  provider_id: "lab-fixture-b",
  provider_name: "AğNöbet laboratory fixture B (synthetic)",
  source_record_id: "lab-b-9",
  source_reference: null,
  status: "revoked",
  revoked_at: "2026-11-10T00:00:00Z",
  revocation_reason: "false_positive",
  provider_confidence: null,
  confidence_scale: null,
  classification: XSS_CLASSIFICATION,
  tags: ["<script>alert(2)</script>"],
  attributes: { note: "<b onmouseover=alert(3)>x</b>" },
};

export const LIMITATIONS = {
  en: "IP addresses are shared (NAT, CDNs, cloud) and reassigned; a listed address may belong to someone else by the time traffic is observed.",
  tr: "IP adresleri paylaşılır (NAT, CDN, bulut) ve yeniden atanır; listelenen adres trafik gözlemlendiğinde başka birine ait olabilir.",
  confidence_en: "Provider confidence is the provider's own 0-100 value, not a calibrated probability; many feeds publish none.",
  confidence_tr: "Sağlayıcı güveni sağlayıcının kendi 0-100 değeridir, kalibre edilmiş bir olasılık değildir; birçok kaynak hiç yayımlamaz.",
};

export const TIMELINE = [
  { time: "2026-10-01T00:00:00Z", kind: "provider_first_seen", provider_id: "lab-fixture" },
  { time: "2026-11-14T00:00:00Z", kind: "provider_last_seen", provider_id: "lab-fixture" },
  { time: "2026-11-15T08:00:05Z", kind: "last_fetched", provider_id: "lab-fixture" },
  { time: "2026-11-15T08:10:00Z", kind: "first_match_recorded", provider_id: null },
  { time: "2026-12-01T00:00:00Z", kind: "expires", provider_id: "lab-fixture" },
];

export const DETAIL = {
  ...INDICATOR_IP,
  sources_detail: [SOURCE_LAB],
  timeline: TIMELINE,
  matches_visible: 1,
  recent_matches: [MATCH_ITEM],
  limitations: LIMITATIONS,
};

export const DETAIL_XSS = {
  ...INDICATOR_XSS,
  sources_detail: [SOURCE_REVOKED],
  timeline: TIMELINE,
  matches_visible: 0,
  recent_matches: [],
  limitations: LIMITATIONS,
};

export const SUMMARY = {
  indicators_total: 20,
  indicators_active: 18,
  active_by_type: { ipv4: 12, domain: 6 },
  providers_by_status: { healthy: 2, unconfigured: 1, disabled: 1, degraded: 1 },
  providers_enabled: 4,
  stale_providers: [{ id: "abusech-threatfox", name: "abuse.ch ThreatFox (IOCs)", last_success_at: "2026-10-01T08:00:00Z" }],
  last_update_at: "2026-11-15T08:00:05Z",
  matches_total: 3,
  matches_active: 2,
  intel_signals: 1,
  recent_matches: [MATCH_ITEM, MATCH_SUBDOMAIN],
  vulnerabilities: 1200,
  kev_catalog_version: "2026.11.10",
};

export const EMPTY_SUMMARY = {
  indicators_total: 0,
  indicators_active: 0,
  active_by_type: {},
  providers_by_status: { unconfigured: 2, disabled: 2 },
  providers_enabled: 0,
  stale_providers: [],
  last_update_at: null,
  matches_total: 0,
  matches_active: 0,
  intel_signals: 0,
  recent_matches: [],
  vulnerabilities: 0,
  kev_catalog_version: null,
};

export const VULN_KNOWN = {
  cve_id: "CVE-2021-44228",
  vendor: "Apache",
  product: "Log4j2",
  name: "Apache Log4j2 Remote Code Execution Vulnerability",
  date_added: "2021-12-10",
  due_date: "2021-12-24",
  short_description: "Apache Log4j2 contains a vulnerability in JNDI features.",
  required_action: "Apply updates per vendor instructions.",
  known_ransomware_use: "Known",
  cwes: ["CWE-20", "CWE-917"],
  catalog_version: "2026.11.10",
  withdrawn: false,
};

export const VULN_UNKNOWN = {
  ...VULN_KNOWN,
  cve_id: "CVE-2022-0001",
  vendor: "Acme",
  product: "Router",
  name: "Acme Router Authentication Bypass",
  known_ransomware_use: "Unknown",
  cwes: [],
  date_added: "2022-03-01",
  due_date: null,
};

export const vulnPage = (items: unknown[], total = items.length, offset = 0) => ({ items, total, limit: 25, offset });
