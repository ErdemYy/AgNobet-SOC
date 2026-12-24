"use client";

import { useCallback, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Fold, useCompact } from "@/components/ui/fold";
import { Button, Chip, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { DETECTOR_NAMES } from "@/i18n/detector-names";
import { apiFailureCode, ignoreBody } from "@/lib/api";
import { ATTACK_LAB, refreshLab, reportMarkdown, useLabStatus, type LabResult } from "@/lib/attack-lab";
import { plainError } from "@/lib/error-messages";
import { useStop } from "@/lib/stop-session";
import { StopButton, StopNotice, stoppingText } from "./stop-control";

const L = {
  tr: {
    title: "Saldırı Test Laboratuvarı",
    isolated: "İzole laboratuvar · ağa paket çıkmaz",
    lead: "Normal trafik senaryosu yalnız olağan istekler üretir; saldırı içermez ve yanlış alarmı denetler. Diğer senaryolar seçilen saldırının trafiğini üretir. Hepsi bu bilgisayarın izole loopback adreslerinde (127.77.0.0/24) kalır; gerçek ağa veya başka cihazlara trafik gitmez. Sonucu Npcap yakalaması ve canlı dedektörler belirler.",
    sec: "sn", verifying: "Sürüyor", runAll: "Tümünü çalıştır (~6 dk)", stop: "Durdur", run: "Çalıştır", report: "Raporu indir (.md)",
    scenario: "Senaryo", expected: "Beklenen tespit", result: "Son sonuç", noAlert: "Alarm beklenmez",
    detectedOf: (a: number, b: number) => b ? `Tespit edilen saldırı: ${a}/${b}` : "Saldırı senaryosu çalıştırılmadı", scenarios: "Senaryolar", otherError: "Beklenmeyen hata",
    falsePositives: (n: number | null) => `Normal trafikte yanlış alarm: ${n ?? "—"}`,
    notRun: "Çalıştırılmadı", queued: (n: number) => `${n} senaryo sırada`,
    after: (s: number | null) => s == null ? "tespit edildi" : `${s} sn içinde tespit`,
    verdicts: { pass: "Tespit edildi", pass_with_extra: "Tespit edildi + ek sinyal", fail: "Kaçırıldı", error: "Hata", cancelled: "Durduruldu" },
    clean: "Alarm yok ✓", falseAlarm: (n: number) => `${n} yanlış alarm`,
    phases: { queued: "Sırada", isolation: "İzolasyon doğrulanıyor", starting_capture: "Laboratuvar yakalaması başlıyor",
              attacking: "Saldırı trafiği gönderiliyor", normal: "Normal test trafiği oluşturuluyor", evaluating: "Sonuç değerlendiriliyor" },
    analystNote: "Senaryoları yalnız yönetici çalıştırabilir; sonuçlar herkese görünür.",
    alertsNote: "Tespit edilen her saldırı Alarmlar bölümünde \"İzole laboratuvar\" kaynağıyla da görünür.",
    errors: { attack_lab_busy: "Bir test zaten çalışıyor.", capture_busy: "Önce çalışan canlı izlemeyi durdurun.",
              lab_capture_blocked: "Lab yakalaması kullanılamıyor (Npcap loopback doğrulanmadı).",
              lab_not_isolated: "Lab ağının yalnız loopback'te olduğu doğrulanamadı; trafik gönderilmedi.",
              lab_capture_not_running: "Lab yakalaması başlamadı.",
              owner_session_ended: "Testi başlatan yönetici oturumu kapandı; kalan senaryolar çalıştırılmadı.",
              lab_budget_exceeded: "Test başlatılmadı: en az 10 GB boş disk gerekir. Yer yeterliyse test kayıtları sınırına ulaşmıştır.",
              preregistration_unavailable: "Ön kayıt doğrulanamadı; test başlatılmadı.",
              reference_log_unavailable: "Referans etiket günlüğü doğrulanamadı; test durduruldu." } as Record<string, string>,
  },
  en: {
    title: "Attack Test Lab",
    isolated: "Isolated lab · no packet leaves",
    lead: "The normal traffic scenario generates ordinary requests only; it contains no attack and checks for false alarms. Every other scenario generates the traffic of the attack it names. All of it stays on this computer's isolated loopback addresses (127.77.0.0/24); nothing goes to the real network or other devices. The Npcap capture and the live detectors give the result.",
    sec: "s", verifying: "In progress", runAll: "Run all (~6 min)", stop: "Stop", run: "Run", report: "Download report (.md)",
    scenario: "Scenario", expected: "Expected detection", result: "Last result", noAlert: "No alert expected",
    detectedOf: (a: number, b: number) => b ? `Attacks detected: ${a}/${b}` : "No attack scenario was run", scenarios: "Scenarios", otherError: "Unexpected error",
    falsePositives: (n: number | null) => `False alarms on normal traffic: ${n ?? "—"}`,
    notRun: "Not run", queued: (n: number) => `${n} scenario(s) queued`,
    after: (s: number | null) => s == null ? "detected" : `detected within ${s} s`,
    verdicts: { pass: "Detected", pass_with_extra: "Detected + extra signal", fail: "Missed", error: "Error", cancelled: "Stopped" },
    clean: "No alert ✓", falseAlarm: (n: number) => `${n} false alarm(s)`,
    phases: { queued: "Queued", isolation: "Verifying isolation", starting_capture: "Starting lab capture",
              attacking: "Sending attack traffic", normal: "Generating normal test traffic", evaluating: "Evaluating" },
    analystNote: "Only an administrator can run scenarios; results are visible to everyone.",
    alertsNote: "Every detected attack also appears in the Alerts section with the \"Isolated lab\" source.",
    errors: { attack_lab_busy: "A test is already running.", capture_busy: "Stop the running live monitoring first.",
              lab_capture_blocked: "Lab capture is unavailable (Npcap loopback not verified).",
              lab_not_isolated: "Could not prove the lab network stays on loopback; no traffic was sent.",
              lab_capture_not_running: "The lab capture did not start.",
              owner_session_ended: "The administrator session that started the test ended; the remaining scenarios were not run.",
              lab_budget_exceeded: "The test was not started: it needs at least 10 GB of free disk space. If there is enough, the limit of stored test runs was reached.",
              preregistration_unavailable: "The preregistration could not be verified; the test was not started.",
              reference_log_unavailable: "The reference label log could not be verified; the test was stopped." } as Record<string, string>,
  },
};

export { DETECTOR_NAMES };

function Outcome({ r, t, normal }: { r: LabResult; t: (typeof L)["tr"]; normal: boolean }) {
  if (r.verdict === "error") return <span data-code={r.error ?? undefined}><Chip tone="danger">{t.verdicts.error}: {t.errors[r.error ?? ""] ?? t.otherError}</Chip></span>;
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
  const { data: status, failed } = useLabStatus(request);
  const active = !status || failed ? null : status.running !== null;
  const stop = useStop("lab", request, active);
  const compact = useCompact();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (scenarios: string[]) => {
    setBusy(true); setError("");
    const res = await request(`${ATTACK_LAB}/run`, { method: "POST", parse: ignoreBody, body: { scenarios } });
    if (!res.ok) { const code = apiFailureCode(res.failure); setError(plainError(locale, code, t.errors)); }
    setBusy(false); refreshLab();
  }, [request, t, locale]);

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
  // A scenario without an expected detection is the normal-traffic control, not an attack.
  const phase = !running ? "" : stop.phase === "stopping" ? stoppingText(locale) : running.phase === "attacking" && current?.expected.length === 0 ? t.phases.normal : t.phases[running.phase] ?? t.verifying;

  return <section className="soc-panel card-surface min-w-0 space-y-4" data-testid="attack-lab">
    <div className="soc-panel-heading flex flex-wrap items-center justify-between gap-2">
      <h2>{t.title}</h2>
      <Chip tone="primary">{t.isolated}</Chip>
    </div>
    <div className="flex flex-wrap items-center gap-2" data-testid="attack-lab-summary">
      <Chip tone={s.attacksRun && s.attacksDetected === s.attacksRun ? "success" : "muted"}>{t.detectedOf(s.attacksDetected, s.attacksRun)}</Chip>
      <Chip tone={s.falsePositives === 0 ? "success" : s.falsePositives ? "danger" : "muted"}>{t.falsePositives(s.falsePositives)}</Chip>
      {/* Never inside the section that can be folded away. */}
      {isAdmin && running && <StopButton className="ml-auto" stop={stop} label={t.stop} locale={locale} testId="attack-lab-stop" />}
    </div>

    {running && <Notice tone="info" live>
      <span data-testid="attack-lab-running"><strong>{current?.title[locale] ?? running.scenario}</strong> · {phase}
        {stop.phase !== "stopping" && running.phase === "attacking" && running.expectedSeconds ? ` (~${running.expectedSeconds} ${t.sec})` : ""}
        {status.queue.length > 0 && ` · ${t.queued(status.queue.length)}`}</span>
    </Notice>}
    {!compact && <StopNotice stop={stop} known={active !== null} locale={locale} testId="attack-lab-stop-note" />}
    {error && <Notice tone="danger" live>{error}</Notice>}
    {/* On phones and tablets a starting test folds the list away; it can be opened again. The end brings the choice back. */}
    <Fold key={compact && running ? "test" : "list"} {...(compact && running ? {} : { anchor: "lab" })} title={t.scenarios} aside={status.scenarios.length} open={!!running && !compact} testId="attack-lab-scenarios">
    <p className="text-sm text-muted">{t.lead}</p>
    <div className="flex flex-wrap gap-2">
      {isAdmin && !running && <Button variant="primary" loading={busy} data-testid="attack-lab-run-all"
        onClick={() => void run(status.scenarios.map(x => x.id))}>{t.runAll}</Button>}
      <Button disabled={!s.run} onClick={download} data-testid="attack-lab-report">{t.report}</Button>
    </div>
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
              {running?.scenario === sc.id ? <Chip tone="primary">{phase}</Chip>
                : sc.last ? <Outcome r={sc.last} t={t} normal={sc.expected.length === 0} /> : <span className="text-xs text-muted">{t.notRun}</span>}
            </td>
            <td className="py-2.5 text-right">{isAdmin && <Button disabled={!!running || busy} data-testid={`attack-run-${sc.id}`}
              onClick={() => void run([sc.id])}>{t.run}</Button>}</td>
          </tr>)}
        </tbody>
      </table>
    </div>
    <p className="text-xs text-muted">{t.alertsNote}</p>
    </Fold>
  </section>;
}
