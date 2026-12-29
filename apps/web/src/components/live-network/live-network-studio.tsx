"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { LastSession } from "@/components/command-center/monitoring";
import { Endpoint } from "@/components/ui/endpoint";
import { EndReason } from "@/components/ui/end-reason";
import { Fold, useCompact } from "@/components/ui/fold";
import { Chip, Notice } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { DetectorHealth } from "@/components/windows-live/detector-health";
import type { Locale } from "@/i18n/config";
import { akisLabels } from "@/i18n/akis";
import { commandLabels } from "@/i18n/command-center";
import { profileLiveLabels } from "@/i18n/demo-profile";
import { DETECTOR_NAMES } from "@/i18n/detector-names";
import { liveNetworkLabels, type LiveNetworkLabels } from "@/i18n/live-network";
import { codeText } from "@/lib/code-text";
import { useIdsStatus } from "@/lib/ids-feed";
import { refreshLive, useLiveFeed } from "@/lib/live-feed";
import { atLeast, connectionsCapped, endpointsCapped, staleSample, type LiveSnapshot, type ViewMode } from "@/lib/live-network";
import { clockTime, monitorPhase } from "@/lib/monitor-state";
import { useStop } from "@/lib/stop-session";
import { QualityPanel, Measurements } from "./runtime-panels";
import { SeriesChart } from "./series-chart";
import { TrafficMix } from "./traffic-mix";
import { SessionPermission } from "./session-controls";
import { StopButton, StopNotice } from "./stop-control";

/** Everything that is known about the running or the last session: how much traffic, from where to where, and how good the reading is. */
export function LiveNetworkStudio({ locale }: { locale: Locale }) {
  const t = useMemo(() => profileLiveLabels(liveNetworkLabels[locale], locale), [locale]);
  const a = akisLabels[locale].traffic, m = akisLabels[locale].monitor;
  const { request, expire, isAdmin } = useSession();
  const feed = useLiveFeed({ request, expire });
  const stream = feed.state === "absent" || feed.state === "restricted" ? "unavailable" : feed.state;
  const snap = feed.snap;
  const capturing = snap ? ["starting", "running", "stopping"].includes(snap.session.state) : null;
  const stop = useStop("capture", request, capturing);
  const compact = useCompact();
  const phase = monitorPhase(feed, stop.phase);
  const mode: ViewMode = snap?.mode ?? "idle";
  const s = snap?.session;
  return <div className="lns" id="traffic" data-testid="live-network-studio" data-mode={snap ? mode : "unknown"}>
    <section className="ak-session" aria-label={a.session} data-phase={phase}>
      <p className="ak-status" data-testid="mode-badge" data-mode={snap ? mode : "unknown"}><span className="ak-status-dot" aria-hidden />{m.phase[phase]}</p>
      <p className="ak-fine" data-testid="session-state" data-state={s?.state}>{snap && mode !== "idle" ? <>
        {s!.captureSource && t.sourceLabel[s!.captureSource]}{s!.elapsedSeconds !== null && <> · <time>{clockTime(s!.elapsedSeconds)}</time>{s!.limitSeconds ? ` / ${clockTime(s!.limitSeconds)}` : ""}</>}</>
        : m.note[phase]}</p>
      <p className="ak-fine ak-stream" data-testid="stream-state" data-state={stream}>{stream === "stream" ? null : t.stream[stream]}
        {stream === "unavailable" && feed.readAt !== null && ` · ${t.stream.lastRead}: ${new Date(feed.readAt).toLocaleTimeString(locale)}`}</p>
      {isAdmin && capturing && !compact && <StopButton stop={stop} label={m.stop} locale={locale} testId="stop-capture" serverStopping={s?.state === "stopping"} onDone={refreshLive} />}
      {!capturing && <Link className="cc-link" href="/live">{a.back}</Link>}
    </section>
    {!compact && <StopNotice stop={stop} known={snap !== null} locale={locale} testId="stop-capture-note" />}
    {snap && <SessionPermission snap={snap} t={t} locale={locale} onChanged={refreshLive} />}
    {!snap ? <Notice tone={stream === "unavailable" ? "warning" : "info"}>{stream === "unavailable" ? t.lost : t.stream.connecting}</Notice>
      : <DataView snap={snap} t={t} locale={locale} mode={snap.mode} admin={isAdmin} />}
    {snap && <section className="ak-block" aria-labelledby="ak-quality"><h2 id="ak-quality">{a.quality}</h2>
      <div className="ak-two"><QualityPanel snap={snap} locale={locale} />{snap.runtime && <Measurements locale={locale} />}</div></section>}
    <section className="ak-block" aria-labelledby="ak-checks"><h2 id="ak-checks">{a.checks}</h2>
      <Checks locale={locale} />{snap && <EnginePanel snap={snap} t={t} locale={locale} />}</section>
  </div>;
}

function Checks({ locale }: { locale: Locale }) {
  const { request } = useSession();
  const { data, failed, stale, readAt } = useIdsStatus(request);
  return <DetectorHealth status={data} failed={failed} stale={stale} readAt={readAt} locale={locale} />;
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
    return { n, bytes, rate: (v: number) => `${bytes(v)}/${locale === "tr" ? "sn" : "s"}`, time };
  }, [locale]);
}

function DataView({ snap, t, locale, mode, admin }: { snap: LiveSnapshot; t: LiveNetworkLabels; locale: Locale; mode: ViewMode; admin: boolean }) {
  const names = DETECTOR_NAMES[locale], a = akisLabels[locale].traffic;
  const [all, setAll] = useState<Record<string, boolean>>({});
  const [second, setSecond] = useState<number | null>(null);   // the second that every chart shows
  const f = useFormat(locale);
  const title = t.titles[mode];
  const s = snap.session;
  const idle = mode === "idle";
  const stale = staleSample(snap);
  const chart = stale ? [] : snap.traffic.series;
  const chartEmpty = stale ? (locale === "tr" ? "Ölçüm gecikiyor; yeni sayı gelene kadar grafik gösterilmez." : "The measurement is late; the chart returns with the next reading.") : t.empty.noTraffic;
  const few = 8, MOST = 24;
  const cut = <T,>(key: string, items: readonly T[], limit = few) => items.slice(0, all[key] ? MOST : limit);
  const more = (key: string, count: number, limit = few) => count > limit && <button type="button" className="cc-link min-h-11" aria-expanded={!!all[key]}
    onClick={() => setAll(v => ({ ...v, [key]: !v[key] }))} data-testid={`${key}-more`}>{all[key] ? t.less : t.more.replace("{n}", f.n(Math.min(MOST, count) - limit))}</button>;
  const who = (tag: string, port: number | null = null) => <Endpoint tag={tag} port={port} locale={locale} />;
  const capped = endpointsCapped(snap.devices), manyFlows = connectionsCapped(snap);
  const way = snap.traffic.direction, split = waysKnown(snap);
  const endpoints = atLeast(snap.devices.count, capped, locale), tableFull = t.kpi.tableFull;
  const kpis: [string, string, string, string][] = [
    [t.kpi.pps, f.n(snap.traffic.pps), t.kpi.window, "kpi-pps"],
    [t.kpi.bps, f.rate(snap.traffic.bps), t.kpi.window, "kpi-bps"],
    [t.kpi.packets, f.n(s.packets), way && way.outbound.packets + way.inbound.packets > 0 ? t.kpi.ways.replace("{out}", f.n(way.outbound.packets)).replace("{in}", f.n(way.inbound.packets)) : t.kpi.total, "kpi-packets"],
    [t.kpi.connections, atLeast(snap.connections.active, manyFlows, locale), manyFlows ? tableFull : t.kpi.table, "kpi-connections"],
    [t.kpi.devices, endpoints, capped ? tableFull : t.kpi.masked, "kpi-devices"],
    [t.kpi.events, f.n(snap.events.items.length), t.kpi.detected, "kpi-events"],
  ];
  const charts = { points: chart, now: snap.generatedAt, through: snap.traffic.seriesThrough, locale, cursor: second, onCursor: setSecond, empty: chartEmpty, windowSeconds: snap.traffic.seriesSeconds };

  const protocols = <section data-testid="protocols" aria-label={title.protocols}>
    {snap.protocols.length ? <ul className="lns-bars">{snap.protocols.slice(0, 8).map(p => <li key={p.protocol}>
      <span className="lns-bar-label">{p.protocol}</span>
      <span className="lns-bar" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(p.share * 100)} aria-label={p.protocol}>
        <span style={{ width: `${Math.max(2, p.share * 100)}%` }} /></span>
      <span className="lns-bar-value">{f.n(p.share * 100)}% · {f.n(p.packets)}</span></li>)}</ul>
      : <p className="lns-empty">{t.empty.noTraffic}</p>}</section>;

  const devices = <section data-testid="devices" aria-label={title.devices}>
    <EndpointSummary snap={snap} t={t} locale={locale} />
    {!snap.devices.count ? <p className="lns-empty">{t.empty.noDevices}</p> : snap.devices.items ?
      <div className="lns-table-wrap" tabIndex={0} role="region" aria-label={title.devices}><table className="lns-table"><thead><tr><th scope="col">{t.kpi.masked}</th><th scope="col">{t.cols.klass}</th><th scope="col" className="num">{t.cols.packets}</th></tr></thead>
        <tbody>{cut("devices", snap.devices.items).map(d => <tr key={d.tag}><td className="mono">{who(d.tag)}</td>
          <td>{codeText(t.classes, d.addressClass, t.unknown)}</td><td className="num">{f.n(d.packets)}</td></tr>)}</tbody></table>{more("devices", snap.devices.items.length)}</div> :
      <p className="lns-muted text-sm" data-testid="devices-restricted">{t.restricted}</p>}</section>;

  const flows = <><section data-testid="connections" aria-label={title.connections}>
      {snap.connections.restricted && <p className="lns-muted text-sm">{t.restricted}</p>}
      {snap.connections.items.length ? <div className="lns-table-wrap" tabIndex={0} role="region" aria-label={title.connections}><table className="lns-table">
        <thead><tr><th scope="col">{t.cols.protocol}</th><th scope="col">{t.cols.source}</th><th scope="col">{t.cols.destination}</th><th scope="col" className="num">{t.cols.packets}</th>
          <th scope="col" className="num">{t.cols.bytes}</th><th scope="col" className="num">{t.cols.duration}</th></tr></thead>
        <tbody>{cut("connections", snap.connections.items).map((c, i) => <tr key={i}><td>{c.protocol}</td>
          <td className="mono">{who(c.source, c.sourcePort)}</td>
          <td className="mono">{who(c.destination, c.destinationPort)}</td>
          <td className="num">{f.n(c.packets)}</td><td className="num">{f.bytes(c.bytes)}</td>
          <td className="num">{c.durationSeconds === null ? "—" : `${f.n(c.durationSeconds)} ${t.chart.seconds}`}</td></tr>)}</tbody></table>
          {more("connections", snap.connections.items.length)}</div>
        : !snap.connections.restricted && <p className="lns-empty">{t.empty.noConnections}</p>}</section>
    {snap.pairs.length > 0 && <section data-testid="pairs" aria-labelledby="lns-pairs"><h3 id="lns-pairs" className="lns-h2">{title.pairs}</h3>
      <div className="lns-table-wrap" tabIndex={0} role="region" aria-labelledby="lns-pairs"><table className="lns-table" data-fit><thead><tr><th scope="col">{t.cols.source}</th><th scope="col">{t.cols.destination}</th><th scope="col" className="num">{t.cols.packets}</th></tr></thead>
        <tbody>{cut("pairs", snap.pairs).map((p, i) => <tr key={i}><td className="mono">{who(p.source)}</td><td className="mono">{who(p.destination)}</td><td className="num">{f.n(p.packets)}</td></tr>)}</tbody></table>{more("pairs", snap.pairs.length)}</div></section>}</>;

  const rates = <div className="ak-two">
    <section data-testid="panel-pps"><h3 className="lns-h2">{title.pps}</h3><SeriesChart {...charts} testId="chart-pps" value={p => p.packets} label={title.pps} format={f.n} /></section>
    <section data-testid="panel-bps"><h3 className="lns-h2">{title.bps}</h3><SeriesChart {...charts} testId="chart-bps" value={p => p.bytes} tone="blue" label={title.bps} format={f.bytes} /></section></div>;

  const timeline = <section data-testid="timeline" aria-label={title.timeline}>{snap.timeline.length ? <ol className="lns-timeline">{snap.timeline.slice(0, 14).map((r, i) => <li key={i} data-kind={r.kind}>
    <time className="lns-muted text-sm" dateTime={r.at}>{f.time(r.at)}</time>
    <span>{codeText(t.timeline, r.kind, t.otherEntry)}{r.source ? ` · ${codeText(t.sourceLabel, r.source, t.unknown)}` : ""}
      {r.reason && <> · <EndReason code={r.reason} locale={locale} /></>}{r.detector ? ` · ${codeText(names, r.detector, t.unknown)}` : ""}</span></li>)}</ol>
    : <p className="lns-empty">{t.empty.noTimeline}</p>}</section>;

  return <>
    {idle ? <section className="ak-block" data-testid="idle-state"><h2>{a.none}</h2><p className="ak-fine">{a.noneBody}</p><LastSession snap={snap} t={commandLabels[locale].cc} locale={locale} /></section>
      : <section className="ak-ways sf" data-testid="panel-ways" aria-label={a.chart}>
        {split ? <SeriesChart {...charts} testId="chart-ways" label={a.chart} format={f.rate} value={p => p.bytes} lines={[
          { id: "in", label: a.inbound, mark: "↓", tone: "primary", value: p => p.inboundBytes ?? 0 }, { id: "out", label: a.outbound, mark: "↑", tone: "blue", value: p => p.outboundBytes ?? 0 }]} />
          : <><SeriesChart {...charts} testId="chart-ways" label={a.chart} format={f.rate} value={p => p.bytes} /><p className="ak-fine" data-testid="ways-unknown">{a.noWays}</p></>}
      </section>}

    {!idle && <dl className="lns-kpis" data-testid="kpis">{kpis.map(([label, value, note, id]) => <div className="lns-kpi" key={id}>
      <dt>{label}</dt><dd data-testid={id}>{stale ? "—" : value}</dd><dd className="lns-kpi-note">{note}</dd></div>)}</dl>}
    {!idle && <TrafficMix snap={snap} locale={locale} />}

    <Tabs label={a.tabsLabel} testId="traffic-tabs" tabs={idle ? [{ id: "session", label: a.tabs.session, content: timeline }] : [
      { id: "flows", label: a.tabs.flows, aside: atLeast(snap.connections.active, manyFlows, locale), content: flows },
      { id: "protocols", label: a.tabs.protocols, aside: f.n(snap.protocols.length), content: protocols },
      { id: "endpoints", label: a.tabs.endpoints, aside: endpoints, content: devices },
      { id: "rates", label: a.tabs.rates, content: rates },
      { id: "session", label: a.tabs.session, content: timeline }]} />
    {!admin && <p className="lns-muted text-sm">{t.restricted}</p>}
  </>;
}

/** The server says which way each second went. Traffic that stays inside the computer has no direction. */
const waysKnown = (snap: LiveSnapshot) => {
  const d = snap.traffic.direction;
  return snap.traffic.series.every(p => p.inboundBytes !== undefined && p.outboundBytes !== undefined)
    && (!d || d.internal.packets === 0 || d.inbound.packets + d.outbound.packets > 0);
};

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
        {row.state === "ready" ? e.ready : row.state === "blocked" ? e.blocked : row.state === "unavailable" ? e.unavailable : e.unverified}</Chip></li>)}</ul>
    <p className="lns-muted text-xs">{e.liveBlocked}</p>
    <p className="lns-label">{e.detectors}</p>
    <ul className="flex flex-wrap gap-1" data-testid="live-detectors">{snap.events.liveDetectors.filter(d => d.liveAlert).map(d =>
      <li key={d.id}><Chip tone="primary" data={d.id}>{codeText(DETECTOR_NAMES[locale], d.id, e.unknown)}</Chip></li>)}</ul>
    <p className="lns-muted text-xs">{e.portscanOnly}</p></Fold>
  </section>;
}
