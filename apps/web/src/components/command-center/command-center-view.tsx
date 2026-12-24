"use client";

import { useCallback, useMemo, useRef, useState, useSyncExternalStore } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { useShellState } from "@/components/shell/shell-state";
import { RangeSelect } from "@/components/shell/topbar-tools";
import type { Locale } from "@/i18n/config";
import { commandLabels, fill } from "@/i18n/command-center";
import { profileCommandLabels } from "@/i18n/demo-profile";
import type { ApiResult } from "@/lib/api";
import { formatBits, formatBytes, mergeTimeline, rankThreats, sinceFilter, type TimeRange } from "@/lib/command-center";
import { EMPTY_FILTERS, getSummary as detectionSummary, listSignals } from "@/lib/detections";
import { getSummary as incidentSummary, listIncidents, EMPTY_FILTERS as incidentFilters } from "@/lib/incidents";
import { useLiveFeed } from "@/lib/live-feed";
import { atLeast, endpointsCapped, staleSample, type LiveSnapshot } from "@/lib/live-network";
import { listSensors } from "@/lib/sensors";
import { fetchTelemetrySummary, type TelemetrySummary } from "@/lib/telemetry";
import { runtimeLabel } from "@/components/live-network/runtime-panels";
import { useNarrow } from "@/components/ui/fold";
import { SeriesChart } from "@/components/live-network/series-chart";
import { DetectorSummary } from "@/components/windows-live/detector-health";
import { ConnectionAlert, IdleOverview, PriorityReview } from "./monitoring";
import { Bars, EventsTable, Panel, Resource, StatusCell, type Metric } from "./panels";
import { SignalDrawer, ThreatFiltersBar, ThreatList, type ThreatFilters } from "./threats";
import { Topology } from "./topology";
import { useApi, type ApiState } from "./use-api";

/** Build flag (inlined by Next.js); read at call time so tests can switch it. */
const windowsLive = () => process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";

/** A 30-second clock bucket for time-range filtering in render (0 on the server, where nothing is filtered yet). */
const CLOCK_MS = 30_000;
function useClock(): number {
  return useSyncExternalStore(
    (notify) => { const id = setInterval(notify, CLOCK_MS); return () => clearInterval(id); },
    () => Math.floor(Date.now() / CLOCK_MS) * CLOCK_MS,
    () => 0,
  );
}

/** Deep link into Threats carrying the Command Center's filters and time range. */
export function threatsHref(filters: ThreatFilters, range: TimeRange, now: number): string {
  const q = new URLSearchParams();
  if (filters.severity) q.set("severity", filters.severity);
  if (filters.origin) q.set("origin", filters.origin);
  const since = now > 0 ? sinceFilter(range, now) : "";
  if (since) q.set("since", since);
  return q.size ? `/detections?${q}` : "/detections";
}

export function CommandCenterView({ locale, incidentHistory }: { locale: Locale; incidentHistory: Record<string, string> }) {
  const L = useMemo(() => profileCommandLabels(commandLabels[locale], locale), [locale]);
  const t = L.cc;
  const { request, expire, user } = useSession();
  const { range, setRange } = useShellState();
  const now = useClock();
  const narrow = useNarrow();
  const [manual, setManual] = useState(0);
  const [filters, setFilters] = useState<ThreatFilters>({ severity: "", origin: "" });
  const [selected, setSelected] = useState<string | null>(null);
  const [measure, setMeasure] = useState<"pps" | "bps">("pps");
  const opener = useRef<HTMLElement | null>(null);
  const live = useLiveFeed({ request, expire }, windowsLive());
  const snap = live.snap;
  // The same local server answers the live API and every other request here. When it is gone, an answer read earlier is
  // no longer known to be true: it is shown as unknown, and everything is read again once the server is back.
  const lost = live.state === "unavailable" || live.state === "ended";
  const revision = manual + live.epoch;

  const signals = useApi(useCallback((s: AbortSignal) => listSignals(request,
    { ...EMPTY_FILTERS, severity: filters.severity, origin: filters.origin, since: sinceFilter(range, Date.now()) }, 0, s, 25),
  [request, filters, range]), revision, lost);
  // A Windows history can include real, lab and replay records at the same time.
  const origin = filters.origin || (snap?.runtime ? snap.session.captureSource ?? "live" : "");
  const loadOpen = useCallback((signal: AbortSignal) => listIncidents(request,
    { ...incidentFilters, status: "open", origin }, 0, signal, 1), [request, origin]);
  const scopedOpen = useApi(origin ? loadOpen : null, revision, lost);
  const critical = useApi(useCallback(async (s: AbortSignal) => {
    const since = sinceFilter(range, Date.now());
    const [c, h] = await Promise.all((["critical", "high"] as const).map(severity =>
      listSignals(request, { ...EMPTY_FILTERS, severity, since, origin }, 0, s, 1)));
    if (!c!.ok) return c!;
    if (!h!.ok) return h!;
    return { ok: true as const, data: { critical: c!.data.total, high: h!.data.total } };
  }, [request, range, origin]), revision, lost);
  const detSum = useApi(useCallback((s: AbortSignal) => detectionSummary(request, s), [request]), revision, lost);
  const incSum = useApi(useCallback((s: AbortSignal) => incidentSummary(request, s), [request]), revision, lost);
  const sensors = useApi(useCallback((s: AbortSignal) => listSensors(request, s), [request]), revision, lost);
  const liveMissing = live.state === "absent";
  const telemetry = useApi(useCallback(async (s: AbortSignal): Promise<ApiResult<TelemetrySummary>> => {
    const r = await fetchTelemetrySummary("", { signal: s });
    if (r.ok) return r;
    if (r.failure.kind === "api") {
      if (r.failure.status === 401) expire();
      return { ok: false, failure: { kind: "api", status: r.failure.status, code: r.failure.code, retryAfter: null, fields: [] } };
    }
    return { ok: false, failure: { kind: "network" } };
  }, [expire]), revision);

  const refreshing = [signals, incSum, sensors, telemetry, critical].some(r => r.status === "ready" && r.refreshing);
  const retry = () => setManual(n => n + 1);
  const close = useCallback(() => setSelected(null), []);
  const openSignal = useCallback((id: string, el: HTMLElement) => { opener.current = el; setSelected(id); }, []);
  const ranked = useMemo(() => (signals.status === "ready" ? rankThreats(signals.data.items) : []), [signals]);
  const events = useMemo(() => mergeTimeline(incSum.status === "ready" ? incSum.data.recent_changes : [], snap?.timeline ?? [], range, now, locale, narrow ? 3 : 5,
    signals.status === "ready" ? signals.data.items : []), [incSum, snap, range, now, locale, narrow, signals]);
  const n = (v: number) => v.toLocaleString(locale);

  // What the live API says: a reason for a missing value is shown as that reason, never as zero.
  const liveActive = snap !== null && snap.mode !== "idle";
  const liveMetric = (value: (s: LiveSnapshot) => Metric): Metric =>
    liveActive && staleSample(snap) ? { kind: "state", state: "unavailable", text: runtimeLabel("stale", locale) }
      : liveActive ? value(snap)
      : snap?.mode === "idle" ? { kind: "state", state: "idle", text: <><span aria-hidden>—</span><span className="sr-only">{t.kpi.monitoringOff}</span></> }
      : live.state === "absent" ? { kind: "state", state: "unsupported", text: t.unsupported }
      : live.state === "restricted" ? { kind: "state", state: "restricted", text: t.restricted }
      : live.state === "connecting" ? { kind: "loading" }
      : { kind: "state", state: "error", text: lost ? t.unknown : t.error };
  const apiMetric = <T,>(state: ApiState<T>, value: (d: T) => Metric): Metric =>
    state.status === "ready" ? value(state.data)
      : state.status === "loading" ? { kind: "loading" }
      : state.status === "restricted" ? { kind: "state", state: "restricted", text: t.restricted }
      : state.status === "absent" ? { kind: "state", state: "unsupported", text: t.unsupported }
      : { kind: "state", state: "error", text: lost ? t.unknown : t.error };
  const registered = sensors.status === "ready" ? { active: sensors.data.items.filter(s => s.status === "active").length, total: sensors.data.items.length } : null;

  const top = ranked.find(s => s.severity === "critical" || s.severity === "high") ?? null;
  const scope = origin ? t.origins[origin] : locale === "tr" ? "Tüm kaynaklar" : "All sources";
  const admin = user?.role === "admin";
  // Live graphs need a running session. Without one their space goes to records that exist.
  const graphs = liveActive || (live.state === "connecting" && !snap);
  const at = now;   // 0 during server render: links carry no time bound until the client clock is known

  // On a phone, filters and a review of nothing would only push real content down.
  const quiet = narrow && signals.status === "ready" && ranked.length === 0 && !filters.severity && !filters.origin;

  const threats = <Panel title={t.threats.title} testId="panel-threats" demoLabel={L.demo} href={threatsHref(filters, range, at)} linkLabel={t.viewAll}>
    {!lost && !quiet && <ThreatFiltersBar value={filters} onChange={setFilters} t={t} />}
    <Resource state={signals} t={t} onRetry={retry} skeleton="h-32" quiet={lost}>{() =>
      <ThreatList items={ranked.slice(0, 6)} reviewed={top?.id} t={t} locale={locale} selected={selected} onSelect={openSignal} empty={t.threats.empty} />}</Resource>
  </Panel>;
  const traffic = <Panel title={t.traffic.title} testId="panel-traffic" className="cc-panel-traffic" demoLabel={L.demo} href="/live" linkLabel={L.modules.liveTraffic}
        tools={<span className="cc-mono-muted">{snap ? fill(t.traffic.window, { n: snap.traffic.seriesSeconds }) : ""}</span>}>
        <div className="cc-panel-body">
          {liveActive ? <SeriesChart testId="chart-traffic" valueTestId={measure === "pps" ? "cc-pps" : "cc-bps"} locale={locale}
              points={staleSample(snap) ? [] : snap.traffic.series} now={snap.generatedAt} through={snap.traffic.seriesThrough} windowSeconds={snap.traffic.seriesSeconds}
              value={p => measure === "pps" ? p.packets : p.bytes * 8} label={measure === "pps" ? t.traffic.pps : t.traffic.bps}
              format={v => measure === "pps" ? v.toLocaleString(locale, { maximumFractionDigits: 0 }) : formatBytes(v, locale, "b")}
              empty={staleSample(snap) ? runtimeLabel("stale", locale) : t.traffic.waiting}
              head={<div className="cc-seg" role="group" aria-label={t.traffic.metric}>{(["pps", "bps"] as const).map(m =>
                <button key={m} type="button" aria-pressed={measure === m} onClick={() => setMeasure(m)} data-testid={`metric-${m}`}>{t.traffic[m]}</button>)}</div>} />
            : <div className="cc-skeleton h-44" role="status"><span className="sr-only">{t.loading}</span></div>}
        </div>
      </Panel>;

  const review = signals.status === "ready" && !quiet && <Panel title={t.review.title} testId="panel-review" demoLabel={L.demo}
    tools={<span className="cc-chip" data-testid="analysis-method" data-method="rules">{t.review.method}</span>}>
    <PriorityReview top={top} t={t} locale={locale} onInspect={openSignal} />
  </Panel>;

  const latest = <Panel title={t.events.title} testId="panel-timeline" demoLabel={L.demo} href="/incidents" linkLabel={L.modules.incidents}>
    {lost ? <p className="cc-empty" data-state="unknown">{t.unknown}</p>
      : incSum.status === "loading" && signals.status === "loading"
      ? <Resource state={incSum} t={t} onRetry={retry}>{() => null}</Resource>
      : incSum.status === "error" && events.length === 0 ? null
      : <EventsTable entries={events} t={t} incidentHistory={incidentHistory} locale={locale} onSignal={openSignal} />}
    {!lost && incSum.status === "error" && <Resource state={incSum} t={t} onRetry={retry}>{() => null}</Resource>}
  </Panel>;

  return <div className="cc-page" data-testid="command-center" data-live={live.state} data-mode={snap?.mode ?? "none"}>
    <header className="cc-head">
      <div className="min-w-0">
        <h1>{t.title}</h1>
        <p>{t.lead}</p>
      </div>
      <div className="cc-head-actions">
        {/* The top bar hides its range selector on phones and tablets; the page offers it there instead. */}
        <div className="cc-compact-only"><RangeSelect value={range} onChange={setRange} labels={L.range} /></div>
        <button type="button" className="cc-icon-button" onClick={retry} data-busy={refreshing} data-testid="cc-refresh"
          aria-label={refreshing ? t.refreshing : t.refresh} title={t.refresh}><Icon name="refresh" size={18} /></button>
      </div>
    </header>

    <ConnectionAlert state={live.state} readAt={live.readAt} t={t} locale={locale} />
    {snap?.mode === "isolated_lab" && <div className="cc-banner" data-tone="lab" data-testid="monitor-lab"><Icon name="flask" size={18} />
      <div className="min-w-0"><strong>{t.monitor.labTitle}</strong><p>{t.monitor.labBody}</p></div></div>}
    {live.state === "absent" && <div className="cc-banner" data-tone="info" data-testid="monitor-absent"><Icon name="info" size={20} />
      <div className="min-w-0"><strong>{t.monitor.absentTitle}</strong><p>{t.monitor.absentBody}</p></div></div>}
    {live.state === "restricted" && <div className="cc-banner" data-tone="info"><Icon name="lock" size={20} /><strong>{t.monitor.restrictedTitle}</strong></div>}

    <section className="cc-status" aria-label={L.source.label} aria-live="polite">
      {windowsLive() ? <StatusCell icon="sensor" label={t.kpi.capture} testId="kpi-sensors" href="/live#quality" loadingLabel={t.loading}
        metric={snap ? { kind: "state", state: liveActive ? "running" : "idle", text: liveActive ? runtimeLabel(snap.runtime?.phase ?? "running", locale) : t.kpi.captureOff } : liveMetric(() => ({ kind: "loading" }))}
        note={liveActive && <><span className="block">{snap.session.captureSource && t.origins[snap.session.captureSource]}
            {snap.runtime?.sample?.lastDataAt && ` · ${t.kpi.lastData} ${new Date(snap.runtime.sample.lastDataAt).toLocaleTimeString(locale)}`}</span>
          <span className="block" data-testid="kpi-quality">{snap.runtime ? `${t.kpi.quality}: ${runtimeLabel(staleSample(snap) ? "stale" : snap.runtime.health, locale)}`
            : snap.connections.evicted + snap.devices.evicted > 0 ? fill(t.kpi.qualityEvicted, { n: n(snap.connections.evicted + snap.devices.evicted) }) : t.kpi.lossUnmeasured}</span></>} />
      : <StatusCell icon="sensor" label={t.kpi.sensors} testId="kpi-sensors" href="/sensors" loadingLabel={t.loading}
        metric={apiMetric(sensors, d => d.items.length === 0 ? { kind: "state", state: "unavailable", text: L.sensorFoot.none }
          : { kind: "value", value: <>{n(d.items.filter(s => s.status === "active").length)}<span className="cc-cell-of">/{n(d.items.length)}</span></> })} />}
      <StatusCell icon="alert" label={t.kpi.threats} testId="kpi-critical" href={threatsHref({ severity: "", origin }, range, at)} loadingLabel={t.loading}
        metric={apiMetric(critical, d => ({ kind: "value", value: n(d.critical + d.high), tone: d.critical > 0 ? "critical" : d.high > 0 ? "warning" : undefined }))}
        note={`${t.kpi.threatsNote} · ${L.range[range]} · ${scope}`} />
      <StatusCell icon="clipboard" label={t.kpi.incidents} testId="kpi-incidents" note={scope} href={origin ? `/incidents?status=open&origin=${origin}` : "/incidents?status=open"} loadingLabel={t.loading}
        metric={origin ? apiMetric(scopedOpen, d => ({ kind: "value", value: n(d.total) }))
          : apiMetric(incSum, d => ({ kind: "value", value: n(d.open) }))} />
      <StatusCell weight="secondary" icon="traffic" label={t.kpi.traffic} testId="kpi-throughput" href={windowsLive() ? "/live" : undefined} loadingLabel={t.loading}
        metric={liveMetric(s => ({ kind: "value", value: n(Math.round(s.traffic.pps)), unit: t.kpi.trafficUnit }))}
        note={liveActive && !staleSample(snap) ? formatBits(snap.traffic.bps, locale) : undefined} />
      <StatusCell weight="secondary" icon="node" label={t.kpi.devices} testId="kpi-devices" loadingLabel={t.loading}
        metric={liveMetric(s => ({ kind: "value", value: atLeast(s.devices.count, endpointsCapped(s.devices), locale) }))}
        note={liveActive && !staleSample(snap) ? endpointsCapped(snap.devices) ? t.kpi.devicesFull : t.kpi.devicesNote : undefined} />
    </section>

    {windowsLive() && !liveMissing && <DetectorSummary locale={locale} unavailable={lost} capture={snap?.session.state ?? ""} />}

    {snap?.mode === "idle" && <IdleOverview snap={snap} t={t} locale={locale} admin={admin} />}

    {graphs && <div className="cc-row-a">
      <Panel title={t.topology.title} testId="panel-topology" className="cc-panel-topology" demoLabel={L.demo} href="/orbital" linkLabel={L.modules.orbital}
        tools={liveActive && <ul className="cc-legend">
          <li><span data-line="normal" aria-hidden />{t.topology.normal}</li>
          <li><span data-line="selected" aria-hidden />{t.topology.selected}</li>
          <li><span data-line="suspicious" aria-hidden />{t.topology.suspicious}</li></ul>}>
        <div className="cc-panel-body cc-topology-body">
          {liveActive ? <Topology pairs={snap.pairs} devices={snap.devices.items ?? []} deviceCount={snap.devices.count} capped={endpointsCapped(snap.devices)}
              alertSources={snap.events.items.map(e => e.sourceEndpoint)} t={t} locale={locale} />
            : <div className="cc-skeleton h-full min-h-40" role="status"><span className="sr-only">{t.loading}</span></div>}
        </div>
      </Panel>
      {traffic}
    </div>}

    <div className="cc-row-b">
      {graphs ? threats
        : liveMissing ? <Panel title={t.traffic.historicalTitle} testId="panel-traffic" demoLabel={L.demo} href="/telemetry" linkLabel={L.modules.telemetry}>
          <div className="cc-panel-body"><Resource state={telemetry} t={t} onRetry={retry}>{d => <>
            <p className="cc-fine !mt-0 mb-3">{t.traffic.historicalNote}</p>
            <Bars locale={locale} empty={t.empty}
              rows={Object.entries(d.by_app_protocol).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([label, value]) => ({ label: label.toUpperCase(), value }))} /></>}
          </Resource></div></Panel>
        : threats}

      {liveMissing ? <div className="cc-side">{threats}{review}{latest}</div> : review}
    </div>
    {!liveMissing && latest}

    {windowsLive() && !liveMissing && <p className="cc-fine px-1" data-testid="kpi-registered">
      {registered === null ? t.kpi.registeredUnknown : fill(t.kpi.registered, { a: n(registered.active), t: n(registered.total) })}</p>}
    {detSum.status === "ready" && detSum.data.synthetic > 0 && <p className="cc-fine px-1" data-testid="cc-provenance">
      {t.origins.lab_simulation}: {n(detSum.data.synthetic)} / {n(detSum.data.total)}</p>}

    {selected && <SignalDrawer id={selected} t={t} locale={locale} onClose={close} opener={opener} />}
  </div>;
}
