"use client";

import { useCallback, useEffect, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, Chip, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { apiFailureCode, ignoreBody } from "@/lib/api";
import { ATTACK_LAB, parseAttackLab, reportMarkdown, type AttackLabStatus, type LabResult } from "@/lib/attack-lab";

const L = {
  tr: {
    title: "Saldırı Test Laboratuvarı",
    isolated: "İzole lab · ağa paket çıkmaz",
    lead: "Her düğme gerçek saldırı paketlerini yalnız bu bilgisayarın izole loopback lab adresleri (127.77.0.0/24) arasında üretir; gerçek Npcap yakalaması ve canlı dedektörler sonucu değerlendirir. Gerçek ağa ve başka cihazlara trafik gitmez.",
    sec: "sn", runAll: "Tümünü çalıştır (~6 dk)", stop: "Durdur", run: "Çalıştır", report: "Raporu indir (.md)",
    scenario: "Senaryo", expected: "Beklenen tespit", result: "Son sonuç", noAlert: "Alarm beklenmez",
    detectedOf: (a: number, b: number) => `Tespit edilen saldırı: ${a}/${b}`,
    falsePositives: (n: number | null) => `Normal trafikte yanlış alarm: ${n ?? "—"}`,
    notRun: "Çalıştırılmadı", queued: (n: number) => `${n} senaryo sırada`,
    after: (s: number | null) => s == null ? "tespit edildi" : `${s} sn içinde tespit`,
    verdicts: { pass: "Tespit edildi", pass_with_extra: "Tespit edildi + ek sinyal", fail: "Kaçırıldı", error: "Hata", cancelled: "Durduruldu" },
    clean: "Alarm yok ✓", falseAlarm: (n: number) => `${n} yanlış alarm`,
    phases: { queued: "Sırada", isolation: "İzolasyon doğrulanıyor", starting_capture: "Lab yakalaması başlıyor",
              attacking: "Saldırı trafiği gönderiliyor", evaluating: "Sonuç değerlendiriliyor" },
    analystNote: "Senaryoları yalnız yönetici çalıştırabilir; sonuçlar herkese görünür.",
    alertsNote: "Tespit edilen her saldırı aşağıdaki Canlı IDS uyarılarında da \"lab\" kaynağıyla görünür.",
    errors: { attack_lab_busy: "Bir test zaten çalışıyor.", capture_busy: "Önce çalışan canlı izlemeyi durdurun.",
              lab_capture_blocked: "Lab yakalaması kullanılamıyor (Npcap loopback doğrulanmadı).",
              lab_not_isolated: "Lab ağının yalnız loopback'te olduğu doğrulanamadı; trafik gönderilmedi.",
              lab_capture_not_running: "Lab yakalaması başlamadı." } as Record<string, string>,
  },
  en: {
    title: "Attack Test Lab",
    isolated: "Isolated lab · no packet leaves",
    lead: "Each button generates real attack packets only between this computer's isolated loopback lab addresses (127.77.0.0/24); the real Npcap capture and the live detectors judge the result. No traffic goes to the real network or other devices.",
    sec: "s", runAll: "Run all (~6 min)", stop: "Stop", run: "Run", report: "Download report (.md)",
    scenario: "Scenario", expected: "Expected detection", result: "Last result", noAlert: "No alert expected",
    detectedOf: (a: number, b: number) => `Attacks detected: ${a}/${b}`,
    falsePositives: (n: number | null) => `False alarms on normal traffic: ${n ?? "—"}`,
    notRun: "Not run", queued: (n: number) => `${n} scenario(s) queued`,
    after: (s: number | null) => s == null ? "detected" : `detected within ${s} s`,
    verdicts: { pass: "Detected", pass_with_extra: "Detected + extra signal", fail: "Missed", error: "Error", cancelled: "Stopped" },
    clean: "No alert ✓", falseAlarm: (n: number) => `${n} false alarm(s)`,
    phases: { queued: "Queued", isolation: "Verifying isolation", starting_capture: "Starting lab capture",
              attacking: "Sending attack traffic", evaluating: "Evaluating" },
    analystNote: "Only an administrator can run scenarios; results are visible to everyone.",
    alertsNote: "Every detected attack also appears in the Live IDS alerts below with the \"lab\" source.",
    errors: { attack_lab_busy: "A test is already running.", capture_busy: "Stop the running live monitoring first.",
              lab_capture_blocked: "Lab capture is unavailable (Npcap loopback not verified).",
              lab_not_isolated: "Could not prove the lab network stays on loopback; no traffic was sent.",
              lab_capture_not_running: "The lab capture did not start." } as Record<string, string>,
  },
};

export const DETECTOR_NAMES: Record<Locale, Record<string, string>> = {
  tr: { portscan_behavior: "Port tarama", auth_abuse_rate: "Kimlik doğrulama kötüye kullanımı", beacon_periodicity: "Beacon / C2",
        dns_anomaly: "DNS anomalisi", outbound_volume: "Dışa veri yükleme", single_source_flood: "Tek kaynak flood (DoS)",
        udp_icmp_flood: "UDP/ICMP flood", distributed_flood: "Dağıtık flood (DDoS)" },
  en: { portscan_behavior: "Port scan", auth_abuse_rate: "Authentication abuse", beacon_periodicity: "Beacon / C2",
        dns_anomaly: "DNS anomaly", outbound_volume: "Outbound upload", single_source_flood: "Single-source flood (DoS)",
        udp_icmp_flood: "UDP/ICMP flood", distributed_flood: "Distributed flood (DDoS)" },
};

function Outcome({ r, t, normal }: { r: LabResult; t: (typeof L)["tr"]; normal: boolean }) {
  if (r.verdict === "error") return <Chip tone="danger">{t.verdicts.error}: {t.errors[r.error ?? ""] ?? r.error}</Chip>;
  if (r.verdict === "cancelled") return <Chip tone="muted">{t.verdicts.cancelled}</Chip>;
  if (normal) return r.verdict === "pass" ? <Chip tone="success">{t.clean}</Chip> : <Chip tone="danger">{t.falseAlarm(r.unexpected.length)}</Chip>;
  if (r.verdict === "fail") return <Chip tone="danger">{t.verdicts.fail}</Chip>;
  const first = r.detected[0]?.detectedAfterSeconds ?? null;
  return <Chip tone={r.verdict === "pass" ? "success" : "warning"}>{t.verdicts[r.verdict]} · {t.after(first)}</Chip>;
}

export function AttackLab({ locale }: { locale: Locale }) {
  const t = L[locale];
  const names = DETECTOR_NAMES[locale];
  const { request, isAdmin } = useSession();
  const [status, setStatus] = useState<AttackLabStatus | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      const res = await request(ATTACK_LAB, { parse: parseAttackLab, signal: stop.signal });
      if (stop.signal.aborted) return;
      let running = false;
      if (res.ok) { setStatus(res.data); running = res.data.running !== null; }
      timer = setTimeout(() => void poll(), running ? 1500 : 10_000);
    }
    void poll();
    return () => { stop.abort(); clearTimeout(timer); };
  }, [request, tick]);

  const run = useCallback(async (scenarios: string[]) => {
    setBusy(true); setError("");
    const res = await request(`${ATTACK_LAB}/run`, { method: "POST", parse: ignoreBody, body: { scenarios } });
    if (!res.ok) { const code = apiFailureCode(res.failure); setError(t.errors[code] ?? code); }
    setBusy(false); setTick(n => n + 1);
  }, [request, t]);

  const stopRun = useCallback(async () => {
    setBusy(true);
    await request(`${ATTACK_LAB}/stop`, { method: "POST", parse: ignoreBody, body: {} });
    setBusy(false); setTick(n => n + 1);
  }, [request]);

  function download() {
    if (!status) return;
    const blob = new Blob([reportMarkdown(status, locale, names)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "agnobet-saldiri-test-raporu.md"; a.click();
    URL.revokeObjectURL(url);
  }

  if (!status) return null;
  const running = status.running;
  const current = running ? status.scenarios.find(s => s.id === running.scenario) : undefined;
  const s = status.summary;

  return <section className="soc-panel card-surface min-w-0 space-y-4" data-testid="attack-lab">
    <div className="soc-panel-heading flex flex-wrap items-center justify-between gap-2">
      <h2>{t.title}</h2>
      <Chip tone="primary">{t.isolated}</Chip>
    </div>
    <p className="text-sm text-muted">{t.lead}</p>

    <div className="flex flex-wrap items-center gap-2" data-testid="attack-lab-summary">
      <Chip tone={s.attacksRun && s.attacksDetected === s.attacksRun ? "success" : "muted"}>{t.detectedOf(s.attacksDetected, s.attacksRun)}</Chip>
      <Chip tone={s.falsePositives === 0 ? "success" : s.falsePositives ? "danger" : "muted"}>{t.falsePositives(s.falsePositives)}</Chip>
      <div className="ml-auto flex flex-wrap gap-2">
        {isAdmin && !running && <Button variant="primary" loading={busy} data-testid="attack-lab-run-all"
          onClick={() => void run(status.scenarios.map(x => x.id))}>{t.runAll}</Button>}
        {isAdmin && running && <Button variant="danger" loading={busy} data-testid="attack-lab-stop" onClick={() => void stopRun()}>{t.stop}</Button>}
        <Button disabled={!s.run} onClick={download} data-testid="attack-lab-report">{t.report}</Button>
      </div>
    </div>

    {running && <Notice tone="info" live>
      <span data-testid="attack-lab-running"><strong>{current?.title[locale] ?? running.scenario}</strong> · {t.phases[running.phase] ?? running.phase}
        {running.phase === "attacking" && running.expectedSeconds ? ` (~${running.expectedSeconds} ${t.sec})` : ""}
        {status.queue.length > 0 && ` · ${t.queued(status.queue.length)}`}</span>
    </Notice>}
    {error && <Notice tone="danger" live>{error}</Notice>}
    {!isAdmin && <p className="text-xs text-muted">{t.analystNote}</p>}

    <div className="overflow-x-auto">
      <table className="w-full text-sm" data-testid="attack-lab-table">
        <thead><tr className="text-left text-xs text-muted">
          <th className="py-2 pr-3 font-medium">{t.scenario}</th><th className="py-2 pr-3 font-medium">{t.expected}</th>
          <th className="py-2 pr-3 font-medium">{t.result}</th><th className="py-2" />
        </tr></thead>
        <tbody>
          {status.scenarios.map(sc => <tr key={sc.id} className="border-t border-line align-top" data-testid={`attack-row-${sc.id}`}>
            <td className="py-2.5 pr-3"><div className="font-medium">{sc.title[locale]}</div>
              <div className="text-xs text-muted">{sc.description[locale]}</div></td>
            <td className="py-2.5 pr-3 text-xs">{sc.expected.length ? sc.expected.map(d => names[d] ?? d).join(", ") : t.noAlert}</td>
            <td className="py-2.5 pr-3" data-testid={`attack-result-${sc.id}`}>
              {running?.scenario === sc.id ? <Chip tone="primary">{t.phases[running.phase] ?? running.phase}</Chip>
                : sc.last ? <Outcome r={sc.last} t={t} normal={sc.expected.length === 0} /> : <span className="text-xs text-muted">{t.notRun}</span>}
            </td>
            <td className="py-2.5 text-right">{isAdmin && <Button disabled={!!running || busy} data-testid={`attack-run-${sc.id}`}
              onClick={() => void run([sc.id])}>{t.run}</Button>}</td>
          </tr>)}
        </tbody>
      </table>
    </div>
    <p className="text-xs text-muted">{t.alertsNote}</p>
  </section>;
}
