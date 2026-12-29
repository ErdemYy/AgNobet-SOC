"use client";

import { useEffect, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, CheckboxField, Chip, Notice, SelectField, TextField } from "@/components/ui/primitives";
import { liveDetectorName } from "@/i18n/detector-names";
import type { Locale } from "@/i18n/config";
import { apiFailureCode } from "@/lib/api";
import { plainError } from "@/lib/error-messages";
import {
  CONDITIONS, MAX_MINUTES, PURPOSES, createConsent, draftError, getValidation, listConsents, revokeConsent, startWithConsent,
  type Condition, type Consent, type ConsentDraft, type CreatedConsent, type Purpose, type ValidationStatus,
} from "@/lib/live-measurement";
import { calmer } from "@/lib/resource-state";
import { isRec } from "@/lib/validate";

const GATES: Record<Locale, Record<string, string>> = {
  tr: { blocked: "Kapalı", shadow_ready: "Yalnız not eder", live_candidate: "Uyarı verebilir", unknown: "Bilinmiyor" },
  en: { blocked: "Off", shadow_ready: "Only notes", live_candidate: "May alert", unknown: "Unknown" },
};
const POLL_MS = 5000;
type Adapter = { id: string; name: string; description: string; ready: boolean };

const L = {
  en: {
    title: "Validation consent and normal measurement",
    lead: "A capture beyond the plain 60-second observation needs a scoped, time-limited consent bound to one network connection. No capture file is written; normal measurements keep only per-window counts without addresses.",
    purpose: { portscan_lab: "PortScan test window (60 s sessions)", benign_measurement: "Normal Wi-Fi measurement (one session)", virtual_lab_portscan: "Safe test PortScan (loopback only, 90 s sessions)" },
    condition: { web: "Web browsing", file_transfer: "File transfer", media: "Media / calls", idle: "Idle / background", mixed: "Mixed" },
    adapter: "Wi-Fi network connection", purposeLabel: "Purpose", conditionLabel: "Traffic condition", minutes: "Duration (minutes)", scope: "Scope: owned devices, network, purpose",
    noRawPcap: "I confirm: only my own or explicitly authorised devices and network; no raw capture file is stored.",
    create: "Record consent", start: "Start consented session", revoke: "Revoke",
    tokenNote: "This consent can start its session now. The token is held only on this page and is not shown again.",
    errors: { interface: "Choose a ready Wi-Fi network connection.", duration: "Duration is outside the allowed range.", condition: "Choose the traffic condition.",
      scope: "Describe the scope (1–200 characters).", noRawPcap: "Confirm the scope and storage terms." },
    consents: "Recorded consents", none: "No consent recorded.", sessions: "sessions",
    state: { active: "Active", expired: "Expired", exhausted: "Used", revoked: "Revoked" },
    reports: "Normal measurement results", noReports: "No normal measurement has been recorded. Results appear after a consented measurement session ends.",
    warmup: "DDoS warm-up windows (excluded)", evaluated: "Evaluated windows", falseAlarms: "False alarms", effective: "Effective windows",
    fpr: "False alarm rate (95% range)", perHour: "False alarms per hour (95% range)", gate: "What it may do", pending: "Open conditions",
    gateNote: "Normal evidence only. The acceptance changes only through a separate, user-approved step.",
    started: "Consented session started.",
  },
  tr: {
    title: "Doğrulama izni ve normal ölçüm",
    lead: "Basit 60 saniyelik gözlemin ötesindeki izleme için tek bir ağ bağlantısına bağlı, kapsamlı ve süreli izin gerekir. İzleme dosyası yazılmaz; normal ölçüm yalnız adres içermeyen pencere sayılarını saklar.",
    purpose: { portscan_lab: "PortScan deneme penceresi (60 sn oturumlar)", benign_measurement: "Normal Wi-Fi ölçümü (tek oturum)", virtual_lab_portscan: "Güvenli deneme PortScan (yalnız loopback, 90 sn oturumlar)" },
    condition: { web: "Web gezintisi", file_transfer: "Dosya aktarımı", media: "Medya / görüşme", idle: "Boşta / arka plan", mixed: "Karışık" },
    adapter: "Wi-Fi ağ bağlantısı", purposeLabel: "Amaç", conditionLabel: "Trafik koşulu", minutes: "Süre (dakika)", scope: "Kapsam: sahip olunan cihazlar, ağ, amaç",
    noRawPcap: "Onaylıyorum: yalnız bana ait veya açıkça yetkilendirilmiş cihazlar ve ağ; ham izleme dosyası saklanmaz.",
    create: "İzni kaydet", start: "İzinli oturumu başlat", revoke: "İptal et",
    tokenNote: "Bu izin oturumunu şimdi başlatabilir. Belirteç yalnız bu sayfada tutulur ve tekrar gösterilmez.",
    errors: { interface: "Hazır bir Wi-Fi ağ bağlantısı seçin.", duration: "Süre izin verilen aralığın dışında.", condition: "Trafik koşulunu seçin.",
      scope: "Kapsamı yazın (1–200 karakter).", noRawPcap: "Kapsam ve saklama koşullarını onaylayın." },
    consents: "Kayıtlı izinler", none: "Kayıtlı izin yok.", sessions: "oturum",
    state: { active: "Etkin", expired: "Süresi doldu", exhausted: "Kullanıldı", revoked: "İptal edildi" },
    reports: "Normal ölçüm sonuçları", noReports: "Kayıtlı normal ölçüm yok. Sonuçlar izinli bir ölçüm oturumu bittiğinde görünür.",
    warmup: "DDoS ısınma pencereleri (hariç)", evaluated: "Değerlendirilen pencere", falseAlarms: "Yanlış uyarı", effective: "Etkin pencere",
    fpr: "Yanlış uyarı oranı (%95 aralık)", perHour: "Saatte yanlış uyarı (%95 aralık)", gate: "Ne yapabilir?", pending: "Açık koşullar",
    gateNote: "Yalnız normal kanıt. Kabul durumu yalnız ayrı ve kullanıcı onaylı bir adımla değişir.",
    started: "İzinli oturum başlatıldı.",
  },
} as const;

const fmt = (v: number | null | undefined, digits = 4) => (v === null || v === undefined ? "—" : String(Number(v.toFixed(digits))));
const interval = (p: [number | null, number | null] | null) => (p ? `${fmt(p[0])} – ${fmt(p[1])}` : "—");

export function MeasurementPanel({ locale }: { locale: Locale }) {
  const t = L[locale];
  const { request, isAdmin } = useSession();
  const [adapters, setAdapters] = useState<Adapter[]>([]);
  const [consents, setConsents] = useState<Consent[]>([]);
  const [validation, setValidation] = useState<ValidationStatus | null>(null);
  const [draft, setDraft] = useState<ConsentDraft>({ interface: "", purpose: "benign_measurement", durationMinutes: 30, condition: "web", scope: "", noRawPcap: false });
  const [created, setCreated] = useState<CreatedConsent | null>(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      if (document.hidden) { timer = setTimeout(() => void poll(), POLL_MS); return; }
      const [v, c, live] = await Promise.all([
        getValidation(request, stop.signal),
        isAdmin ? listConsents(request, stop.signal) : null,
        isAdmin ? request("/api/v1/windows/live", { parse: (x: unknown) => (isRec(x) && Array.isArray(x.adapters) ? x.adapters as Adapter[] : null), signal: stop.signal }) : null,
      ]);
      if (stop.signal.aborted) return;
      if (v.ok) setValidation(v.data);
      if (c?.ok) setConsents(c.data);
      if (live?.ok) setAdapters(live.data);
      timer = setTimeout(() => void poll(), calmer(POLL_MS));
    }
    void poll();
    return () => { stop.abort(); clearTimeout(timer); };
  }, [request, isAdmin, tick]);

  const problem = draftError(draft);
  function update(patch: Partial<ConsentDraft>) {
    setDraft((d) => {
      const next = { ...d, ...patch };
      if (patch.purpose) next.condition = patch.purpose === "benign_measurement" ? (d.condition ?? "web") : null;
      return next;
    });
  }

  async function record() {
    setError(""); setNote("");
    if (problem) { setError(t.errors[problem as keyof typeof t.errors]); return; }
    setBusy(true);
    const result = await createConsent(request, draft);
    setBusy(false);
    if (result.ok) { setCreated(result.data); setTick((n) => n + 1); } else setError(plainError(locale, apiFailureCode(result.failure)));
  }

  async function start() {
    if (!created) return;
    setError(""); setBusy(true);
    const result = await startWithConsent(request, created.interface, created.token);
    setBusy(false);
    // A benign measurement token is single-use: drop it whatever happened. A lab window keeps it for its next 60 s session.
    if (created.purpose === "benign_measurement") setCreated(null);
    if (result.ok) setNote(t.started); else setError(plainError(locale, apiFailureCode(result.failure)));
    setTick((n) => n + 1);
  }

  async function revoke(id: string) {
    setError("");
    const result = await revokeConsent(request, id);
    if (!result.ok) setError(plainError(locale, apiFailureCode(result.failure)));
    if (created?.id === id) setCreated(null);
    setTick((n) => n + 1);
  }

  return <section className="soc-panel card-surface min-w-0 space-y-4" data-testid="measurement-panel">
    <div className="soc-panel-heading"><h2>{t.title}</h2></div>
    <p className="text-sm text-muted">{t.lead}</p>
    {error && <Notice tone="warning" testId="measurement-error">{error}</Notice>}
    {note && <Notice testId="measurement-note">{note}</Notice>}

    {isAdmin && <div className="grid gap-3 lg:grid-cols-2" data-testid="consent-form">
      <SelectField label={t.adapter} value={draft.interface} onChange={(e) => update({ interface: e.target.value })}
        options={[{ value: "", label: "—" }, ...adapters.filter((a) => a.ready).map((a) => ({ value: a.id, label: `${a.name} · ${a.description}` }))]} />
      <SelectField label={t.purposeLabel} value={draft.purpose} onChange={(e) => update({ purpose: e.target.value as Purpose })}
        options={PURPOSES.map((p) => ({ value: p, label: t.purpose[p] }))} />
      <TextField label={t.minutes} type="number" min={1} max={MAX_MINUTES[draft.purpose]} value={String(draft.durationMinutes)}
        onChange={(e) => update({ durationMinutes: Number(e.target.value) })} />
      {draft.purpose === "benign_measurement" && <SelectField label={t.conditionLabel} value={draft.condition ?? "web"}
        onChange={(e) => update({ condition: e.target.value as Condition })} options={CONDITIONS.map((c) => ({ value: c, label: t.condition[c] }))} />}
      <TextField label={t.scope} maxLength={200} value={draft.scope} onChange={(e) => update({ scope: e.target.value })} className="lg:col-span-2" />
      <div className="lg:col-span-2"><CheckboxField label={t.noRawPcap} checked={draft.noRawPcap} onChange={(v) => update({ noRawPcap: v })} testId="consent-confirm" /></div>
      <div className="flex flex-wrap gap-2 lg:col-span-2">
        <Button variant="primary" loading={busy} disabled={problem !== null} onClick={() => void record()} data-testid="consent-create">{t.create}</Button>
        {created && <Button loading={busy} onClick={() => void start()} data-testid="consent-start">{t.start}</Button>}
      </div>
      {created && <p className="text-xs text-muted lg:col-span-2" data-testid="consent-token-note">{t.tokenNote}</p>}
    </div>}

    {isAdmin && <div className="space-y-2" data-testid="consent-list">
      <h3 className="font-medium">{t.consents}</h3>
      {consents.length === 0 ? <p className="text-sm text-muted">{t.none}</p> : <ul className="space-y-2 text-sm">
        {consents.slice(0, 20).map((c) => <li key={c.id} className="flex flex-wrap items-center gap-2 rounded-md border border-line px-3 py-2" data-testid="consent-row">
          <Chip tone={c.state === "active" ? "primary" : "muted"} data={c.state}>{t.state[c.state]}</Chip>
          <span>{t.purpose[c.purpose]}</span>
          {c.condition && <span className="text-muted">{t.condition[c.condition]}</span>}
          <span className="font-mono text-xs">{c.durationMinutes} min · {c.sessionsUsed}/{c.maxSessions} {t.sessions}</span>
          <span className="break-all text-xs text-muted">{c.scope}</span>
          {c.state === "active" && <Button onClick={() => void revoke(c.id)} data-testid="consent-revoke">{t.revoke}</Button>}
        </li>)}
      </ul>}
    </div>}

    <div className="space-y-2" data-testid="measurement-results">
      <h3 className="font-medium">{t.reports}</h3>
      {!validation || validation.reports.length === 0 ? <Notice live={false} testId="measurement-empty">{t.noReports}</Notice> : <>
        <p className="text-sm">{validation.sessions} · {t.warmup}: <span className="font-mono">{validation.ddosWarmupWindows}</span></p>
        <div className="overflow-x-auto"><table className="w-full text-left text-xs">
          <thead><tr><th>{locale === "tr" ? "Kontrol" : "Check"}</th><th>{t.evaluated}</th><th>{t.effective}</th><th>{t.falseAlarms}</th><th>{t.fpr}</th><th>{t.perHour}</th><th>{t.gate}</th><th>{t.pending}</th></tr></thead>
          <tbody>{Object.entries(validation.detectors).map(([name, d]) => <tr key={name} data-testid="measurement-row" data-gate={d.gate}>
            <td data-code={name}>{liveDetectorName(name, locale) ?? name}</td><td>{d.evaluatedWindows}</td><td>{d.effectiveWindows ?? "—"}</td><td>{d.falseAlarms}</td>
            <td>{interval(d.fprInterval95)}</td><td>{interval(d.falseAlarmsPerHourInterval95)}</td><td data-code={d.gate}>{GATES[locale][d.gate] ?? GATES[locale].unknown}</td>
            <td className="text-muted">{d.reasons.length ? <details><summary className="cursor-pointer">{d.reasons.length}</summary><code className="break-words">{d.reasons.join(", ")}</code></details> : "—"}</td>
          </tr>)}</tbody>
        </table></div>
        <p className="text-xs text-muted">{t.gateNote}</p>
      </>}
    </div>
  </section>;
}
