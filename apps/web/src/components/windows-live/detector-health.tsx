"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { DETECTOR_NAMES } from "@/components/live-network/attack-lab";
import { Chip } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { sourceNames } from "@/i18n/source-names";
import { capacityShare } from "@/lib/capacity";
import { CAPTURING as ACTIVE, useIdsStatus } from "@/lib/ids-feed";
import { codeText } from "@/lib/code-text";
import { detectorState, trackedRecords, type DetectorHealth as Row, type DetectorState, type IdsStatus } from "@/lib/live-ids";

const TONE: Record<DetectorState, "success" | "warning" | "danger" | "muted" | "primary"> =
  { ok: "success", warming: "primary", waiting: "muted", first: "primary", limited: "warning", loss: "danger" };

const L = {
  tr: {
    title: "Dedektör sağlığı", details: "Ayrıntılar", unmeasured: "Ölçülmüyor", none: "—", noDetail: "Bu sürüm nedeni bildirmiyor.",
    cols: { detector: "Dedektör", state: "Durum", quality: "Güvenilir pencere", capacity: "Tutulan kayıt", loss: "Kapasite kaybı", abstained: "Çekimser", last: "Son geçerli ölçüm" },
    states: { ok: "Çalışıyor", warming: "Isınıyor", waiting: "İlgili trafik bekleniyor", first: "İlk pencere bekleniyor", limited: "Kanıt yetersiz", loss: "Kapasite kaybı" },
    ended: { ok: "Kayıp yok", warming: "Isınma bitmedi", waiting: "İlgili trafik yok", first: "Pencere tamamlanmadı", limited: "Kanıt yetersiz", loss: "Kapasite kaybı" },
    warming: (seen: number, all: number) => `İlk ${all} saniyede konuşma geçmişi toplanır; bu sürede UDP/ICMP kararı verilmez. ${seen}/${all} sn gözlendi.`,
    warmed: (all: number) => `${all} saniyelik geçmiş toplandı; ilk tam pencere bekleniyor.`,
    loss: "Trafiğin bir kısmı değerlendirilemedi. Alarm olmaması tehdit olmadığını göstermez.",
    lossShared: "Ortak havuz doldu.", lossOwn: "Bu dedektörün kendi sınırı doldu; ortak havuz boş görünse de bu olabilir.",
    ownTable: "Ayrı tablo", capacityKind: "Kayıt yeri", inPool: "Ortak havuz ve dedektörün kendi sınırları", inOwn: "Dedektörün kendi tablosu. Ortak havuzdan ayrıdır.", ownUnknown: "Dedektörün kendi tablosu. Doluluğu bu sürümde bildirilmiyor.", ownUnreadable: "Dedektörün kendi tablosu. Doluluğu okunamadı.",
    updated: "Güncellendi", stale: "Veri bayat",
    ownShort: "kendi tablosu", ownFull: "Kendi tablosu dolu: yeni bağlantı en eski kaydın yerini alır. Değerlendirme kaybı henüz ölçülmedi.",
    held: (n: string) => `${n} kayıt tutuluyor, ama henüz tamamlanan pencere yok. Bu yüzden geçerli bir değerlendirme de yok.`,
    evaluation: "Değerlendirme", evalNone: "Henüz tamamlanan pencere yok", evalPoor: "Tamamlanan pencerelerin hiçbiri güvenilir değil", evalAt: (at: string) => `Son geçerli değerlendirme: ${at}`,
    limited: "Son pencere güvenilir değil.",
    sources: sourceNames.tr, off: "İzleme kapalı", unknownShort: "Bilinmiyor",
    lastSession: "Son oturumun kaydı", running: "İzleme sürüyor", budget: "Ortak havuz",
    idle: "Dedektörler yalnız izleme sürerken ölçülür.", unknown: "Dedektör durumu alınamadı. Değerler sıfır değil, bilinmiyor.",
    unsupported: "Bu sürüm dedektörleri ayrı ayrı bildirmiyor.", loading: "Yükleniyor",
    note: "Sayaçlar yalnız ne kadar veri işlendiğini gösterir; tespit doğruluğunu ölçmez.",
    otherReason: "Diğer neden", reasons: "Düşük kalite nedenleri", losses: "Kayıp türleri", limits: "Ayrıntı sınırları (kararı etkilemez)", lastWindow: "Son pencere", id: "Kimlik", windows: "pencere",
    summary: (n: number) => `${n} dedektör`, see: "Dedektör sağlığını aç",
    reason: {
      capacity_exceeded: "Kapasite doldu", conversation_table_full: "Konuşma tablosu doldu", timestamp_regression: "Zaman damgası geriye gitti",
      incomplete_transport_headers: "Eksik paket başlığı", conversation_history_warmup: "Isınma süresi", dns_names_truncated: "DNS adları kesik",
      incomplete_udp_headers: "Eksik UDP başlığı", reply_evidence_incomplete: "Yanıt kanıtı eksik", conversation_memory_incomplete: "Konuşma geçmişi eksik",
      state_budget: "Ortak havuz", connection_history: "Bağlantı geçmişi tablosu", conversation_table: "Konuşma tablosu", payload_memory: "Oturum açma belleği", ftp_reply_memory: "FTP yanıt belleği", source_detail: "Kaynak ayrıntısı",
    } as Record<string, string>,
  },
  en: {
    title: "Detector health", details: "Details", unmeasured: "Not measured", none: "—", noDetail: "This version does not report the reason.",
    cols: { detector: "Detector", state: "State", quality: "Reliable windows", capacity: "Records held", loss: "Capacity loss", abstained: "Abstained", last: "Last valid measurement" },
    states: { ok: "Running", warming: "Warming up", waiting: "Waiting for relevant traffic", first: "Waiting for the first window", limited: "Insufficient evidence", loss: "Capacity loss" },
    ended: { ok: "No loss", warming: "Warm-up not finished", waiting: "No relevant traffic", first: "No window completed", limited: "Insufficient evidence", loss: "Capacity loss" },
    warming: (seen: number, all: number) => `Conversation history is collected for the first ${all} seconds; no UDP/ICMP decision is made in that time. ${seen}/${all} s observed.`,
    warmed: (all: number) => `${all} seconds of history collected; waiting for the first full window.`,
    loss: "Part of the traffic could not be judged. No alert does not mean no threat.",
    lossShared: "The shared pool was full.", lossOwn: "This detector's own limit was reached; that can happen while the shared pool looks empty.",
    ownTable: "Own table", capacityKind: "Where records are kept", inPool: "Shared pool and the detector's own limits", inOwn: "The detector's own table, separate from the shared pool.", ownUnknown: "The detector's own table. This version does not report how full it is.", ownUnreadable: "The detector's own table. Its occupancy could not be read.",
    updated: "Updated", stale: "Data out of date",
    ownShort: "own table", ownFull: "Its own table is full: a new connection replaces the oldest record. No loss of evaluation has been measured yet.",
    held: (n: string) => `${n} records are held, but no window has been completed. There is no valid evaluation yet.`,
    evaluation: "Evaluation", evalNone: "No window completed yet", evalPoor: "None of the completed windows is reliable", evalAt: (at: string) => `Last valid evaluation: ${at}`,
    limited: "The last window is not reliable.",
    sources: sourceNames.en, off: "Monitoring off", unknownShort: "Unknown",
    lastSession: "Record of the last session", running: "Monitoring running", budget: "Shared pool",
    idle: "Detectors are measured only while monitoring runs.", unknown: "Detector status could not be read. The values are unknown, not zero.",
    unsupported: "This version does not report detectors separately.", loading: "Loading",
    note: "The counters only show how much data was processed; they do not measure detection accuracy.",
    otherReason: "Another reason", reasons: "Reasons for low quality", losses: "Kinds of loss", limits: "Detail limits (no effect on decisions)", lastWindow: "Last window", id: "Identifier", windows: "windows",
    summary: (n: number) => `${n} detectors`, see: "Open detector health",
    reason: {
      capacity_exceeded: "Capacity exceeded", conversation_table_full: "Conversation table full", timestamp_regression: "Timestamp went backwards",
      incomplete_transport_headers: "Incomplete packet headers", conversation_history_warmup: "Warm-up time", dns_names_truncated: "DNS names cut",
      incomplete_udp_headers: "Incomplete UDP headers", reply_evidence_incomplete: "Reply evidence incomplete", conversation_memory_incomplete: "Conversation history incomplete",
      state_budget: "Shared pool", connection_history: "Connection history table", conversation_table: "Conversation table", payload_memory: "Sign-in memory", ftp_reply_memory: "FTP reply memory", source_detail: "Source detail",
    } as Record<string, string>,
  },
};
type Labels = (typeof L)["tr"];

/** Why a window's data is incomplete, in words. The codes stay in the API and in data attributes. */
export const qualityReasons = (flags: readonly string[], locale: Locale) =>
  [...new Set(flags.map((f) => codeText(L[locale].reason, f, L[locale].otherReason)))].join(", ");

const clock = (iso: string | null | undefined, locale: Locale) =>
  iso ? new Date(iso).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : null;

function explain(d: Row, state: DetectorState, running: boolean, t: Labels, locale: Locale): string | null {
  if (state === "loss") {
    // The engine names what overflowed; without a name nothing is claimed.
    const kinds = Object.keys(d.losses);
    return [kinds.includes("state_budget") && t.lossShared, kinds.some((k) => k !== "state_budget") && t.lossOwn, t.loss].filter(Boolean).join(" ");
  }
  if (state === "limited") return t.limited;
  if (state === "first") { const held = trackedRecords(d); return held ? t.held(held.toLocaleString(locale)) : null; }
  if (d.ownTable && d.ownTable.items >= d.ownTable.limit) return t.ownFull;
  if (state !== "warming" || !d.warmup) return null;
  const { observedSeconds: seen, requiredSeconds: all } = d.warmup;
  return seen < all || !running ? t.warming(Math.floor(seen), all) : t.warmed(all);
}

function Tally({ label, rows, unit, t, locale }: { label: string; rows: Record<string, number>; unit?: string; t: Labels; locale: Locale }) {
  const list = Object.entries(rows);
  return list.length === 0 ? null : <div><dt>{label}</dt>
    <dd>{list.map(([k, n]) => `${codeText(t.reason, k, t.otherReason)}: ${n.toLocaleString(locale)}${unit ? ` ${unit}` : ""}`).join(" · ")}</dd></div>;
}

function DetectorRow({ d, running, t, locale }: { d: Row; running: boolean; t: Labels; locale: Locale }) {
  const state = detectorState(d);
  const text = explain(d, state, running, t, locale);
  const n = (v: number) => v.toLocaleString(locale);
  const own = d.ownTable;
  const percent = own ? capacityShare(own.items, own.limit, locale) ?? t.unmeasured : "";
  // A table the API does not report is not measured; one it reports in a damaged form is unknown. Neither is a zero.
  const missing = d.ownTableUnreadable ? t.unknownShort : t.unmeasured;
  const evaluation = d.windows === 0 ? t.evalNone : d.lastReliableWindowAt ? t.evalAt(clock(d.lastReliableWindowAt, locale)!)
    : d.lastReliableWindowAt === null ? t.evalPoor : t.unmeasured;
  const cells: [string, string, ReactNode][] = [
    ["quality", t.cols.quality, d.windows === 0 ? t.none : `${n(d.windows - d.degradedWindows)}/${n(d.windows)}`],
    ["capacity", t.cols.capacity, own ? <>{n(own.items)} / {n(own.limit)}<small>{t.ownShort} · {percent}</small></> : d.stateItems === null ? <>{missing}<small>{t.ownTable}</small></> : n(d.stateItems)],
    ["loss", t.cols.loss, n(d.capacityEvents)],
    ["abstained", t.cols.abstained, n(d.abstained)],
    ["last", t.cols.last, d.lastReliableWindowAt === undefined ? t.unmeasured : clock(d.lastReliableWindowAt, locale) ?? t.none],
  ];
  return <li><details className="dh-row" data-testid="detector-row" data-detector={d.id} data-state={state}>
    <summary>
      <span className="dh-name">{codeText(DETECTOR_NAMES[locale], d.id, t.unknownShort)}</span>
      <span className="dh-state"><Chip tone={running || state === "loss" || state === "limited" ? TONE[state] : "muted"} data={state}>{(running ? t.states : t.ended)[state]}</Chip></span>
      {cells.map(([key, label, value]) => <span key={key} className="dh-cell" data-cell={key} data-alarm={(key === "loss" && d.capacityEvents > 0) || undefined}>
        <span className="dh-cell-label">{label}</span><span>{value}</span></span>)}
      {text && <span className="dh-text">{text}</span>}
    </summary>
    <dl className="dh-more">
      {d.degradedWindows > 0 && (d.degradedReasons ? <Tally label={t.reasons} rows={d.degradedReasons} unit={t.windows} t={t} locale={locale} />
        : <div><dt>{t.reasons}</dt><dd>{t.noDetail}</dd></div>)}
      <div><dt>{t.capacityKind}</dt><dd>{own ? `${t.inOwn} ${n(own.items)} / ${n(own.limit)} (${percent})` : d.stateItems !== null ? t.inPool : d.ownTableUnreadable ? t.ownUnreadable : t.ownUnknown}</dd></div>
      <div data-testid="detector-evaluation"><dt>{t.evaluation}</dt><dd>{evaluation}</dd></div>
      <Tally label={t.losses} rows={d.losses} t={t} locale={locale} />
      <Tally label={t.limits} rows={d.detailLimits} t={t} locale={locale} />
      {d.lastWindowAt !== undefined && <div><dt>{t.lastWindow}</dt><dd>{clock(d.lastWindowAt, locale) ?? t.none}</dd></div>}
      <div><dt>{t.id}</dt><dd className="font-mono">{d.id}</dd></div>
    </dl>
  </details></li>;
}

/** When this browser last read the status. Both pages show the same reading, so both show the same time. */
function ReadAt({ readAt, stale, t, locale }: { readAt: number | null; stale: boolean; t: Labels; locale: Locale }) {
  if (readAt === null) return null;
  return <span className="dh-read" data-testid="detector-read-at" data-read-at={readAt} data-stale={stale || undefined}>
    {stale && <Chip tone="warning" data="stale">{t.stale}</Chip>}{t.updated} {clock(new Date(readAt).toISOString(), locale)}</span>;
}

/** Full view on the live page. `status` null and `failed` false means the first answer has not arrived. */
export function DetectorHealth({ status, failed, locale, readAt = null, stale = false }: {
  status: IdsStatus | null; failed: boolean; locale: Locale; readAt?: number | null; stale?: boolean;
}) {
  const t = L[locale];
  const pipe = failed ? null : status?.liveCapture.pipeline ?? null;
  const running = !!status && ACTIVE.includes(status.liveCapture.state);
  const rows = pipe?.detectors ?? null;
  const share = pipe && (capacityShare(pipe.stateItems, pipe.stateBudget, locale) ?? t.unmeasured);
  const message = failed ? t.unknown : !status ? t.loading : !pipe ? t.idle : !rows ? t.unsupported : null;
  return <section className="soc-panel card-surface dh" id="detectors" aria-labelledby="dh-title" data-testid="detector-health"
    data-state={failed ? "unknown" : !status ? "loading" : !pipe ? "idle" : !rows ? "unsupported" : running ? "running" : "ended"}>
    <div className="dh-head">
      <h2 id="dh-title">{t.title}</h2>
      {(failed || (status && !running)) && <Chip tone={failed ? "danger" : "muted"} data={failed ? "unknown" : "off"}>{failed ? t.unknownShort : t.off}</Chip>}
      {pipe && <p className="dh-meta">
        {pipe.source && <Chip tone={pipe.source === "live" ? "primary" : "warning"} data={pipe.source}>{t.sources[pipe.source]}</Chip>}
        <span>{running ? t.running : t.lastSession}</span>
        {share !== null && <span data-testid="shared-capacity">{t.budget}: {pipe.stateItems.toLocaleString(locale)} / {pipe.stateBudget.toLocaleString(locale)} ({share})</span>}
        {running && <ReadAt readAt={readAt} stale={stale} t={t} locale={locale} />}
      </p>}
    </div>
    {message ? <p className="dh-message" role={failed ? "alert" : "status"} data-testid="detector-health-message">{message}</p> : <>
      <div className="dh-cols" aria-hidden><span>{t.cols.detector}</span><span>{t.cols.state}</span><span>{t.cols.quality}</span><span>{t.cols.capacity}</span>
        <span>{t.cols.loss}</span><span>{t.cols.abstained}</span><span>{t.cols.last}</span></div>
      <ul className="dh-list">{rows!.map((d) => <DetectorRow key={d.id} d={d} running={running} t={t} locale={locale} />)}</ul>
      <p className="dh-note">{t.note}</p>
    </>}
  </section>;
}

/**
 * One line for the Command Center: how many detectors are in which state. The full view is on the live page.
 * `capture` is the live capture state: when it changes, the status is read again at once instead of after the interval.
 */
export function DetectorSummary({ locale, unavailable, capture = "" }: { locale: Locale; unavailable: boolean; capture?: string }) {
  const t = L[locale];
  const { request } = useSession();
  const poll = useIdsStatus(request, { enabled: !unavailable, ...(capture ? { session: capture } : {}) });
  const failed = unavailable || poll.failed;
  const ids = failed ? null : poll.data;
  const running = !!ids && ACTIVE.includes(ids.liveCapture.state);
  const rows = ids?.liveCapture.pipeline?.detectors ?? null;
  const count = (s: DetectorState) => rows?.filter((d) => detectorState(d) === s).length ?? 0;
  // The page's own alert already explains a lost connection.
  const message = unavailable ? t.unknownShort : failed ? t.unknown : !ids ? t.loading : !ids.liveCapture.pipeline ? t.off : !rows ? t.unsupported : null;
  return <Link href="/live#detectors" className="dh-summary" data-testid="detector-summary" data-state={failed ? "unknown" : !ids ? "loading" : running ? "running" : "ended"} title={t.see}>
    <strong>{t.title}</strong>
    {message ? <span className="dh-summary-text">{message}</span> : <>
      <span className="dh-summary-text">{t.summary(rows!.length)}{running ? "" : ` · ${t.lastSession}`}</span>
      <span className="dh-summary-chips">{(["loss", "limited", "warming", "first", "waiting", "ok"] as const).filter((s) => count(s) > 0).map((s) =>
        <Chip key={s} tone={running || s === "loss" || s === "limited" ? TONE[s] : "muted"} data={s}>{count(s)} {(running ? t.states : t.ended)[s]}</Chip>)}
        {running && <ReadAt readAt={poll.readAt} stale={poll.stale} t={t} locale={locale} />}</span></>}
  </Link>;
}
