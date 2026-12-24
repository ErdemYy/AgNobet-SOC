"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useSession } from "@/components/auth/session-provider";
import { DetectorHealth, qualityReasons } from "./detector-health";
import { Fold, useNarrow } from "@/components/ui/fold";
import { Button, CONTROL, Chip, Notice } from "@/components/ui/primitives";
import { SeverityMarker } from "@/components/ui/severity";
import { MetricCard } from "@/components/ui/soc";
import type { Locale } from "@/i18n/config";
import { alertName, categoryName } from "@/i18n/alert-names";
import { replyLabels } from "@/i18n/reply-observation";
import { sourceNames } from "@/i18n/source-names";
import { windowsState } from "@/i18n/windows-live";
import { apiFailureCode } from "@/lib/api";
import { plainError } from "@/lib/error-messages";
import { endpointName } from "@/lib/command-center";
import { ReplyFacts } from "./reply-facts";
import { refreshIds, useIdsStatus } from "@/lib/ids-feed";
import { firstVisibleStamp, type ClockStamp } from "@/lib/latency";
import {
  NEXT_STATUSES, REPLAY_CASES, floodEvidence, freshLiveAlerts, listAlerts, runIdsReplay, setAlertStatus,
  type AlertSource, type AlertStatus, type Gate, type IdsStatus, type LiveAlert, type ReplayCase,
} from "@/lib/live-ids";

export const NOTIFY_KEY = "agnobet.liveIds.notifications";
const POLL_MS = 3000;

const L = {
  en: {
    title: "Alerts", sources: sourceNames.en,
    sourceNote: { live: "Raised from the authorised live capture.", lab_live: "Raised from real packets inside the isolated lab. Not a real network; never counted as live.", offline_replay: "Replay of a fixed labelled capture. Never counted as live." },
    status: { new: "New", acknowledged: "Reviewed", false_positive: "False positive", closed: "Closed" },
    actions: { acknowledged: "Mark reviewed", false_positive: "False positive", closed: "Close" },
    unverified: "Unverified", unverifiedNote: "This detector has not yet been verified on a real network: check before acting.",
    floodUnattributed: "Flood candidate, sources unverified",
    floodUnattributedNote: "Visible addresses do not prove independent senders (NAT or spoofed addresses), so DoS and DDoS are not told apart. Detector type:",
    evidenceInsufficient: "Insufficient evidence",
    evidenceInsufficientNote: "The observation window is degraded or incomplete: its counts are not conclusive and a missing alert is not proof of absence.",
    floodState: { candidate: "Candidate", quality: "Evidence quality", visible: "Visible sources", verified: "Verified class",
      sufficient: "Sufficient", insufficient: "Insufficient", unknown: "Unknown", notVerified: "Not verified (independent sources unknown)" },
    gate: { research_only: "Research only", shadow_ready: "Shadow", live_candidate: "Live candidate", live_verified: "Live verified", blocked: "Blocked" },
    severity: { info: "Info", low: "Low", medium: "Medium", high: "High", critical: "Critical" },
    open: "Open", total: "Total", lastAlert: "Last alert", none: "—",
    empty: { live: "No live alert has been raised. Alerts appear only when an authorised live capture meets a detector's rule.",
      lab_live: "No lab alert. Lab alerts appear only during an authorised isolated lab session.",
      offline_replay: "No alert from an offline recording." },
    firstSeen: "First seen", lastSeen: "Last seen", occurrences: "Occurrences", detector: "Detector", quality: "Data quality",
    evidence: "Evidence", window: "Window fingerprint", samples: "Masked header samples", conditions: "Conditions",
    incident: "Open incident", reason: "Reason (optional)", conflict: "The alert changed elsewhere; the list was refreshed.",
    matrix: "Detector validation gates", matrixNote: "Only detectors marked as alerting can raise an alert. Everything else is observed in Shadow and never alerts.",
    alerting: "Alerts", shadowOnly: "Shadow only",
    shadow: "Shadow observations (not alerts)", shadowNote: "Rules that are not validated for alerting, or windows with degraded data quality. They never create incidents.",
    shadowEmpty: "No Shadow observation yet.", abstained: "Abstained", shadowDecision: "Shadow",
    replay: "Analyse an offline recording (admin)", replayNote: "Replays a fixed, checksum-verified capture through the same pipeline. Results are labelled \"Offline recording\".",
    notDistributed: "Not distributed: the CIC-IDS2017 excerpts are not part of this package (the publisher states no redistribution terms), so these replays cannot run here.",
    replayResult: (c: string, s: number, a: number) => `${c}: ${s} signal(s), ${a} alert(s). Not counted as live.`,
    notify: "Browser notifications for new live alerts", notifyDenied: "The browser blocked notifications.",
    capture: "Capture", pipeline: (p: number, s: number) => `${p.toLocaleString("en")} packets · ${s} signal(s)`,
    captureSource: sourceNames.en,
    alertSource: sourceNames.en,
    detectorGate: "Detector validation gate",
    engines: "Suricata / Zeek live engines", loadFailed: "The live IDS status could not be loaded.",
  },
  tr: {
    title: "Alarmlar", sources: sourceNames.tr,
    sourceNote: { live: "Yetkili canlı yakalamadan üretildi.", lab_live: "İzole laboratuvardaki gerçek paketlerden üretildi. Gerçek ağ değildir; canlı sayılmaz.", offline_replay: "Sabit, etiketli bir kayıttan üretildi. Canlı sayılmaz." },
    status: { new: "Yeni", acknowledged: "İncelendi", false_positive: "Yanlış pozitif", closed: "Kapatıldı" },
    actions: { acknowledged: "İncelendi olarak işaretle", false_positive: "Yanlış pozitif", closed: "Kapat" },
    unverified: "Doğrulanmamış", unverifiedNote: "Bu dedektör gerçek ağda henüz doğrulanmadı: harekete geçmeden önce kontrol edin.",
    floodUnattributed: "Kaynağı doğrulanmamış flood adayı",
    floodUnattributedNote: "Görünen adresler bağımsız gönderici kanıtı değildir (NAT veya sahte adres); bu yüzden DoS ve DDoS ayrılmadı. Dedektör türü:",
    evidenceInsufficient: "Kanıt yetersiz",
    evidenceInsufficientNote: "Gözlem penceresi bozuk veya eksik: sayımlar kesin değildir ve alarm olmaması saldırı olmadığını kanıtlamaz.",
    floodState: { candidate: "Aday", quality: "Kanıt kalitesi", visible: "Görünür kaynak", verified: "Doğrulanmış sınıf",
      sufficient: "Yeterli", insufficient: "Yetersiz", unknown: "Bilinmiyor", notVerified: "Doğrulanmadı (bağımsız kaynak bilinmiyor)" },
    gate: { research_only: "Yalnız araştırma", shadow_ready: "Gölge", live_candidate: "Canlı aday", live_verified: "Canlı doğrulandı", blocked: "Engelli" },
    severity: { info: "Bilgi", low: "Düşük", medium: "Orta", high: "Yüksek", critical: "Kritik" },
    open: "Açık", total: "Toplam", lastAlert: "Son alarm", none: "—",
    empty: { live: "Canlı alarm üretilmedi. Alarm yalnız yetkili canlı yakalama bir dedektör kuralını karşıladığında görünür.",
      lab_live: "Laboratuvar alarmı yok. Alarmlar yalnız izinli laboratuvar oturumunda oluşur.",
      offline_replay: "Çevrimdışı kayıttan alarm yok." },
    firstSeen: "İlk görülme", lastSeen: "Son görülme", occurrences: "Tekrar", detector: "Dedektör", quality: "Veri kalitesi",
    evidence: "Kanıt", window: "Pencere parmak izi", samples: "Maskelenmiş başlık örnekleri", conditions: "Koşullar",
    incident: "Olayı aç", reason: "Gerekçe (isteğe bağlı)", conflict: "Alarm başka yerde değişti; liste yenilendi.",
    matrix: "Dedektör doğrulama kapıları", matrixNote: "Yalnız alarm üretebilir olarak işaretli dedektörler alarm üretir. Diğerleri gölgede gözlenir ve asla alarm üretmez.",
    alerting: "Alarm üretir", shadowOnly: "Yalnız gölge",
    shadow: "Gölge gözlemler (alarm değil)", shadowNote: "Alarm için doğrulanmamış kurallar veya veri kalitesi düşük pencereler. Asla olay oluşturmaz.",
    shadowEmpty: "Henüz gölge gözlem yok.", abstained: "Çekimser", shadowDecision: "Gölge",
    replay: "Çevrimdışı kaydı incele (yönetici)", replayNote: "Sabit ve özeti doğrulanmış bir kaydı aynı hattan geçirir. Sonuçlar \"Çevrimdışı kayıt\" olarak etiketlenir.",
    notDistributed: "Bu kayıtlar dağıtıma dahil değil: CIC-IDS2017 kesitleri bu pakette yok (yayıncı yeniden dağıtım şartı belirtmiyor), bu yüzden burada incelenemez.",
    replayResult: (c: string, s: number, a: number) => `${c}: ${s} sinyal, ${a} alarm. Canlı sayılmaz.`,
    notify: "Yeni canlı alarmlar için tarayıcı bildirimi", notifyDenied: "Tarayıcı bildirimleri engelledi.",
    capture: "Yakalama", pipeline: (p: number, s: number) => `${p.toLocaleString("tr")} paket · ${s} sinyal`,
    captureSource: sourceNames.tr,
    alertSource: sourceNames.tr,
    detectorGate: "Dedektör doğrulama kapısı",
    engines: "Suricata / Zeek canlı motorları", loadFailed: "Canlı IDS durumu yüklenemedi.",
  },
} as const;

const GATE_TONE: Record<Gate, "success" | "warning" | "danger" | "muted" | "primary"> = {
  research_only: "muted", shadow_ready: "warning", live_candidate: "primary", live_verified: "success", blocked: "danger",
};

function time(value: string | null, locale: Locale) {
  if (!value) return "—";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleString(locale === "tr" ? "tr-TR" : "en-GB");
}

const NOTIFY_EVENT = "agnobet:live-ids-notify";
function readNotify(): boolean {
  try { return window.localStorage.getItem(NOTIFY_KEY) === "1"; } catch { return false; }
}
function subscribeNotify(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(NOTIFY_EVENT, onChange);
  return () => { window.removeEventListener("storage", onChange); window.removeEventListener(NOTIFY_EVENT, onChange); };
}

export function LiveAlerts({ locale }: { locale: Locale }) {
  const t = L[locale];
  const { request, isAdmin } = useSession();
  const narrow = useNarrow();
  const { data: status, failed: statusFailed, stale, readAt } = useIdsStatus(request);
  // Until the user picks a source, the list follows the source that is being (or was last) captured.
  const [chosen, setSource] = useState<AlertSource | null>(null);
  const source: AlertSource = chosen ?? status?.liveCapture.pipeline?.source ?? "live";
  const [page, setPage] = useState<{ source: AlertSource; items: LiveAlert[] } | null>(null);
  const alerts = page?.source === source ? page.items : null;
  const [tick, setTick] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [replayNote, setReplayNote] = useState("");
  const notify = useSyncExternalStore(subscribeNotify, readNotify, () => false);
  const seenLive = useRef<Set<string> | null>(null);
  const [served, setServed] = useState<ClockStamp | undefined>(undefined);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      const [page, live] = await Promise.all([
        listAlerts(request, source, stop.signal),
        source === "live" ? null : listAlerts(request, "live", stop.signal),
      ]);
      if (stop.signal.aborted) return;
      if (page.ok) { setServed(page.data.timing); setPage({ source, items: page.data.items }); }
      const liveItems = source === "live" ? (page.ok ? page.data.items : null) : live?.ok ? live.data.items : null;
      if (liveItems) {
        const fresh = freshLiveAlerts(seenLive.current, liveItems);
        seenLive.current = new Set(liveItems.map((a) => a.id));
        if (fresh.length && readNotify() && typeof Notification !== "undefined" && Notification.permission === "granted") {
          for (const a of fresh.slice(0, 3)) new Notification(`AğNöbet · ${t.severity[a.severity]}`, { body: `${floodEvidence(a)?.sourcesUnverified ? t.floodUnattributed : alertName(a.attackType, locale)} · ${a.sourceEndpoint}`, tag: a.id });
        }
      }
      timer = setTimeout(() => void poll(), POLL_MS);
    }
    void poll();
    return () => { stop.abort(); clearTimeout(timer); };
  }, [request, source, tick, t, locale]);

  async function toggleNotify(on: boolean) {
    setError("");
    if (on && typeof Notification !== "undefined" && Notification.permission !== "granted") {
      const answer = await Notification.requestPermission();
      if (answer !== "granted") { setError(t.notifyDenied); return; }
    }
    if (on && typeof Notification === "undefined") { setError(t.notifyDenied); return; }
    try { window.localStorage.setItem(NOTIFY_KEY, on ? "1" : "0"); } catch { /* private mode */ }
    window.dispatchEvent(new Event(NOTIFY_EVENT));
  }

  async function transition(alert: LiveAlert, next: AlertStatus, reason: string) {
    setBusy(alert.id);
    setError("");
    const result = await setAlertStatus(request, alert.id, next, alert.version, reason);
    setBusy("");
    refreshIds();   // the counters follow the change
    if (result.ok) setPage((p) => p && { ...p, items: p.items.map((a) => (a.id === alert.id ? result.data : a)) });
    else {
      const code = apiFailureCode(result.failure);
      setError(code === "alert_changed" ? t.conflict : plainError(locale, code));
      setTick((n) => n + 1);
    }
  }

  async function replay(c: ReplayCase) {
    setBusy(`replay:${c}`);
    setError("");
    setReplayNote("");
    const result = await runIdsReplay(request, c);
    setBusy("");
    if (result.ok) {
      setReplayNote(t.replayResult(c, result.data.signals, result.data.alertIds.length));
      setSource("offline_replay");
      setTick((n) => n + 1);
      refreshIds();
    } else setError(plainError(locale, apiFailureCode(result.failure)));
  }

  const counts = status?.counts[source];
  return <>
  <DetectorHealth status={status} failed={statusFailed} stale={stale} readAt={readAt} locale={locale} />
  <section className="soc-panel card-surface min-w-0 space-y-4" id="alerts" data-testid="live-ids">
    <div className="soc-panel-heading flex-wrap">
      <h2>{t.title}</h2>
      <div role="tablist" className="flex flex-wrap gap-2">
        {(["live", "lab_live", "offline_replay"] as const).map((s) => <Button key={s} role="tab" aria-selected={source === s}
          variant={source === s ? "primary" : "secondary"} onClick={() => setSource(s)} data-testid={`ids-source-${s}`}>
          {t.sources[s]} <span className="font-mono">{status ? status.counts[s].open : "…"}</span>
        </Button>)}
      </div>
    </div>
    <p className="text-sm text-muted">{t.sourceNote[source]}</p>
    {/* Phone: the detector section just above already says it. */}
    {statusFailed && !narrow && <Notice tone="danger" testId="ids-status-error">{t.loadFailed}</Notice>}
    {error && <Notice tone="warning" testId="ids-error">{error}</Notice>}

    {status && counts && <div className="soc-metric-grid">
      <MetricCard label={t.open} value={String(counts.open)} note={t.sources[source]} testId="ids-open" />
      <MetricCard label={t.total} value={String(counts.total)} note={`${t.status.false_positive}: ${counts.byStatus.false_positive}`} testId="ids-total" />
      <MetricCard label={t.lastAlert} value={time(counts.lastAlertAt, locale)} note={t.sources[source]} text />
      <MetricCard label={t.capture} value={windowsState(locale, status.liveCapture.state)} text testId="ids-capture"
        note={status.liveCapture.pipeline ? <span data-testid="ids-capture-source" data-source={status.liveCapture.pipeline.source ?? "unknown"}>
          {status.liveCapture.pipeline.source ? `${t.captureSource[status.liveCapture.pipeline.source]} · ` : ""}
          {t.pipeline(status.liveCapture.pipeline.packets, status.liveCapture.pipeline.signals)}</span> : t.none} />
    </div>}

    <label className="flex items-center gap-2 text-sm">
      <input type="checkbox" checked={notify} onChange={(e) => void toggleNotify(e.target.checked)} data-testid="ids-notify" />
      {t.notify}
    </label>

    <div aria-live="polite" className="space-y-3" data-testid="ids-alert-list">
      {alerts !== null && alerts.length === 0 && <Notice live={false} testId="ids-empty">{t.empty[source]}</Notice>}
      {alerts?.map((a) => <AlertRow key={a.id} alert={a} locale={locale} busy={busy === a.id} onTransition={transition} served={served} />)}
    </div>

    {status && <GateMatrix status={status} locale={locale} />}
    {status && <ShadowList status={status} locale={locale} />}

    {/* Shown only when this package carries at least one replay capture: no dead buttons. */}
    {isAdmin && status && REPLAY_CASES.some((c) => status.replayAvailable[c]) && <div className="space-y-2 rounded-md border border-line p-3" data-testid="ids-replay">
      <h3 className="font-medium">{t.replay}</h3>
      <p className="text-sm text-muted">{t.replayNote}</p>
      <div className="flex flex-wrap gap-2">
        {REPLAY_CASES.map((c) => <Button key={c} loading={busy === `replay:${c}`} disabled={busy !== "" || status?.replayAvailable[c] === false}
          onClick={() => void replay(c)} data-testid={`ids-replay-${c}`} data-available={status ? String(status.replayAvailable[c]) : undefined}>{c}</Button>)}
      </div>
      {REPLAY_CASES.some((c) => !status.replayAvailable[c]) && <Notice tone="warning" testId="ids-replay-not-distributed">{t.notDistributed}</Notice>}
      {replayNote && <Notice testId="ids-replay-result">{replayNote}</Notice>}
    </div>}
  </section>
  </>;
}

/** Four separate facts of a flood alert: what fired, how good the window was, what was visible, what is verified. */
function FloodState({ alert: a, labels, insufficient, locale }: {
  alert: LiveAlert; locale: Locale; labels: Record<keyof (typeof L)["en"]["floodState"], string>; insufficient: boolean;
}) {
  const c = a.classification;
  const visible = c ? c.visibleSources : typeof a.metrics.visibleSources === "number" ? a.metrics.visibleSources : null;
  return <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm lg:grid-cols-4" data-testid="ids-alert-flood-state" data-schema={c?.schema ?? "legacy"}>
    <div><dt className="text-xs text-muted">{labels.candidate}</dt><dd className="font-mono text-xs"><span data-code={c?.candidate ?? a.attackType}>{alertName(c?.candidate ?? a.attackType, locale)}</span></dd></div>
    <div><dt className="text-xs text-muted">{labels.quality}</dt><dd data-testid="ids-alert-flood-quality">{insufficient ? labels.insufficient : labels.sufficient}</dd></div>
    <div><dt className="text-xs text-muted">{labels.visible}</dt><dd className="font-mono text-xs" data-testid="ids-alert-flood-visible">{visible ?? labels.unknown}</dd></div>
    <div><dt className="text-xs text-muted">{labels.verified}</dt><dd data-testid="ids-alert-flood-verified">{c?.verifiedClass && c.sourceAttribution === "verified" ? c.verifiedClass : labels.notVerified}</dd></div>
  </dl>;
}

/** DETECT-02A.2: stamps the moment a stamped (live or lab) alert's row is first attached to the page, on the
 * browser's own clocks. A row that is mounted again (source switch) keeps its first stamp. Written as data
 * attributes for the lab harness (scripts/lab_session/latency-export.cjs); nothing is displayed. */
function stampVisible(el: HTMLElement | null, alert: LiveAlert, served: ClockStamp | undefined) {
  if (!el || !alert.latency || el.dataset.visibleUtc) return;
  const s = firstVisibleStamp(alert.id, served);
  el.dataset.alertId = alert.id;
  el.dataset.visibleUtc = s.utc;
  el.dataset.visibleMonotonic = String(s.monotonic);
  el.dataset.visibleClock = s.clockDomain;
  el.dataset.visibleState = s.visibility.state;
  if (s.visibility.visibleSinceUtc) el.dataset.visibleSinceUtc = s.visibility.visibleSinceUtc;
  if (s.served) {
    el.dataset.servedUtc = s.served.utc;
    el.dataset.servedMonotonic = String(s.served.monotonic);
    el.dataset.servedClock = s.served.clockDomain;
  }
}

function quality(a: LiveAlert, locale: Locale) {
  const { status, flags } = a.dataQuality;
  const [ok, partial, unknown] = locale === "tr" ? ["Yeterli", "Eksik", "Bilinmiyor"] : ["Sufficient", "Incomplete", "Unknown"];
  if (status === "ok" && !flags.length) return ok;
  return `${status === "ok" || status === "degraded" ? partial : unknown}${flags.length ? `: ${qualityReasons(flags, locale)}` : ""}`;
}

function AlertRow({ alert: a, locale, busy, onTransition, served }: {
  alert: LiveAlert; locale: Locale; busy: boolean; onTransition: (a: LiveAlert, s: AlertStatus, reason: string) => void;
  served: ClockStamp | undefined;
}) {
  const t = L[locale];
  const [reason, setReason] = useState("");
  const next = NEXT_STATUSES[a.status];
  const flood = floodEvidence(a);
  return <article className="rounded-md border border-line p-3 space-y-2" data-testid="ids-alert" data-source={a.source} data-status={a.status}
    ref={(el) => stampVisible(el, a, served)}>
    <div className="flex flex-wrap items-center gap-2">
      {/* Where the alert came from is the first fact; only a physical live capture gets the live tone. */}
      <Chip tone={a.source === "live" ? "primary" : "muted"} testId="ids-alert-source" data={a.source}>{t.alertSource[a.source]}</Chip>
      <SeverityMarker severity={a.severity} labels={t.severity} testId="ids-alert-severity" />
      <Chip tone="muted" testId="ids-alert-category" data={a.category}>{categoryName(a.category, locale)}</Chip>
      <Chip tone={a.status === "new" ? "warning" : "muted"} testId="ids-alert-status" data={a.status}>{t.status[a.status]}</Chip>
      {!a.liveVerified && <span title={t.unverifiedNote}><Chip tone="muted" testId="ids-alert-unverified">{t.unverified}</Chip></span>}
      {flood?.evidenceInsufficient && <span title={t.evidenceInsufficientNote}><Chip tone="warning" testId="ids-alert-evidence-insufficient">{t.evidenceInsufficient}</Chip></span>}
    </div>
    {/* A flood rule cannot prove independent senders: show the honest class, keep the detector's type as evidence. */}
    <p className="font-medium">{flood?.sourcesUnverified ? t.floodUnattributed : alertName(a.attackType, locale)} <span className="font-mono text-xs text-muted">{a.rule}</span></p>
    {flood?.sourcesUnverified && <p className="text-xs text-muted" data-testid="ids-alert-flood-attribution">{t.floodUnattributedNote} <code className="wrap-anywhere">{a.attackType}</code></p>}
    {flood && <FloodState alert={a} labels={t.floodState} insufficient={flood.evidenceInsufficient} locale={locale} />}
    {a.replyObservation ? <ReplyFacts value={a.replyObservation} locale={locale} />
      : a.detector === "single_source_flood" && <p className="text-xs" data-testid="ids-alert-replies-missing">{replyLabels[locale].missing}</p>}
    <p className="text-sm">{locale === "tr" ? a.reason.tr : a.reason.en}</p>
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm lg:grid-cols-4">
      <div><dt className="text-xs text-muted">{t.detector}</dt><dd className="font-mono text-xs">{a.detector} v{a.detectorVersion}</dd></div>
      <div><dt className="text-xs text-muted">{t.firstSeen}</dt><dd>{time(a.firstSeen, locale)}</dd></div>
      <div><dt className="text-xs text-muted">{t.lastSeen}</dt><dd>{time(a.lastSeen, locale)}</dd></div>
      <div><dt className="text-xs text-muted">{t.occurrences}</dt><dd className="font-mono">{a.occurrences}</dd></div>
      {/* The gate describes the detector's validation, not this alert's source: it is never shown as a source badge. */}
      <div className="col-span-2"><dt className="text-xs text-muted">{t.detectorGate}</dt>
        <dd className="font-mono text-xs" data-testid="ids-alert-gate" data-value={a.gate}>{t.gate[a.gate]}</dd></div>
      <div className="col-span-2"><dt className="text-xs text-muted">src → dst</dt>
        <dd className="break-all font-mono text-xs">{endpointName(a.sourceEndpoint, locale)} → {a.destinationEndpoint ? endpointName(a.destinationEndpoint, locale) : "*"}{a.destinationPort !== null ? `:${a.destinationPort}` : ""}</dd></div>
      <div className="col-span-2"><dt className="text-xs text-muted">{t.quality}</dt>
        <dd className="font-mono text-xs" data-testid="ids-alert-quality" data-code={[a.dataQuality.status, ...a.dataQuality.flags].join(" ")}>{quality(a, locale)} · snaplen {a.dataQuality.snaplenBytes}</dd></div>
    </dl>
    <details className="text-sm">
      <summary className="cursor-pointer">{t.evidence}</summary>
      <p className="mt-2 text-xs text-muted">{t.conditions}</p>
      <ul className="font-mono text-xs">{a.conditions.map((c) => <li key={c.metric}>{c.metric} {c.observed} {c.operator} {c.threshold} {c.met ? "✓" : "✗"}</li>)}</ul>
      <p className="mt-2 text-xs text-muted">{t.window}</p>
      <code className="block break-all text-xs" data-testid="ids-alert-fingerprint">{a.evidence.windowSha256}</code>
      <p className="mt-2 text-xs text-muted">{t.samples}</p>
      <ul className="font-mono text-xs">{a.evidence.samples.map((s) => <li key={s.index} className="break-all">#{s.index} {s.protocol} {s.source}:{s.sourcePort ?? "-"} → {s.destination}:{s.destinationPort ?? "-"}{s.tcpFlags !== null ? ` flags=0x${s.tcpFlags.toString(16)}` : ""}</li>)}</ul>
    </details>
    <div className="flex flex-wrap items-center gap-2">
      {a.incidentId && <Link className="text-sm text-primary underline" href={`/incidents/${encodeURIComponent(a.incidentId)}`} data-testid="ids-alert-incident">{t.incident}</Link>}
      {next.length > 0 && <>
        <input className={`${CONTROL} max-w-xs`} maxLength={500} placeholder={t.reason} aria-label={t.reason} value={reason} onChange={(e) => setReason(e.target.value)} />
        {next.map((s) => <Button key={s} loading={busy} onClick={() => onTransition(a, s, reason)} data-testid={`ids-alert-${s}`}>{t.actions[s as keyof typeof t.actions]}</Button>)}
      </>}
    </div>
  </article>;
}

function GateMatrix({ status, locale }: { status: IdsStatus; locale: Locale }) {
  const t = L[locale];
  return <details className="text-sm" data-testid="ids-gates">
    <summary className="cursor-pointer font-medium">{t.matrix}</summary>
    <p className="mt-2 text-muted">{t.matrixNote}</p>
    <ul className="mt-2 space-y-2">
      {status.detectors.map((d) => <li key={d.id} className="rounded-md border border-line px-3 py-2" data-testid="ids-gate-row" data-gate={d.gate}>
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs">{d.id} v{d.version}</span>
          <Chip tone={GATE_TONE[d.gate]} data={d.gate}>{t.gate[d.gate]}</Chip>
          <Chip tone={d.liveAlert ? "primary" : "muted"}>{d.liveAlert ? t.alerting : t.shadowOnly}</Chip>
        </div>
        <p className="mt-1 text-xs text-muted">{d.acceptance.criteria}</p>
      </li>)}
    </ul>
    <p className="mt-2 text-xs">{t.engines}: <code>{status.engines.suricata}</code> / <code>{status.engines.zeek}</code></p>
  </details>;
}

function ShadowList({ status, locale }: { status: IdsStatus; locale: Locale }) {
  const t = L[locale];
  return <Fold title={t.shadow} aside={status.shadow.length} testId="ids-shadow">
    <p className="text-sm text-muted">{t.shadowNote}</p>
    {status.shadow.length === 0
      ? <p className="text-sm text-muted">{t.shadowEmpty}</p>
      : <ul className="space-y-1 text-sm">{status.shadow.slice(0, 20).map((s) => <li key={s.id} className="flex flex-wrap gap-2" data-testid="ids-shadow-row" data-decision={s.decision}>
        <Chip tone="muted">{s.decision === "abstained" ? t.abstained : t.shadowDecision}</Chip>
        <span className="font-mono text-xs">{s.detector} · {s.rule}</span>
        <span className="break-all font-mono text-xs text-muted">{endpointName(s.sourceEndpoint, locale)} → {s.destinationEndpoint ? endpointName(s.destinationEndpoint, locale) : "*"}</span>
        <span className="text-xs text-muted">{t.sources[s.source]} · ×{s.occurrences} · {time(s.lastSeen, locale)}</span>
      </li>)}</ul>}
  </Fold>;
}
