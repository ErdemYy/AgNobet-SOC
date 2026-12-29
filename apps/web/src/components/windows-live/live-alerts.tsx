"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { qualityReasons } from "./detector-health";
import { Fold, useCompact } from "@/components/ui/fold";
import { Button, CONTROL, Chip, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { alertName, categoryName } from "@/i18n/alert-names";
import { conditionName, conditionValue } from "@/i18n/condition-names";
import { liveDetectorName } from "@/i18n/detector-names";
import { plainAlert } from "@/i18n/alert-plain";
import { fill } from "@/i18n/command-center";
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
const SOURCES = ["live", "lab_live", "offline_replay"] as const;

const L = {
  en: {
    title: "Alerts", what: "What happened, and when?", traffic: "Which traffic?", saw: "Which rule marked it, on what evidence?", why: "Why is it suspicious?", now: "What should be checked?", times: "seen {n} times", otherRule: "Another rule", atLeast: "limit: at least {n}", atMost: "limit: at most {n}",
    importance: { info: "Information", low: "Low importance", medium: "Medium importance", high: "High importance", critical: "Very high importance" }, decision: "Your decision", list: "Alerts in this source", pick: "Choose an alert to see what happened.",
    quiet: "There is no open alert. This does not mean that the network has no problem; only what was measured can be reported.", waiting: "{n} waiting for your decision", more: "Technical details", sourceTabs: "Where the alerts come from", tools: "How alerts are made", port: "port", sources: sourceNames.en,
    sourceNote: { live: "Raised from the authorised live capture.", lab_live: "Raised from real packets inside the safe test. Not a real network; never counted as live.", offline_replay: "Recorded test of a fixed labelled capture. Never counted as live." },
    status: { new: "New", acknowledged: "Reviewed", false_positive: "False alert", closed: "Closed" },
    actions: { acknowledged: "Mark reviewed", false_positive: "False alert", closed: "Close" },
    unverified: "Unverified", unverifiedNote: "This check has not yet been verified on a real network: check before acting.",
    floodUnattributed: "Dense traffic (sources not verified)",
    floodUnattributedNote: "Visible addresses do not prove independent senders (NAT or spoofed addresses), so DoS and DDoS are not told apart. Check type:",
    evidenceInsufficient: "Insufficient evidence",
    evidenceInsufficientNote: "The observation window is degraded or incomplete: its counts are not conclusive and a missing alert is not proof of absence.",
    floodState: { candidate: "Candidate", quality: "Evidence quality", visible: "Visible sources", verified: "Verified class",
      sufficient: "Sufficient", insufficient: "Insufficient", unknown: "Unknown", notVerified: "Not verified (independent sources unknown)" },
    gate: { research_only: "Research only", shadow_ready: "Only noted", live_candidate: "Live candidate", live_verified: "Live verified", blocked: "Blocked" },
    severity: { info: "Info", low: "Low", medium: "Medium", high: "High", critical: "Critical" },
    open: "Open", total: "Total", lastAlert: "Last alert", none: "—",
    empty: { live: "No alert from the real network. An alert appears when traffic matches a rule while monitoring is on.",
      lab_live: "No alert from a safe test. These alerts appear only while a test runs.",
      offline_replay: "No alert from an offline recording." },
    noTarget: "No single target reported", detector: "Check", quality: "Data quality",
    ruleId: "Rule", header: "Header bytes read per packet", met: "met", notMet: "not met", evidence: "Evidence", window: "Window fingerprint", samples: "Masked header samples", conditions: "Conditions",
    incident: "Open incident", reason: "Reason (optional)", conflict: "The alert changed elsewhere; the list was refreshed.",
    matrix: "Which rule may raise an alert?", matrixNote: "Only checks marked as alerting can raise an alert. Everything else is only noted and never alerts.",
    alerting: "Raises alerts", shadowOnly: "Only watches",
    shadow: "Observations that are only noted (not alerts)", shadowNote: "Rules that are not validated for alerting, or windows with degraded data quality. They never create incidents.",
    shadowEmpty: "No noted observation yet.", abstained: "Abstained", shadowDecision: "Only noted",
    replay: "Analyse an offline recording (admin)", replayNote: "Replays a fixed, checksum-verified capture through the same pipeline. Results are labelled \"Recorded test\".",
    notDistributed: "Not distributed: the CIC-IDS2017 excerpts are not part of this package (the publisher states no redistribution terms), so these replays cannot run here.",
    replayResult: (c: string, s: number, a: number) => `${c}: ${s} signal(s), ${a} alert(s). Not counted as live.`,
    notify: "Show a browser notification for new alerts from the real network", notifyDenied: "The browser blocked notifications.",
    capture: "Capture", pipeline: (p: number, s: number) => `${p.toLocaleString("en")} packets · ${s} signal(s)`,
    captureSource: sourceNames.en,
    alertSource: sourceNames.en,
    detectorGate: "Acceptance state of the check",
    engines: "Suricata / Zeek live engines", loadFailed: "The alert status could not be read.",
  },
  tr: {
    title: "Uyarılar", what: "Ne oldu, ne zaman?", traffic: "Hangi trafik?", saw: "Hangi kural, hangi kanıtla işaretledi?", why: "Neden şüpheli?", now: "Ne kontrol edilmeli?", times: "{n} kez görüldü", otherRule: "Başka bir kural", atLeast: "sınır: en az {n}", atMost: "sınır: en çok {n}",
    importance: { info: "Bilgi", low: "Düşük önem", medium: "Orta önem", high: "Yüksek önem", critical: "Çok yüksek önem" }, decision: "Sizin kararınız", list: "Bu kaynaktaki uyarılar", pick: "Ne olduğunu görmek için bir uyarı seçin.",
    quiet: "Açık uyarı yok. Bu, ağda sorun olmadığı anlamına gelmez; yalnız ölçülen trafik bildirilebilir.", waiting: "{n} uyarı kararınızı bekliyor", more: "Teknik ayrıntılar", sourceTabs: "Uyarıların kaynağı", tools: "Uyarılar nasıl oluşuyor?", port: "port", sources: sourceNames.tr,
    sourceNote: { live: "Yetkili canlı izlemeden üretildi.", lab_live: "Güvenli denemedeki gerçek paketlerden üretildi. Gerçek ağ değildir; canlı sayılmaz.", offline_replay: "Sabit, etiketli bir kayıttan üretildi. Canlı sayılmaz." },
    status: { new: "Yeni", acknowledged: "İncelendi", false_positive: "Yanlış uyarı", closed: "Kapatıldı" },
    actions: { acknowledged: "İncelendi olarak işaretle", false_positive: "Yanlış uyarı", closed: "Kapat" },
    unverified: "Doğrulanmamış", unverifiedNote: "Bu kontrol gerçek ağda henüz doğrulanmadı: harekete geçmeden önce kontrol edin.",
    floodUnattributed: "Yoğun trafik (kaynağı doğrulanmadı)",
    floodUnattributedNote: "Görünen adresler bağımsız gönderici kanıtı değildir (NAT veya sahte adres); bu yüzden DoS ve DDoS ayrılmadı. Kontrol türü:",
    evidenceInsufficient: "Kanıt yetersiz",
    evidenceInsufficientNote: "Gözlem penceresi bozuk veya eksik: sayımlar kesin değildir ve uyarı olmaması saldırı olmadığını kanıtlamaz.",
    floodState: { candidate: "Aday", quality: "Kanıt kalitesi", visible: "Görünür kaynak", verified: "Doğrulanmış sınıf",
      sufficient: "Yeterli", insufficient: "Yetersiz", unknown: "Bilinmiyor", notVerified: "Doğrulanmadı (bağımsız kaynak bilinmiyor)" },
    gate: { research_only: "Yalnız araştırma", shadow_ready: "Yalnız not", live_candidate: "Canlı aday", live_verified: "Canlı doğrulandı", blocked: "Engelli" },
    severity: { info: "Bilgi", low: "Düşük", medium: "Orta", high: "Yüksek", critical: "Kritik" },
    open: "Açık", total: "Toplam", lastAlert: "Son uyarı", none: "—",
    empty: { live: "Gerçek ağdan uyarı yok. Uyarı, izleme açıkken trafik bir kuralla eşleşirse oluşur.",
      lab_live: "Güvenli denemeden uyarı yok. Bu uyarılar yalnız deneme sürerken oluşur.",
      offline_replay: "Kayıttan denemeden uyarı yok." },
    noTarget: "Tek bir hedef bildirilmedi", detector: "Kontrol", quality: "Veri kalitesi",
    ruleId: "Kural", header: "Paket başına okunan başlık", met: "karşılandı", notMet: "karşılanmadı", evidence: "Kanıt", window: "Pencere parmak izi", samples: "Maskelenmiş başlık örnekleri", conditions: "Koşullar",
    incident: "Olayı aç", reason: "Gerekçe (isteğe bağlı)", conflict: "Uyarı başka yerde değişti; liste yenilendi.",
    matrix: "Hangi kural uyarı verebilir?", matrixNote: "Yalnız burada “uyarı verir” yazan kurallar uyarı oluşturur. Diğerleri trafiği izler, uyarı vermez.",
    alerting: "Uyarı verir", shadowOnly: "Yalnız gözler",
    shadow: "Yalnız not edilen gözlemler (uyarı değil)", shadowNote: "Uyarı vermesi onaylanmamış kurallar veya ölçümü eksik kalan süreler. Olay kaydı açmaz.",
    shadowEmpty: "Henüz böyle bir gözlem yok.", abstained: "Çekimser", shadowDecision: "Yalnız not",
    replay: "Çevrimdışı kaydı incele (yönetici)", replayNote: "Sabit ve özeti doğrulanmış bir kaydı aynı hattan geçirir. Sonuçlar \"Kayıttan deneme\" olarak etiketlenir.",
    notDistributed: "Bu kayıtlar dağıtıma dahil değil: CIC-IDS2017 kesitleri bu pakette yok (yayıncı yeniden dağıtım şartı belirtmiyor), bu yüzden burada incelenemez.",
    replayResult: (c: string, s: number, a: number) => `${c}: ${s} sinyal, ${a} uyarı. Canlı sayılmaz.`,
    notify: "Gerçek ağdan yeni uyarı gelince tarayıcı bildirimi göster", notifyDenied: "Tarayıcı bildirimleri engelledi.",
    capture: "İzleme", pipeline: (p: number, s: number) => `${p.toLocaleString("tr")} paket · ${s} sinyal`,
    captureSource: sourceNames.tr,
    alertSource: sourceNames.tr,
    detectorGate: "Kontrolün kabul durumu",
    engines: "Suricata / Zeek canlı motorları", loadFailed: "Uyarı durumu okunamadı.",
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

const SEVERITIES = ["info", "low", "medium", "high", "critical"] as const;

const clock = (value: string, locale: Locale) => new Date(value).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });

const NOTIFY_EVENT = "agnobet:live-ids-notify";
function readNotify(): boolean {
  try { return window.localStorage.getItem(NOTIFY_KEY) === "1"; } catch { return false; }
}
function subscribeNotify(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(NOTIFY_EVENT, onChange);
  return () => { window.removeEventListener("storage", onChange); window.removeEventListener(NOTIFY_EVENT, onChange); };
}

/** The name shown for an alert. A flood rule cannot prove independent senders: the honest class, not the rule's own type. */
const nameOf = (a: LiveAlert, locale: Locale) => floodEvidence(a)?.sourcesUnverified ? L[locale].floodUnattributed : alertName(a.attackType, locale);

/**
 * Browser notifications for new alerts from the real network. It reads the list only when the shared status reports a
 * change, so a page that merely waits costs no further request.
 */
export function AlertNotifier({ locale }: { locale: Locale }) {
  const { request } = useSession();
  const { data } = useIdsStatus(request);
  const on = useSyncExternalStore(subscribeNotify, readNotify, () => false);
  const total = data?.counts.live.total ?? null;
  const seen = useRef<Set<string> | null>(null);
  useEffect(() => {
    if (!on || total === null) return;
    const ctrl = new AbortController();
    void listAlerts(request, "live", ctrl.signal).then((page) => {
      if (ctrl.signal.aborted || !page.ok) return;
      const fresh = freshLiveAlerts(seen.current, page.data.items);
      seen.current = new Set(page.data.items.map((a) => a.id));
      if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
      for (const a of fresh.slice(0, 3)) new Notification(`AğNöbet · ${L[locale].severity[a.severity]}`, { body: `${nameOf(a, locale)} · ${a.sourceEndpoint}`, tag: a.id });
    });
    return () => ctrl.abort();
  }, [request, on, total, locale]);
  return null;
}

/** Alerts of the Windows engine: a list and, next to it (below the row on narrow windows), what the chosen one means. */
export function LiveAlerts({ locale }: { locale: Locale }) {
  const t = L[locale];
  const { request, isAdmin } = useSession();
  const compact = useCompact();
  const { data: status, failed: statusFailed } = useIdsStatus(request);
  // Until the user picks a source, the list follows the source that is being (or was last) captured, then the one with alerts waiting.
  const [picked, setSource] = useState<AlertSource | null>(null);
  const source: AlertSource = picked ?? status?.liveCapture.pipeline?.source ?? SOURCES.find(s => (status?.counts[s].open ?? 0) > 0) ?? "live";
  const [page, setPage] = useState<{ source: AlertSource; items: LiveAlert[] } | null>(null);
  const alerts = page?.source === source ? page.items : null;
  const [chosen, setChosen] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [replayNote, setReplayNote] = useState("");
  const notify = useSyncExternalStore(subscribeNotify, readNotify, () => false);
  const [served, setServed] = useState<ClockStamp | undefined>(undefined);

  useEffect(() => {
    // A shared link names one alert (`?alert=`); it is read once after hydration.
    const wanted = new URLSearchParams(window.location.search).get("alert");
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (wanted) setChosen(wanted);
  }, []);
  function choose(id: string | null) {
    setChosen(id);
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("alert", id); else url.searchParams.delete("alert");
    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}${url.hash}`);
  }

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      if (!document.hidden) {
        const next = await listAlerts(request, source, stop.signal);
        if (stop.signal.aborted) return;
        if (next.ok) { setServed(next.data.timing); setPage({ source, items: next.data.items }); }
      }
      timer = setTimeout(() => void poll(), POLL_MS);
    }
    void poll();
    return () => { stop.abort(); clearTimeout(timer); };
  }, [request, source, tick]);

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
  const open = status ? SOURCES.reduce((n, s) => n + (s === "offline_replay" ? 0 : status.counts[s].open), 0) : null;
  // Wide windows always show one alert; narrow ones open what the user touches.
  const shown = alerts?.find((a) => a.id === chosen) ?? (compact ? undefined : alerts?.find((a) => a.status === "new") ?? alerts?.[0]);
  const detail = (a: LiveAlert) => <AlertDetail key={a.id} alert={a} locale={locale} busy={busy === a.id} onTransition={transition} />;

  return <div className="ak-threats" id="alerts" data-testid="live-ids">
    <AlertNotifier locale={locale} />
    {statusFailed && <Notice tone="danger" testId="ids-status-error">{t.loadFailed}</Notice>}
    {!statusFailed && open !== null && <p className="ak-threat-state" data-open={open > 0 || undefined} data-testid="threat-state"><span className="ak-status-dot" aria-hidden />
      {open > 0 ? fill(t.waiting, { n: open }) : t.quiet}</p>}
    <div role="tablist" className="ak-segment" aria-label={t.sourceTabs}>
      {SOURCES.map((s) => <button key={s} type="button" role="tab" aria-selected={source === s} onClick={() => { setSource(s); choose(null); }} data-testid={`ids-source-${s}`}>
        {t.sources[s]} <small>{status ? status.counts[s].open : "…"}</small></button>)}
    </div>
    <p className="ak-fine">{t.sourceNote[source]}</p>
    {error && <Notice tone="warning" testId="ids-error">{error}</Notice>}

    <div className="ak-master" data-empty={alerts?.length === 0 || undefined}>
      <div aria-live="polite" data-testid="ids-alert-list">
        {alerts !== null && alerts.length === 0 && <p className="ak-empty" data-testid="ids-empty">{t.empty[source]}</p>}
        {!!alerts?.length && <ul className="ak-alerts" aria-label={t.list}>{alerts.map((a) => {
          const active = shown?.id === a.id;
          return <li key={a.id} data-testid="ids-alert" data-source={a.source} data-status={a.status} ref={(el) => stampVisible(el, a, served)}>
            <button type="button" className="ak-alert-row" aria-expanded={compact ? active : undefined} aria-current={!compact && active ? "true" : undefined}
              onClick={() => choose(compact && active ? null : a.id)}>
              <span className="cc-sev" data-severity={a.severity} aria-hidden />
              <span className="ak-alert-text"><strong>{nameOf(a, locale)}</strong><span>{plainAlert(a.attackType, locale).happened}</span></span>
              <span className="ak-alert-meta"><time dateTime={a.lastSeen}>{clock(a.lastSeen, locale)}</time>
                <span data-testid="ids-alert-severity" data-value={a.severity}>{t.severity[a.severity]}</span>
                <span data-testid="ids-alert-status" data-value={a.status}>{t.status[a.status]}</span></span>
            </button>
            {compact && active && detail(a)}
          </li>; })}</ul>}
      </div>
      {!compact && !!alerts?.length && <aside className="ak-side" aria-live="polite">{shown ? detail(shown) : <p className="ak-empty">{t.pick}</p>}</aside>}
    </div>

    <section className="ak-block" aria-labelledby="ids-tools"><h2 id="ids-tools">{t.tools}</h2>
      {status && counts && <dl className="lns-kpis" data-testid="ids-counts">
        <div className="lns-kpi"><dt>{t.open}</dt><dd data-testid="ids-open">{counts.open}</dd><dd className="lns-kpi-note">{t.sources[source]}</dd></div>
        <div className="lns-kpi"><dt>{t.total}</dt><dd data-testid="ids-total">{counts.total}</dd><dd className="lns-kpi-note">{t.status.false_positive}: {counts.byStatus.false_positive}</dd></div>
        <div className="lns-kpi"><dt>{t.lastAlert}</dt><dd data-text>{time(counts.lastAlertAt, locale)}</dd><dd className="lns-kpi-note">{t.sources[source]}</dd></div>
        <div className="lns-kpi"><dt>{t.capture}</dt><dd data-text data-testid="ids-capture">{windowsState(locale, status.liveCapture.state)}</dd><dd className="lns-kpi-note">
          {status.liveCapture.pipeline ? <span data-testid="ids-capture-source" data-source={status.liveCapture.pipeline.source ?? "unknown"}>
            {status.liveCapture.pipeline.source ? `${t.captureSource[status.liveCapture.pipeline.source]} · ` : ""}
            {t.pipeline(status.liveCapture.pipeline.packets, status.liveCapture.pipeline.signals)}</span> : t.none}</dd></div>
      </dl>}
      <label className="ak-check"><input type="checkbox" checked={notify} onChange={(e) => void toggleNotify(e.target.checked)} data-testid="ids-notify" /><span>{t.notify}</span></label>
      {status && <GateMatrix status={status} locale={locale} />}
      {status && <ShadowList status={status} locale={locale} />}

      {/* Shown only when this package carries at least one replay capture: no dead buttons. */}
      {isAdmin && status && REPLAY_CASES.some((c) => status.replayAvailable[c]) && <Fold title={t.replay} testId="ids-replay">
        <p className="ak-fine">{t.replayNote}</p>
        <div className="flex flex-wrap gap-2">
          {REPLAY_CASES.map((c) => <Button key={c} loading={busy === `replay:${c}`} disabled={busy !== "" || status?.replayAvailable[c] === false}
            onClick={() => void replay(c)} data-testid={`ids-replay-${c}`} data-available={status ? String(status.replayAvailable[c]) : undefined}>{c}</Button>)}
        </div>
        {REPLAY_CASES.some((c) => !status.replayAvailable[c]) && <Notice tone="warning" testId="ids-replay-not-distributed">{t.notDistributed}</Notice>}
        {replayNote && <Notice testId="ids-replay-result">{replayNote}</Notice>}
      </Fold>}
    </section>
  </div>;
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

/** First what it means, then what the rule measured, then the user's own decision. Codes stay in the technical part. */
function AlertDetail({ alert: a, locale, busy, onTransition }: {
  alert: LiveAlert; locale: Locale; busy: boolean; onTransition: (a: LiveAlert, s: AlertStatus, reason: string) => void;
}) {
  const t = L[locale], plain = plainAlert(a.attackType, locale);
  const [reason, setReason] = useState("");
  const next = NEXT_STATUSES[a.status];
  const flood = floodEvidence(a);
  const from = endpointName(a.sourceEndpoint, locale), to = a.destinationEndpoint ? endpointName(a.destinationEndpoint, locale) : null;
  const level = SEVERITIES.indexOf(a.severity), judged = a.conditions.filter(c => conditionName(c.metric, locale));
  return <article className="ak-detail" data-testid="ids-alert-detail" data-severity={a.severity}>
    <header><h2>{nameOf(a, locale)}</h2>
      <p className="ak-badges"><span className="ak-badge" data-severity={a.severity}><span className="ak-bars" aria-hidden>{SEVERITIES.map((s, i) => <i key={s} data-on={i <= level || undefined} style={{ height: 4 + i * 2.5 }} />)}</span>{t.importance[a.severity]}</span>
        <span className="ak-badge" data-testid="ids-alert-source" data-value={a.source}>{t.alertSource[a.source]}</span><span className="ak-badge" data-testid="ids-alert-category" data-value={a.category}>{categoryName(a.category, locale)}</span>
        {!a.liveVerified && <span className="ak-badge" data-testid="ids-alert-unverified" title={t.unverifiedNote}>{t.unverified}</span>}</p>
      {flood?.evidenceInsufficient && <p className="ak-attention" data-tone="warning" data-testid="ids-alert-evidence-insufficient"><Icon name="alert" size={18} /><span>{t.evidenceInsufficient}. {t.evidenceInsufficientNote}</span></p>}</header>

    <ol className="ak-story">
      <li data-step="what"><h3>{t.what}</h3><p>{plain.happened}</p><p className="ak-fine">{time(a.firstSeen, locale)}{a.lastSeen !== a.firstSeen && ` – ${time(a.lastSeen, locale)}`}{a.occurrences > 1 && ` · ${fill(t.times, { n: a.occurrences.toLocaleString(locale) })}`}</p></li>
      <li><h3>{t.traffic}</h3><div className="ak-ends"><span>{from}</span><Icon name="chevron" size={18} /><span>{to ?? t.noTarget}{a.destinationPort !== null ? ` · ${t.port} ${a.destinationPort}` : ""}</span></div></li>
      <li><h3>{t.saw}</h3><p>{liveDetectorName(a.detector, locale) ?? t.otherRule}</p><p className="ak-fine">{locale === "tr" ? a.reason.tr : a.reason.en}</p>
        {judged.length > 0 && <ul className="ak-met" data-testid="ids-alert-measured">{judged.map(c => <li key={c.metric}><span>{conditionName(c.metric, locale)}</span><span><b>{conditionValue(c.metric, c.observed, locale)}</b> · {fill(c.operator.startsWith("<") ? t.atMost : t.atLeast, { n: conditionValue(c.metric, c.threshold, locale) })}</span></li>)}</ul>}
        <p className="ak-fine">{t.quality}: <span data-testid="ids-alert-quality" data-code={[a.dataQuality.status, ...a.dataQuality.flags].join(" ")}>{quality(a, locale)}</span></p></li>
      <li><h3>{t.why}</h3><p>{plain.why}</p></li>
      <li data-step="now"><h3>{t.now}</h3><p>{plain.now}</p></li>
    </ol>
    {a.replyObservation ? <ReplyFacts value={a.replyObservation} locale={locale} />
      : a.detector === "single_source_flood" && <p className="ak-fine" data-testid="ids-alert-replies-missing">{replyLabels[locale].missing}</p>}

    {(next.length > 0 || a.incidentId) && <section className="ak-decision" aria-label={t.decision}><h3>{t.decision}</h3>
      {next.length > 0 && <>
        <input className={CONTROL} maxLength={500} placeholder={t.reason} aria-label={t.reason} value={reason} onChange={(e) => setReason(e.target.value)} />
        <div>{next.map((s) => <Button key={s} loading={busy} onClick={() => onTransition(a, s, reason)} data-testid={`ids-alert-${s}`}>{t.actions[s as keyof typeof t.actions]}</Button>)}</div></>}
      {a.incidentId && <Link className="cc-link" href={`/incidents/${encodeURIComponent(a.incidentId)}`} data-testid="ids-alert-incident">{t.incident}</Link>}
    </section>}

    <Fold title={t.more} testId="ids-alert-technical">
      {flood?.sourcesUnverified && <p className="ak-fine" data-testid="ids-alert-flood-attribution">{t.floodUnattributedNote} <span data-code={a.attackType}>{alertName(a.attackType, locale)}</span></p>}
      {flood && <FloodState alert={a} labels={t.floodState} insufficient={flood.evidenceInsufficient} locale={locale} />}
      <dl className="ak-facts">
        <div><dt>{t.detector}</dt><dd className="font-mono">{a.detector} {a.detectorVersion}</dd></div>
        <div><dt>{t.ruleId}</dt><dd className="font-mono">{a.rule}</dd></div>
        {/* The gate describes the detector's validation, not this alert's source. */}
        <div><dt>{t.detectorGate}</dt><dd data-testid="ids-alert-gate" data-value={a.gate}>{t.gate[a.gate]}</dd></div>
        <div><dt>{t.header}</dt><dd>{a.dataQuality.snaplenBytes} B</dd></div>
      </dl>
      <h4>{t.conditions}</h4>
      <ul className="ak-code">{a.conditions.map((c) => <li key={c.metric}>{c.metric} {c.observed} {c.operator} {c.threshold} <span aria-hidden>{c.met ? "✓" : "✗"}</span><span className="sr-only">{c.met ? t.met : t.notMet}</span></li>)}</ul>
      <h4>{t.samples}</h4>
      <ul className="ak-code">{a.evidence.samples.map((s) => <li key={s.index}>#{s.index} {s.protocol} {s.source}:{s.sourcePort ?? "-"} → {s.destination}:{s.destinationPort ?? "-"}{s.tcpFlags !== null ? ` flags=0x${s.tcpFlags.toString(16)}` : ""}</li>)}</ul>
      <h4>{t.window}</h4>
      <code className="ak-code" data-testid="ids-alert-fingerprint">{a.evidence.windowSha256}</code>
    </Fold>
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
