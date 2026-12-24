import type { RequestFn } from "@/lib/api";
import { sharedPoll } from "@/lib/shared-poll";
import { isRec } from "@/lib/validate";

/** Attack Test Lab (isolated loopback lab): scenarios, the running one and each scenario's last result. */
export const ATTACK_LAB = "/api/v1/windows/live/attack-lab";

export type Verdict = "pass" | "pass_with_extra" | "fail" | "error" | "cancelled";
export type Phase = "queued" | "isolation" | "starting_capture" | "attacking" | "evaluating";

export interface Detection {
  detector: string;
  rules: string[];
  signals: number;
  severity: string;
  detectedAfterSeconds: number | null;
  metrics: Record<string, unknown>;
}

export interface LabResult {
  scenario: string;
  startedAt: string;
  durationSeconds: number;
  isolation: boolean | null;
  generator: Record<string, unknown>;
  error: string | null;
  expected: string[];
  detected: Detection[];
  missed: string[];
  unexpected: Detection[];
  verdict: Verdict;
  capturedPackets: number;
}

export interface Scenario {
  id: string;
  expected: string[];
  seconds: number;
  title: { tr: string; en: string };
  description: { tr: string; en: string };
  last: LabResult | null;
}

export interface AttackLabStatus {
  running: { scenario: string; phase: Phase; startedAt: string | null; expectedSeconds: number | null } | null;
  queue: string[];
  scenarios: Scenario[];
  summary: { scenarios: number; run: number; attacksDetected: number; attacksRun: number;
             falsePositives: number | null; extraDetections: number };
  isolation: string;
}

const VERDICTS: readonly Verdict[] = ["pass", "pass_with_extra", "fail", "error", "cancelled"];
const strs = (v: unknown): string[] | null => Array.isArray(v) && v.every(x => typeof x === "string") ? v : null;
const text = (v: unknown): { tr: string; en: string } | null =>
  isRec(v) && typeof v.tr === "string" && typeof v.en === "string" ? { tr: v.tr, en: v.en } : null;

function detection(v: unknown): Detection | null {
  if (!isRec(v) || typeof v.detector !== "string") return null;
  return { detector: v.detector, rules: strs(v.rules) ?? [], signals: typeof v.signals === "number" ? v.signals : 0,
    severity: typeof v.severity === "string" ? v.severity : "", metrics: isRec(v.metrics) ? v.metrics : {},
    detectedAfterSeconds: typeof v.detectedAfterSeconds === "number" ? v.detectedAfterSeconds : null };
}

function result(v: unknown): LabResult | null {
  if (!isRec(v) || typeof v.scenario !== "string" || !VERDICTS.includes(v.verdict as Verdict)) return null;
  const detected = Array.isArray(v.detected) ? v.detected.map(detection) : [];
  const unexpected = Array.isArray(v.unexpected) ? v.unexpected.map(detection) : [];
  if (detected.some(d => !d) || unexpected.some(d => !d)) return null;
  return { scenario: v.scenario, verdict: v.verdict as Verdict, startedAt: typeof v.startedAt === "string" ? v.startedAt : "",
    durationSeconds: typeof v.durationSeconds === "number" ? v.durationSeconds : 0,
    isolation: typeof v.isolation === "boolean" ? v.isolation : null, generator: isRec(v.generator) ? v.generator : {},
    error: typeof v.error === "string" ? v.error : null, expected: strs(v.expected) ?? [], missed: strs(v.missed) ?? [],
    detected: detected as Detection[], unexpected: unexpected as Detection[],
    capturedPackets: typeof v.capturedPackets === "number" ? v.capturedPackets : 0 };
}

export function parseAttackLab(v: unknown): AttackLabStatus | null {
  if (!isRec(v) || !Array.isArray(v.scenarios) || !isRec(v.summary)) return null;
  const scenarios: Scenario[] = [];
  for (const raw of v.scenarios) {
    if (!isRec(raw) || typeof raw.id !== "string") return null;
    const title = text(raw.title), description = text(raw.description), expected = strs(raw.expected);
    if (!title || !description || !expected) return null;
    scenarios.push({ id: raw.id, title, description, expected, seconds: typeof raw.seconds === "number" ? raw.seconds : 0,
      last: raw.last == null ? null : result(raw.last) });
  }
  const s = v.summary;
  const n = (x: unknown) => (typeof x === "number" ? x : 0);
  const running = isRec(v.running) && typeof v.running.scenario === "string" && typeof v.running.phase === "string"
    ? { scenario: v.running.scenario, phase: v.running.phase as Phase,
        startedAt: typeof v.running.startedAt === "string" ? v.running.startedAt : null,
        expectedSeconds: typeof v.running.expectedSeconds === "number" ? v.running.expectedSeconds : null }
    : null;
  return { running, queue: strs(v.queue) ?? [], scenarios, isolation: typeof v.isolation === "string" ? v.isolation : "",
    summary: { scenarios: n(s.scenarios), run: n(s.run), attacksDetected: n(s.attacksDetected), attacksRun: n(s.attacksRun),
      falsePositives: typeof s.falsePositives === "number" ? s.falsePositives : null, extraDetections: n(s.extraDetections) } };
}

const lab = sharedPoll<AttackLabStatus>((request, signal) => request(ATTACK_LAB, { parse: parseAttackLab, signal }),
  (s) => (s?.running ? 1_500 : 10_000));
export const refreshLab = lab.refresh;
/** The lab status, read once per tab for the panel and the session bar. */
export const useLabStatus = (request: RequestFn, enabled = true) => lab.usePoll(request, enabled);

/** Markdown validation report from the last result of every scenario (for the presentation). */
export function reportMarkdown(status: AttackLabStatus, locale: "tr" | "en", names: Record<string, string>, now = new Date()): string {
  const tr = locale === "tr";
  const s = status.summary;
  const lines = [
    tr ? "# AğNöbet · Saldırı Test Laboratuvarı doğrulama raporu" : "# AğNöbet · Attack Test Lab validation report",
    "",
    `${tr ? "Oluşturulma" : "Generated"}: ${now.toISOString()}`,
    `${tr ? "Ortam" : "Environment"}: ${status.isolation}`,
    tr ? "Trafik yalnız izole loopback lab adresleri arasında üretildi; gerçek ağa paket çıkmadı. Paketler gerçek Npcap yakalamasıyla alındı ve canlı dedektörlerle değerlendirildi."
       : "Traffic was generated only between isolated loopback lab addresses; no packet left for a real network. Packets were taken by the real Npcap capture and judged by the live detectors.",
    "",
    `${tr ? "Tespit edilen saldırı" : "Attacks detected"}: ${s.attacksDetected}/${s.attacksRun} · ${tr ? "Normal trafikte yanlış alarm" : "False alarms on normal traffic"}: ${s.falsePositives ?? "—"}`,
    "",
    tr ? "| Senaryo | Beklenen | Sonuç | Tespit süresi (sn) | Yakalanan paket | Başlangıç |"
       : "| Scenario | Expected | Result | Detected after (s) | Captured packets | Started |",
    "|---|---|---|---|---|---|",
  ];
  for (const sc of status.scenarios) {
    const r = sc.last;
    const expected = sc.expected.length ? sc.expected.map(d => names[d] ?? d).join(", ") : (tr ? "alarm yok" : "no alert");
    if (!r) { lines.push(`| ${sc.title[locale]} | ${expected} | ${tr ? "çalıştırılmadı" : "not run"} | | | |`); continue; }
    const after = r.detected.map(d => d.detectedAfterSeconds ?? "—").join(", ");
    const extra = r.unexpected.length ? ` (+${r.unexpected.map(u => names[u.detector] ?? u.detector).join(", ")})` : "";
    lines.push(`| ${sc.title[locale]} | ${expected} | ${r.verdict}${r.error ? ` · ${r.error}` : ""}${extra} | ${after} | ${r.capturedPackets} | ${r.startedAt} |`);
  }
  lines.push("", tr
    ? "Tespit süresi: saldırı trafiğinin başlangıcından, sinyali üreten pencerenin kapandığı ana kadar (10 sn veya 60 sn pencereler; beacon için 8 periyodik bağlantı gerekir)."
    : "Detected after: from the start of the attack traffic to the close of the window that produced the signal (10 s or 60 s windows; beacon needs 8 periodic connections).");
  return lines.join("\n") + "\n";
}
