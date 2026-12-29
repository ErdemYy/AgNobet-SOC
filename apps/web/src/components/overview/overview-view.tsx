"use client";

import Link from "next/link";
import { useCallback, useState, type ReactNode } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Button, Chip, Notice } from "@/components/ui/primitives";
import { Distribution, HelpTip, MetricCard } from "@/components/ui/soc";
import { useResource, type Resource } from "@/components/ui/use-resource";
import { Skeleton } from "@/components/telemetry/shared";
import type { Dictionary } from "@/i18n/dictionaries/tr";
import { windowsLiveLabels } from "@/i18n/windows-live";
import { fetchTelemetrySummary } from "@/lib/telemetry";
import { EMPTY_FILTERS as SIGNAL_FILTERS, getSummary as detectionSummary, listSignals, titleOf as signalTitle } from "@/lib/detections";
import { getSummary as incidentSummary, SEVERITIES, titleOf } from "@/lib/incidents";
import { getSummary as intelSummary } from "@/lib/intelligence";
import { getHealth as mlHealth } from "@/lib/ml";
import { listSensors } from "@/lib/sensors";
import { formatDateTime } from "@/lib/format";

function Content<T>({resource, labels, children}: {resource: Resource<T>; labels: Dictionary["soc"]; children: (data: T) => ReactNode}) {
  if (resource.status === "loading") return <div role="status" data-soc-loading><span className="sr-only">{labels.loading}</span><Skeleton className="h-20" /></div>;
  if (resource.status === "error") return <Notice tone="warning">{labels.unavailable}</Notice>;
  return children(resource.data);
}

function Panel({title, href, labels, children}: {title: string; href: string; labels: Dictionary["soc"]; children: ReactNode}) {
  return <section className="soc-panel card-surface"><div className="soc-panel-heading"><h2>{title}</h2><Link href={href}>{labels.open} <span aria-hidden>↗</span></Link></div>{children}</section>;
}

function IntelPanel({labels: t, revision}: {labels: Dictionary["soc"]; revision: number}) {
  const {request} = useSession();
  const intel = useResource(useCallback((s: AbortSignal) => intelSummary(request, s), [request]), revision, true);
  return <Panel title={t.intel} href="/intelligence" labels={t}><Content resource={intel} labels={t}>{d => <>
    <dl><div className="soc-system-row"><dt>{t.enabledProviders}</dt><dd className="font-mono">{d.providers_enabled}</dd></div><div className="soc-system-row"><dt>{t.activeIndicators}</dt><dd className="font-mono">{d.indicators_active}</dd></div></dl>
    <ul className="mt-3 flex flex-wrap gap-2">{Object.entries(d.providers_by_status).map(([s,n]) => <li key={s}><Chip tone={s === "healthy" ? "success" : s === "failed" ? "danger" : "muted"}>{(t.providerStates as Record<string,string>)[s] ?? s} {n}</Chip></li>)}</ul>
    <p className="mt-4 text-xs text-muted">{t.kev}: <span className="font-mono">{d.vulnerabilities}</span></p>
  </>}</Content></Panel>;
}

export function OverviewView({labels, locale}: {labels: Dictionary; locale: string}) {
  const t = labels.soc; const {request, expire} = useSession(); const [revision, setRevision] = useState(0);
  const windows = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1"
    ? windowsLiveLabels[locale === "en" ? "en" : "tr"] : null;
  const telemetry = useResource(useCallback(async (signal: AbortSignal) => {
    const r = await fetchTelemetrySummary("", {signal});
    if (!r.ok && r.failure.kind === "api" && r.failure.status === 401) expire();
    return r;
  }, [expire]), revision, true);
  const detections = useResource(useCallback((s: AbortSignal) => detectionSummary(request, s), [request]), revision, true);
  const incidents = useResource(useCallback((s: AbortSignal) => incidentSummary(request, s), [request]), revision, true);
  const sensors = useResource(useCallback((s: AbortSignal) => listSensors(request, s), [request]), revision, true);
  const ml = useResource(useCallback((s: AbortSignal) => mlHealth(request, s), [request]), revision, true);
  const recent = useResource(useCallback((s: AbortSignal) => listSignals(request, SIGNAL_FILTERS, 0, s, 3), [request]), revision, true);
  const refreshing = [telemetry, detections, incidents, sensors, ml, recent].some(r => r.status === "ready" && r.refreshing);
  const value = (r: Resource<unknown>, n: number | undefined) => r.status === "error" ? "—" : r.status === "loading" ? "…" : n?.toLocaleString(locale) ?? "—";
  return <div className="space-y-6" data-testid="soc-overview">
    <div className="soc-toolbar"><p className="max-w-4xl text-xs leading-relaxed text-muted">{windows?.overviewScope ?? t.scope}</p><Button onClick={() => setRevision(n => n + 1)}>{t.refresh} <span aria-hidden>↻</span></Button></div>
    {refreshing && <p role="status" className="text-sm text-muted" data-testid="overview-refreshing">{t.loading}</p>}
    {telemetry.status === "ready" && telemetry.data.runs_total === 0 && (
      <section className="card-surface space-y-2 p-5" data-testid="overview-first-run">
        <h2 className="font-display text-lg font-semibold">{t.firstRunTitle}</h2>
        <p className="text-sm text-muted">{windows?.overviewEmpty ?? t.firstRunBody}</p>
        <Link className="touch-target inline-block text-sm text-primary underline" href={windows ? "/live" : "/telemetry"}>{windows?.live.title ?? t.firstRunLink}</Link>
      </section>
    )}
    <div className="soc-metric-grid" aria-live="polite">
      <MetricCard label={t.observations} testId="overview-observations" href="/telemetry" value={value(telemetry, telemetry.status === "ready" ? telemetry.data.total_events : undefined)} note={telemetry.status === "error" ? t.unavailable : t.observationNote} />
      <MetricCard label={t.signals} testId="overview-signals" href="/detections" value={value(detections, detections.status === "ready" ? detections.data.total : undefined)} note={detections.status === "error" ? t.unavailable : t.signalNote} />
      <MetricCard label={t.incidents} testId="overview-incidents" href="/incidents?status=open" value={value(incidents, incidents.status === "ready" ? incidents.data.open : undefined)} note={incidents.status === "error" ? t.unavailable : t.incidentNote} />
      <MetricCard label={t.sensors} testId="overview-sensors" value={value(sensors, sensors.status === "ready" ? sensors.data.items.length : undefined)} note={sensors.status === "error" ? t.unavailable : t.sensorNote} />
    </div>
    <div className="soc-overview-grid">
      <Panel title={t.severity} href="/incidents?status=open" labels={t}><Content resource={incidents} labels={t}>{d => <>
        <Distribution locale={locale} empty={t.empty} rows={SEVERITIES.map((s) => ({label: labels.incidents.severity[s], value: d.open_by_severity[s], color: {critical:"#ff6b81",high:"#ff9b72",medium:"#ffc062",low:"#7196ff",info:"#9ba8bd"}[s]}))} />
        <div className="mt-4 flex items-center gap-3"><HelpTip label={t.help}>{t.severityHelp}</HelpTip><span className="text-xs text-muted">{t.incidentNote}</span></div>
      </>}</Content></Panel>
      <Panel title={t.provenance} href="/telemetry" labels={t}><Content resource={telemetry} labels={t}>{d => <>
        <Distribution locale={locale} empty={t.empty} rows={[{label:t.lab,value:d.synthetic_events,color:"#ffc062"},{label:t.other,value:d.total_events-d.synthetic_events}]} />
        <dl className="mt-5"><div className="soc-system-row"><dt>{t.runs}</dt><dd className="font-mono">{d.runs_total}</dd></div></dl>
      </>}</Content></Panel>
      <Panel title={t.activity} href="/incidents" labels={t}><Content resource={incidents} labels={t}>{d => <>
        <p className="mb-4 text-xs text-muted">{t.activityNote}</p>
        {d.recent_changes.length === 0 ? <p className="text-sm text-muted">{t.empty}</p> : <ol>{d.recent_changes.slice(0,6).map((c, i) => <li key={`${c.incident_id}-${i}`} className="soc-activity-item">
          <Link className="text-sm text-fg hover:text-primary" href={`/incidents/${c.incident_id}`}>{titleOf(c,locale)}</Link>
          <p className="mt-1 font-mono text-[10px] text-muted">{(labels.incidents.history as Record<string,string>)[c.action] ?? c.action} · {c.actor_type === "user" ? labels.incidents.summary.actorUser : labels.incidents.summary.actorSystem}</p>
          <time className="font-mono text-[10px] text-muted" dateTime={c.occurred_at}>{formatDateTime(c.occurred_at)}</time>
        </li>)}</ol>}
      </>}</Content></Panel>
      <Panel title={t.recentSignals} href="/detections" labels={t}><Content resource={recent} labels={t}>{d =>
        !d.items.length ? <p className="text-sm text-muted">{t.empty}</p> : <ul data-testid="overview-recent-signals">{d.items.map(s =>
          <li key={s.id} className="soc-system-row">
            <Link className="min-w-0 break-words text-primary" href={`/detections?signal=${s.id}`}>{signalTitle(s, locale)}</Link>
            <Chip tone="muted">{s.is_synthetic ? t.lab : labels.detections.severity[s.severity]}</Chip>
          </li>
        )}</ul>
      }</Content></Panel>
      <div className="space-y-5">
        <Panel title={t.processing} href={windows ? "/model-lab" : "/ml"} labels={t}><Content resource={ml} labels={t}>{d => <>
          <Notice tone={d.active_model ? "info" : "warning"} live={false}>{d.active_model ?? t.noActiveModel} · {d.operational_inference === "enabled" ? t.enabled : t.disabled}</Notice>
          <dl className="mt-3"><div className="soc-system-row"><dt>{t.research}</dt><dd className="font-mono">{d.research_inference_rows}</dd></div></dl>
        </>}</Content><Content resource={incidents} labels={t}>{d => <div className="soc-system-row"><span>{t.correlator}</span><span className="text-muted">{t.correlatorStates[d.correlator.state]}</span></div>}</Content></Panel>
        <Panel title={t.sensors} href="/sensors" labels={t}><Content resource={sensors} labels={t}>{d => d.items.length === 0 ? <p className="text-sm text-muted">{t.empty}</p> : <ul>{d.items.map(s => <li key={s.id} className="soc-system-row"><Link href={`/sensors/${s.id}`} className="min-w-0 break-words hover:text-primary">{s.name}</Link><Chip tone="muted">{t.sensorStates[s.status]}</Chip></li>)}</ul>}</Content></Panel>
      </div>
      <Panel title={t.protocols} href="/telemetry" labels={t}><Content resource={telemetry} labels={t}>{d => <Distribution locale={locale} empty={t.empty} rows={Object.entries(d.by_app_protocol).sort((a,b) => b[1]-a[1]).map(([label,value]) => ({label:label.toUpperCase(),value,href:`/telemetry?protocol=${encodeURIComponent(label)}`}))} />}</Content></Panel>
      {/* The Windows edition has no indicator database: nothing is asked and no zero is shown for it. */}
      {windows ? <Panel title={t.intel} href="/intelligence" labels={t}><p className="text-sm text-muted" data-testid="overview-intel-unsupported">{windows.noIntel}</p></Panel>
        : <IntelPanel labels={t} revision={revision} />}
    </div>
  </div>;
}
