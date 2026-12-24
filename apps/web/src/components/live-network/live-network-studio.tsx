"use client";

import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Endpoint } from "@/components/ui/endpoint";
import { EndReason } from "@/components/ui/end-reason";
import { Fold, useNarrow } from "@/components/ui/fold";
import { Chip, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { alertName } from "@/i18n/alert-names";
import { profileLiveLabels } from "@/i18n/demo-profile";
import { commandLabels } from "@/i18n/command-center";
import { DETECTOR_NAMES } from "./attack-lab";
import { LastSession } from "@/components/command-center/monitoring";
import { liveNetworkLabels, type LiveNetworkLabels } from "@/i18n/live-network";
import { codeText } from "@/lib/code-text";
import { refreshLive, useLiveFeed } from "@/lib/live-feed";
import { atLeast, connectionsCapped, endpointsCapped, staleSample, type LiveSnapshot, type ViewMode } from "@/lib/live-network";
import { QualityPanel, Measurements } from "./runtime-panels";
import { SeriesChart } from "./series-chart";
import { SessionControls } from "./session-controls";

export function LiveNetworkStudio({ locale }: { locale: Locale }) {
  const t = useMemo(() => profileLiveLabels(liveNetworkLabels[locale], locale), [locale]);
  const { request, isAdmin, expire } = useSession();
  const feed = useLiveFeed({ request, expire });
  const stream = feed.state === "absent" || feed.state === "restricted" ? "unavailable" : feed.state;
  const snap = feed.snap;

  const narrow = useNarrow();
  const quality = snap && <QualityPanel snap={snap} locale={locale} />;

  const mode: ViewMode = snap?.mode ?? "idle";
  const shownMode = snap ? mode : "unknown";   // before an answer, and after a lost connection, "off" would be a guess
  return <div className="lns" id="traffic" data-testid="live-network-studio" data-mode={shownMode}>
    <header className="lns-banner" data-mode={shownMode}>
      <div className="min-w-0">
        <p className="lns-mode" data-testid="mode-badge" data-mode={shownMode}><span className="lns-dot" aria-hidden />{snap ? t.mode[mode] : stream === "unavailable" ? t.unknown : t.stream.connecting}</p>
        {snap && <p className="lns-muted text-sm">{t.modeNote[mode]}</p>}
      </div>
      <div className="lns-banner-side">
        <p className="lns-stream" data-testid="stream-state" data-state={stream}>{t.stream[stream]}</p>
        {stream === "unavailable" && feed.readAt !== null && <p className="lns-muted text-xs">{t.stream.lastRead}: {new Date(feed.readAt).toLocaleTimeString(locale)}</p>}
      </div>
    </header>

    <div className="lns-shell" data-idle={mode === "idle" || undefined}>
        <div className="lns-main">
          {!snap ? <Notice tone={stream === "unavailable" ? "warning" : "info"}>{stream === "unavailable" ? t.lost : t.stream.connecting}</Notice>
            : <DataView snap={snap} t={t} locale={locale} mode={snap.mode} admin={isAdmin} quality={narrow ? quality : null} />}
        </div>
        <aside className="lns-aside">
          {!narrow && quality}
          {snap?.runtime && <Measurements locale={locale} />}
          <div id="capture"><SessionControls snap={snap} t={t} locale={locale} onChanged={refreshLive} /></div>
          {snap && <EnginePanel snap={snap} t={t} locale={locale} />}
        </aside>
      </div>
  </div>;
}

function useFormat(locale: Locale) {
  return useMemo(() => {
    const n = (v: number) => v.toLocaleString(locale, { maximumFractionDigits: 1 });
    const bytes = (v: number) => {
      const units = ["B", "kB", "MB", "GB"];
      let i = 0;
      while (v >= 1000 && i < units.length - 1) { v /= 1000; i += 1; }
      return `${v.toLocaleString(locale, { maximumFractionDigits: i ? 1 : 0 })} ${units[i]}`;
    };
    const time = (iso: string | null | undefined) => {
      if (!iso) return "—";
      const d = new Date(iso);
      return Number.isNaN(d.getTime()) ? iso : d.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    };
    return { n, bytes, rate: (v: number) => `${bytes(v)}/s`, time };
  }, [locale]);
}

function DataView({ snap, t, locale, mode, admin, quality }: { snap: LiveSnapshot; t: LiveNetworkLabels; locale: Locale; mode: ViewMode; admin: boolean; quality: ReactNode }) {
  const names = DETECTOR_NAMES[locale];
  const [all, setAll] = useState<Record<string, boolean>>({});
  const [second, setSecond] = useState<number | null>(null);   // the second that both charts show
  const f = useFormat(locale);
  const title = t.titles[mode];
  const s = snap.session;
  const idle = mode === "idle";
  const stale = staleSample(snap);
  const chart = stale ? [] : snap.traffic.series;
  const chartEmpty = stale ? (locale === "tr" ? "Veri bayat" : "Stale data") : t.empty.noTraffic;
  const verified = new Set(snap.events.liveDetectors.filter(d => d.gate === "live_verified").map(d => d.id));
  const emptyTraffic = t.empty.noTraffic;
  const narrow = useNarrow();
  const few = 5, MOST = 24;
  const cut = <T,>(key: string, items: readonly T[], limit = few) => items.slice(0, all[key] ? MOST : limit);
  const more = (key: string, count: number, limit = few) => count > limit && <button type="button" className="cc-link min-h-9" aria-expanded={!!all[key]}
    onClick={() => setAll(v => ({ ...v, [key]: !v[key] }))} data-testid={`${key}-more`}>{all[key] ? t.less : t.more.replace("{n}", f.n(Math.min(MOST, count) - limit))}</button>;
  const who = (tag: string, port: number | null = null) => <Endpoint tag={tag} port={port} locale={locale} />;
  const capped = endpointsCapped(snap.devices), manyFlows = connectionsCapped(snap);
  const way = snap.traffic.direction;
  const endpoints = atLeast(snap.devices.count, capped, locale), tableFull = t.kpi.tableFull;
  const kpis: [string, string, string, string][] = [
    [t.kpi.pps, f.n(snap.traffic.pps), t.kpi.window, "kpi-pps"],
    [t.kpi.bps, f.rate(snap.traffic.bps), t.kpi.window, "kpi-bps"],
    [t.kpi.packets, f.n(s.packets), way && way.outbound.packets + way.inbound.packets > 0 ? t.kpi.ways.replace("{out}", f.n(way.outbound.packets)).replace("{in}", f.n(way.inbound.packets)) : t.kpi.total, "kpi-packets"],
    [t.kpi.connections, atLeast(snap.connections.active, manyFlows, locale), manyFlows ? tableFull : t.kpi.table, "kpi-connections"],
    [t.kpi.devices, endpoints, capped ? tableFull : t.kpi.masked, "kpi-devices"],
    [t.kpi.events, f.n(snap.events.items.length), t.kpi.detected, "kpi-events"],
  ];
  const events = <div className="lns-grid-2" data-single={!snap.timeline.length || undefined}>
      <section className="lns-panel" aria-labelledby="lns-events" data-testid="security-events"><h2 id="lns-events" className="lns-h2">{title.events}</h2>
        <p className="lns-muted text-sm">{t.alertsMean} {locale === "tr"
          ? "UDP istek yönü eksik olabilir. SYN tekrarları bağımsız bağlantı sayılmaz."
          : "UDP requests may be unseen. Repeated SYNs do not establish distinct connections."}</p>
        {snap.events.items.length ? <ul className="lns-list">{snap.events.items.slice(0, 12).map(e => <li key={e.id} className="lns-event" data-source={e.source}>
          <span className="flex flex-wrap items-center gap-2"><Chip tone={e.severity === "high" || e.severity === "critical" ? "danger" : "warning"} {...(e.severity ? { data: e.severity } : {})}>{codeText(commandLabels[locale].cc.severities, e.severity, t.unknown)}</Chip>
            <Chip tone={e.source === "live" ? "primary" : "muted"} data={e.source}>{t.sourceLabel[e.source]}</Chip>
            <span className="font-medium" data-code={e.attackType ?? e.detector}>{e.attackType ? alertName(e.attackType, locale) : codeText(names, e.detector, t.unknown)}</span>
            {!verified.has(e.detector) && <Chip tone="muted" data="unverified">{t.unverified}</Chip>}</span>
          <span className="lns-muted text-xs" data-code={e.detector}>{codeText(names, e.detector, t.unknown)}{e.destinationPort !== null ? ` · ${e.destinationPort}` : ""} · {f.time(e.lastSeen ?? e.firstSeen)} · ×{e.occurrences}
            {e.incidentId && <> · <Link className="lns-link" href={`/incidents/${e.incidentId}`}>{t.incident}</Link></>}</span></li>)}</ul>
          : <p className="lns-empty" data-testid="no-events">{t.empty.noEvents}</p>}
        <Fold className="mt-3 border-t border-line" title={t.shadow.title} aside={f.n((snap.events.shadow ?? []).length)} testId="shadow-observations">
          <p className="lns-muted text-xs">{t.shadow.lead}</p>
          <p className="text-xs" data-testid="detector-gates">
            <span className="lns-muted">{t.shadow.liveDetectors}: </span>{snap.events.liveDetectors.filter(d => d.liveAlert).map(d => codeText(names, d.id, t.unknown)).join(", ") || "—"}
            <span className="lns-muted"> · {t.shadow.shadowDetectors}: </span>{snap.events.liveDetectors.filter(d => !d.liveAlert && d.gate === "shadow_ready").length}</p>
          {(snap.events.shadow ?? []).length ? <ul className="lns-list">{(snap.events.shadow ?? []).slice(0, 8).map(o => <li key={o.id} className="lns-event" data-testid="shadow-row" data-source={o.source}>
            <span className="flex flex-wrap items-center gap-2"><Chip tone="muted">{t.shadow.shadowDetectors}</Chip>
              <span className="font-medium" data-code={o.attackType ?? o.detector}>{o.attackType ? alertName(o.attackType, locale) : codeText(names, o.detector, t.unknown)}</span></span>
            <span className="lns-muted text-xs">{codeText(names, o.detector, t.unknown)}{o.confidence !== null ? ` · ${t.shadow.confidence} ${o.confidence.toFixed(2)}` : ""} · {f.time(o.lastSeen ?? o.firstSeen)} · ×{o.occurrences}</span></li>)}</ul>
            : <p className="lns-empty" data-testid="no-shadow">{t.empty.noShadow}</p>}
        </Fold>
      </section>
      {snap.timeline.length > 0 && <section className="lns-panel" data-testid="timeline"><Fold open={!narrow} title={<h2 className="lns-h2">{title.timeline}</h2>} aside={f.n(snap.timeline.length)}>
        <ol className="lns-timeline">{snap.timeline.slice(0, 14).map((r, i) => <li key={i} data-kind={r.kind}>
          <time className="lns-muted text-xs" dateTime={r.at}>{f.time(r.at)}</time>
          <span>{codeText(t.timeline, r.kind, t.otherEntry)}{r.source ? ` · ${codeText(t.sourceLabel, r.source, t.unknown)}` : ""}
            {r.reason && <> · <EndReason code={r.reason} locale={locale} /></>}{r.detector ? ` · ${codeText(names, r.detector, t.unknown)}` : ""}</span></li>)}</ol>
      </Fold></section>}
  </div>;
  return <>
    <section aria-labelledby="lns-overview" className="space-y-3">
      <div className="lns-section-head"><h2 id="lns-overview" className="lns-h2">{title.overview}</h2>
        <span className="lns-muted text-xs" data-testid="session-state" data-state={s.state}>
          {!idle && s.captureSource && <Chip tone={s.captureSource === "live" ? "primary" : "muted"} data={s.captureSource}>{t.sourceLabel[s.captureSource]}</Chip>}
          {" "}{s.elapsedSeconds !== null && s.limitSeconds ? `${f.n(s.elapsedSeconds)} / ${f.n(s.limitSeconds)} ${t.chart.seconds}` : ""}
          {s.reason && !["starting", "running"].includes(s.state) && <> · <EndReason code={s.reason} locale={locale} /></>}</span></div>
      {idle ? <div className="lns-panel" data-testid="idle-state"><LastSession snap={snap} t={commandLabels[locale].cc} locale={locale} /></div> : <div className="lns-kpis">{kpis.map(([label, value, note, id]) => <div className="lns-kpi" key={id}>
        <p className="lns-kpi-label">{label}</p><p className="lns-kpi-value" data-testid={id}>{stale ? "—" : value}</p><p className="lns-kpi-note">{note}</p></div>)}</div>}
    </section>

    {/* Phone: sensor health and alarms come before the charts. */}
    {quality}
    {narrow && !idle && events}

    {/* Nothing is measured while monitoring is off: no empty charts and tables. */}
    {!idle && <><div className="lns-grid-2">
      <section className="lns-panel" data-testid="panel-pps"><Fold open title={<h2 className="lns-h2">{title.pps}</h2>} >
        <SeriesChart testId="chart-pps" points={chart} now={snap.generatedAt} through={snap.traffic.seriesThrough} locale={locale} value={p => p.packets} label={title.pps} cursor={second} onCursor={setSecond}
          format={f.n} empty={chartEmpty} windowSeconds={snap.traffic.seriesSeconds} /></Fold></section>
      <section className="lns-panel" data-testid="panel-bps"><Fold open={!narrow} title={<h2 className="lns-h2">{title.bps}</h2>} aside={stale || !narrow ? undefined : `${f.rate(snap.traffic.bps)} · ${t.kpi.window}`}>
        <SeriesChart testId="chart-bps" points={chart} now={snap.generatedAt} through={snap.traffic.seriesThrough} locale={locale} value={p => p.bytes} tone="blue" label={title.bps} cursor={second} onCursor={setSecond}
          format={f.bytes} empty={chartEmpty} windowSeconds={snap.traffic.seriesSeconds} /></Fold></section>
    </div>

    <div className="lns-grid-3">
      <section className="lns-panel" data-testid="protocols"><Fold open={!narrow} title={<h2 className="lns-h2">{title.protocols}</h2>} aside={f.n(snap.protocols.length)}>
        {snap.protocols.length ? <ul className="lns-bars">{snap.protocols.slice(0, 8).map(p => <li key={p.protocol}>
          <span className="lns-bar-label">{p.protocol}</span>
          <span className="lns-bar" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(p.share * 100)} aria-label={p.protocol}>
            <span style={{ width: `${Math.max(2, p.share * 100)}%` }} /></span>
          <span className="lns-bar-value">{f.n(p.share * 100)}% · {f.n(p.packets)}</span></li>)}</ul>
          : <p className="lns-empty">{emptyTraffic}</p>}
      </Fold></section>
      <section className="lns-panel" data-testid="devices"><Fold open={!narrow} title={<h2 className="lns-h2">{title.devices}</h2>} aside={endpoints}>
        <EndpointSummary snap={snap} t={t} locale={locale} />
        {!snap.devices.count ? <p className="lns-empty">{t.empty.noDevices}</p> : snap.devices.items ?
          <div className="lns-table-wrap" tabIndex={0}><table className="lns-table"><thead><tr><th>{t.kpi.masked}</th><th>{t.cols.klass}</th><th className="num">{t.cols.packets}</th></tr></thead>
            <tbody>{cut("devices", snap.devices.items).map(d => <tr key={d.tag}><td className="mono">{who(d.tag)}</td>
              <td>{codeText(t.classes, d.addressClass, t.unknown)}</td><td className="num">{f.n(d.packets)}</td></tr>)}</tbody></table>{more("devices", snap.devices.items.length)}</div> :
          <p className="lns-muted text-xs" data-testid="devices-restricted">{t.restricted}</p>}
      </Fold></section>
      <section className="lns-panel" data-testid="pairs"><Fold open={!narrow} title={<h2 className="lns-h2">{title.pairs}</h2>} aside={f.n(snap.pairs.length)}>
        {snap.pairs.length ? <div className="lns-table-wrap" tabIndex={0}><table className="lns-table" data-fit><thead><tr><th>{t.cols.source}</th><th>{t.cols.destination}</th><th className="num">{t.cols.packets}</th></tr></thead>
          <tbody>{cut("pairs", snap.pairs).map((p, i) => <tr key={i}><td className="mono">{who(p.source)}</td><td className="mono">{who(p.destination)}</td><td className="num">{f.n(p.packets)}</td></tr>)}</tbody></table>{more("pairs", snap.pairs.length)}</div>
          : <p className="lns-empty">{t.empty.noConnections}</p>}
      </Fold></section>
    </div>

    <section className="lns-panel" data-testid="connections"><Fold open={!narrow} title={<h2 className="lns-h2">{title.connections}</h2>} aside={atLeast(snap.connections.active, manyFlows, locale)}>
      {snap.connections.restricted && <p className="lns-muted text-xs">{t.restricted}</p>}
      {snap.connections.items.length ? <div className="lns-table-wrap" tabIndex={0}><table className="lns-table">
        <thead><tr><th>{t.cols.protocol}</th><th>{t.cols.source}</th><th>{t.cols.destination}</th><th className="num">{t.cols.packets}</th>
          <th className="num">{t.cols.bytes}</th><th className="num">{t.cols.duration}</th></tr></thead>
        <tbody>{cut("connections", snap.connections.items, 5).map((c, i) => <tr key={i}><td>{c.protocol}</td>
          <td className="mono">{who(c.source, c.sourcePort)}</td>
          <td className="mono">{who(c.destination, c.destinationPort)}</td>
          <td className="num">{f.n(c.packets)}</td><td className="num">{f.bytes(c.bytes)}</td>
          <td className="num">{c.durationSeconds === null ? "—" : `${f.n(c.durationSeconds)} ${t.chart.seconds}`}</td></tr>)}</tbody></table>
          {more("connections", snap.connections.items.length, 5)}</div>
        : <p className="lns-empty">{t.empty.noConnections}</p>}
    </Fold></section></>}

    {!(narrow && !idle) && events}
    {!admin && <p className="lns-muted text-xs">{t.restricted}</p>}
  </>;
}

/** What the endpoint table holds, by address class, and what it cannot say. An address is not a device. */
function EndpointSummary({ snap, t, locale }: { snap: LiveSnapshot; t: LiveNetworkLabels; locale: Locale }) {
  const d = snap.devices, e = t.endpoints, n = (v: number) => v.toLocaleString(locale);
  if (!d.count) return null;
  const by = d.peerByClass, near = by ? (by.private ?? 0) + (by.link_local ?? 0) : null;
  const rows: [string, string][] = [[e.own, n(d.local)],
    ...(by && near !== null ? [[e.near, n(near)], [e.internet, n(by.public ?? 0)], [e.other, n(d.peer - near - (by.public ?? 0))]] as [string, string][]
      : [[t.roles.peer!, n(d.peer)]] as [string, string][]),
    [e.unique, endpointsCapped(d) ? t.unknown : n(d.count)]];
  return <div className="space-y-2" data-testid="endpoint-summary" data-capped={endpointsCapped(d)}>
    <dl className="lns-dl">{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    {endpointsCapped(d) && <p className="text-xs" data-testid="endpoint-capacity">{e.full.replace("{n}", n(d.capacity ?? d.count))}</p>}
    <p className="lns-muted text-xs">{e.scope}</p></div>;
}

function EnginePanel({ snap, t, locale }: { snap: LiveSnapshot; t: LiveNetworkLabels; locale: Locale }) {
  const e = t.engines;
  const names: Record<string, string> = { suricata: "Suricata 8.0.8", zeek: "Zeek 9.0.2" };
  const states = Object.values(snap.engines).map(row => row.state);
  return <section className="lns-panel" data-testid="engine-status">
    <Fold title={<h2 className="lns-h2">{e.title}</h2>} aside={`${states.filter(s => s === "ready").length}/${states.length} ${e.ready.toLocaleLowerCase(locale)}`}>
    <ul className="space-y-2">{Object.entries(snap.engines).map(([name, row]) => <li key={name} className="lns-engine">
      <span>{names[name] ?? name}</span>
      <Chip tone={row.state === "ready" ? "success" : row.state === "blocked" ? "warning" : "muted"} data={row.state ?? "unknown"}>
        {row.state === "ready" ? e.ready : row.state === "blocked" ? e.blocked : row.state === "unavailable" ? e.unavailable : e.unknown}</Chip></li>)}</ul>
    <p className="lns-muted text-xs">{e.liveBlocked}</p>
    <p className="lns-label">{e.detectors}</p>
    <ul className="flex flex-wrap gap-1" data-testid="live-detectors">{snap.events.liveDetectors.filter(d => d.liveAlert).map(d =>
      <li key={d.id}><Chip tone="primary" data={d.id}>{codeText(DETECTOR_NAMES[locale], d.id, e.unknown)}</Chip></li>)}</ul>
    <p className="lns-muted text-xs">{e.portscanOnly}</p></Fold>
  </section>;
}
