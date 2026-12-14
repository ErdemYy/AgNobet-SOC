"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSession } from "@/components/auth/session-provider";
import { Chip, Notice } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { liveNetworkLabels, type LiveNetworkLabels } from "@/i18n/live-network";
import { LIVE_BASE, parseSnapshot, subscribeLive, type LiveSnapshot, type ViewMode } from "@/lib/live-network";
import { isRec } from "@/lib/validate";
import { SeriesChart } from "./series-chart";
import { SessionControls } from "./session-controls";

const PPS_COLOR = "#2aa7b2";   // validated (dark surface): turquoise, single series
const BPS_COLOR = "#6f86ff";   // validated (dark surface): blue, single series

type Recorded = {
  recordedAt: string; integrity: "verified";
  runs: Record<string, { classification: string; eventKinds: Record<string, number>; engines: Record<string, { version: string; status: string }> }>;
  incidents: { titleTr: string; titleEn: string; severity: string; detectors: string[]; mitre: string[]; signals: number }[];
};
const parseRecorded = (raw: unknown): Recorded | null => isRec(raw) && raw.label === "recorded" && raw.integrity === "verified"
  && isRec(raw.runs) && Array.isArray(raw.incidents) && typeof raw.recordedAt === "string" ? raw as unknown as Recorded : null;

export function LiveNetworkStudio({ locale }: { locale: Locale }) {
  const t = liveNetworkLabels[locale];
  const { request, isAdmin } = useSession();
  const [view, setView] = useState<"data" | "recorded">("data");
  const [snap, setSnap] = useState<LiveSnapshot | null>(null);
  const [stream, setStream] = useState<"connecting" | "stream" | "polling" | "unavailable" | "ended">("connecting");
  const [recorded, setRecorded] = useState<Recorded | null | "error">(null);
  const poll = useCallback(async () => {
    const res = await request(`${LIVE_BASE}/snapshot`, { parse: parseSnapshot });
    return res.ok ? res.data : null;
  }, [request]);
  const refresh = useCallback(() => { void poll().then(s => { if (s) setSnap(s); }); }, [poll]);

  useEffect(() => {
    if (view !== "data") return;
    return subscribeLive({ onSnapshot: setSnap, onState: setStream, poll });
  }, [view, poll]);
  useEffect(() => {
    if (view !== "recorded" || recorded) return;
    void request("/api/v1/demo/recorded", { parse: parseRecorded }).then(r => setRecorded(r.ok ? r.data : "error"));
  }, [view, recorded, request]);

  const mode: ViewMode = view === "recorded" ? "recorded_demo" : snap?.mode ?? "idle";
  return <div className="lns" data-testid="live-network-studio" data-mode={mode}>
    <header className="lns-banner" data-mode={mode}>
      <div className="min-w-0">
        <p className="lns-eyebrow">{t.studio}</p>
        <p className="lns-mode" data-testid="mode-badge" data-mode={mode}><span className="lns-dot" aria-hidden />{t.mode[mode]}</p>
        <p className="lns-muted text-sm">{t.modeNote[mode]}</p>
        <p className="lns-muted text-xs" data-testid="data-source" data-source={mode === "idle" ? "preflight" : mode}>
          {t.physical.source}: {t.physical.sources[mode === "idle" ? "preflight" : mode]}</p>
      </div>
      <div className="lns-banner-side">
        <div role="tablist" aria-label={t.view.label} className="lns-segment">
          {(["data", "recorded"] as const).map(v => <button key={v} role="tab" type="button" aria-selected={view === v}
            className={view === v ? "is-active" : ""} data-testid={`view-${v}`} onClick={() => setView(v)}>
            {v === "data" ? t.view.data : t.view.recorded}</button>)}
        </div>
        {view === "data" && <p className="lns-muted text-xs" data-testid="stream-state" data-state={stream}>{t.stream[stream]}</p>}
      </div>
    </header>

    {view === "recorded" ? <RecordedView data={recorded} t={t} locale={locale} /> :
      <div className="lns-shell">
        <div className="lns-main">
          {!snap ? <Notice tone={stream === "unavailable" ? "warning" : "info"}>{stream === "unavailable" ? t.stream.unavailable : t.stream.connecting}</Notice>
            : <DataView snap={snap} t={t} locale={locale} mode={snap.mode} admin={isAdmin} />}
        </div>
        <aside className="lns-aside">
          <SessionControls snap={snap} t={t} onChanged={refresh} />
          {snap && <EnginePanel snap={snap} t={t} />}
        </aside>
      </div>}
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

function DataView({ snap, t, locale, mode, admin }: { snap: LiveSnapshot; t: LiveNetworkLabels; locale: Locale; mode: ViewMode; admin: boolean }) {
  const f = useFormat(locale);
  const title = t.titles[mode];
  const s = snap.session;
  const idle = mode === "idle";
  const verified = new Set(snap.events.liveDetectors.filter(d => d.gate === "live_verified").map(d => d.id));
  const emptyTraffic = idle ? (s.selectedAdapter ? t.empty.noTraffic : t.empty.notStarted) : t.empty.noTraffic;
  const kpis: [string, string, string, string][] = [
    [t.kpi.pps, f.n(snap.traffic.pps), t.kpi.window, "kpi-pps"],
    [t.kpi.bps, f.rate(snap.traffic.bps), t.kpi.window, "kpi-bps"],
    [t.kpi.packets, f.n(s.packets), t.kpi.total, "kpi-packets"],
    [t.kpi.connections, f.n(snap.connections.active), t.kpi.table, "kpi-connections"],
    [t.kpi.devices, f.n(snap.devices.count), t.kpi.masked, "kpi-devices"],
    [t.kpi.events, f.n(snap.events.items.length), t.kpi.detected, "kpi-events"],
  ];
  return <>
    <section aria-labelledby="lns-overview" className="space-y-3">
      <div className="lns-section-head"><h2 id="lns-overview" className="lns-h2">{title.overview}</h2>
        <span className="lns-muted text-xs" data-testid="session-state" data-state={s.state}>
          {s.captureSource && <Chip tone={s.captureSource === "live" ? "primary" : "muted"} data={s.captureSource}>{t.sourceLabel[s.captureSource]}</Chip>}
          {" "}{s.elapsedSeconds !== null && s.limitSeconds ? `${f.n(s.elapsedSeconds)} / ${f.n(s.limitSeconds)} ${t.chart.seconds}` : ""}
          {s.reason && !["starting", "running"].includes(s.state) ? ` · ${t.errors[s.reason] ?? s.reason}` : ""}</span></div>
      {idle && <p className="lns-empty" data-testid="idle-state">{s.selectedAdapter ? t.empty.noTraffic : `${t.empty.notStarted} · ${t.empty.noAdapter}`}</p>}
      <div className="lns-kpis">{kpis.map(([label, value, note, id]) => <div className="lns-kpi" key={id}>
        <p className="lns-kpi-label">{label}</p><p className="lns-kpi-value" data-testid={id}>{value}</p><p className="lns-kpi-note">{note}</p></div>)}</div>
    </section>

    <div className="lns-grid-2">
      <section className="lns-panel" aria-labelledby="lns-pps"><h2 id="lns-pps" className="lns-h2">{title.pps}</h2>
        <SeriesChart testId="chart-pps" points={snap.traffic.series} value={p => p.packets} color={PPS_COLOR} label={title.pps}
          format={f.n} empty={snap.traffic.series.length ? t.empty.noSeries : emptyTraffic} labels={t.chart} windowSeconds={snap.traffic.seriesSeconds} /></section>
      <section className="lns-panel" aria-labelledby="lns-bps"><h2 id="lns-bps" className="lns-h2">{title.bps}</h2>
        <SeriesChart testId="chart-bps" points={snap.traffic.series} value={p => p.bytes} color={BPS_COLOR} label={title.bps}
          format={f.bytes} empty={snap.traffic.series.length ? t.empty.noSeries : emptyTraffic} labels={t.chart} windowSeconds={snap.traffic.seriesSeconds} /></section>
    </div>

    <div className="lns-grid-3">
      <section className="lns-panel" aria-labelledby="lns-proto" data-testid="protocols"><h2 id="lns-proto" className="lns-h2">{title.protocols}</h2>
        {snap.protocols.length ? <ul className="lns-bars">{snap.protocols.slice(0, 8).map(p => <li key={p.protocol}>
          <span className="lns-bar-label">{p.protocol}</span>
          <span className="lns-bar" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(p.share * 100)} aria-label={p.protocol}>
            <span style={{ width: `${Math.max(2, p.share * 100)}%` }} /></span>
          <span className="lns-bar-value">{f.n(p.share * 100)}% · {f.n(p.packets)}</span></li>)}</ul>
          : <p className="lns-empty">{emptyTraffic}</p>}
      </section>
      <section className="lns-panel" aria-labelledby="lns-devices" data-testid="devices"><h2 id="lns-devices" className="lns-h2">{title.devices}</h2>
        {!snap.devices.count ? <p className="lns-empty">{idle ? emptyTraffic : t.empty.noDevices}</p> : snap.devices.items ?
          <div className="lns-table-wrap" tabIndex={0}><table className="lns-table"><thead><tr><th>{t.kpi.masked}</th><th>{t.cols.klass}</th><th className="num">{t.cols.packets}</th></tr></thead>
            <tbody>{snap.devices.items.slice(0, 10).map(d => <tr key={d.tag}><td className="mono">{d.tag}</td>
              <td>{t.classes[d.addressClass] ?? d.addressClass}</td><td className="num">{f.n(d.packets)}</td></tr>)}</tbody></table></div> :
          <><dl className="lns-dl"><div><dt>{t.roles.local}</dt><dd>{f.n(snap.devices.local)}</dd></div>
            <div><dt>{t.roles.peer}</dt><dd>{f.n(snap.devices.peer)}</dd></div>
            {Object.entries(snap.devices.byClass).map(([k, v]) => <div key={k}><dt>{t.classes[k] ?? k}</dt><dd>{f.n(v)}</dd></div>)}</dl>
            <p className="lns-muted text-xs" data-testid="devices-restricted">{t.restricted}</p></>}
      </section>
      <section className="lns-panel" aria-labelledby="lns-pairs" data-testid="pairs"><h2 id="lns-pairs" className="lns-h2">{title.pairs}</h2>
        {snap.pairs.length ? <div className="lns-table-wrap" tabIndex={0}><table className="lns-table"><thead><tr><th>{t.cols.source}</th><th>{t.cols.destination}</th><th className="num">{t.cols.packets}</th></tr></thead>
          <tbody>{snap.pairs.map((p, i) => <tr key={i}><td className="mono">{p.source}</td><td className="mono">{p.destination}</td><td className="num">{f.n(p.packets)}</td></tr>)}</tbody></table></div>
          : <p className="lns-empty">{idle ? emptyTraffic : t.empty.noConnections}</p>}
      </section>
    </div>

    <section className="lns-panel" aria-labelledby="lns-conn" data-testid="connections"><div className="lns-panel-head"><h2 id="lns-conn" className="lns-h2">{title.connections}</h2>
      {snap.connections.restricted && <span className="lns-muted text-xs">{t.restricted}</span>}</div>
      {snap.connections.items.length ? <div className="lns-table-wrap" tabIndex={0}><table className="lns-table">
        <thead><tr><th>{t.cols.protocol}</th><th>{t.cols.source}</th><th>{t.cols.destination}</th><th className="num">{t.cols.packets}</th>
          <th className="num">{t.cols.bytes}</th><th className="num">{t.cols.duration}</th></tr></thead>
        <tbody>{snap.connections.items.slice(0, 24).map((c, i) => <tr key={i}><td>{c.protocol}</td>
          <td className="mono">{c.source}{c.sourcePort !== null ? ` :${c.sourcePort}` : ""}</td>
          <td className="mono">{c.destination}{c.destinationPort !== null ? ` :${c.destinationPort}` : ""}</td>
          <td className="num">{f.n(c.packets)}</td><td className="num">{f.bytes(c.bytes)}</td>
          <td className="num">{c.durationSeconds === null ? "—" : `${f.n(c.durationSeconds)} ${t.chart.seconds}`}</td></tr>)}</tbody></table></div>
        : <p className="lns-empty">{idle ? emptyTraffic : t.empty.noConnections}</p>}
    </section>

    <div className="lns-grid-2">
      <section className="lns-panel" aria-labelledby="lns-events" data-testid="security-events"><h2 id="lns-events" className="lns-h2">{title.events}</h2>
        {snap.events.items.length ? <ul className="lns-list">{snap.events.items.slice(0, 12).map(e => <li key={e.id} className="lns-event" data-source={e.source}>
          <span className="flex flex-wrap items-center gap-2"><Chip tone={e.severity === "high" || e.severity === "critical" ? "danger" : "warning"}>{e.severity ?? "—"}</Chip>
            <Chip tone={e.source === "live" ? "primary" : "muted"} data={e.source}>{t.sourceLabel[e.source]}</Chip>
            <span className="font-medium">{e.attackType ?? e.detector}</span>
            {!verified.has(e.detector) && <Chip tone="muted" data="unverified">{t.unverified}</Chip>}</span>
          <span className="lns-muted text-xs">{e.detector}{e.destinationPort !== null ? ` · ${e.destinationPort}` : ""} · {f.time(e.lastSeen ?? e.firstSeen)} · ×{e.occurrences}
            {e.incidentId && <> · <Link className="lns-link" href={`/incidents/${e.incidentId}`}>{t.incident}</Link></>}</span></li>)}</ul>
          : <p className="lns-empty" data-testid="no-events">{t.empty.noEvents}</p>}
        <div className="mt-3 space-y-2 border-t pt-3" data-testid="shadow-observations">
          <p className="lns-label">{t.shadow.title}</p>
          <p className="lns-muted text-xs">{t.shadow.lead}</p>
          <p className="text-xs" data-testid="detector-gates">
            <span className="lns-muted">{t.shadow.liveDetectors}: </span>{snap.events.liveDetectors.filter(d => d.liveAlert).map(d => d.id).join(", ") || "—"}
            <span className="lns-muted"> · {t.shadow.shadowDetectors}: </span>{snap.events.liveDetectors.filter(d => !d.liveAlert && d.gate === "shadow_ready").length}</p>
          {(snap.events.shadow ?? []).length ? <ul className="lns-list">{(snap.events.shadow ?? []).slice(0, 8).map(o => <li key={o.id} className="lns-event" data-testid="shadow-row" data-source={o.source}>
            <span className="flex flex-wrap items-center gap-2"><Chip tone="muted">{t.shadow.shadowDetectors}</Chip>
              <span className="font-medium">{o.attackType ?? o.detector}</span></span>
            <span className="lns-muted text-xs">{o.detector}{o.confidence !== null ? ` · ${t.shadow.confidence} ${o.confidence.toFixed(2)}` : ""} · {f.time(o.lastSeen ?? o.firstSeen)} · ×{o.occurrences}</span></li>)}</ul>
            : <p className="lns-empty" data-testid="no-shadow">{t.empty.noShadow}</p>}
        </div>
      </section>
      <section className="lns-panel" aria-labelledby="lns-timeline" data-testid="timeline"><h2 id="lns-timeline" className="lns-h2">{title.timeline}</h2>
        {snap.timeline.length ? <ol className="lns-timeline">{snap.timeline.slice(0, 14).map((r, i) => <li key={i} data-kind={r.kind}>
          <time className="lns-muted text-xs" dateTime={r.at}>{f.time(r.at)}</time>
          <span>{t.timeline[r.kind] ?? r.kind}{r.source ? ` · ${t.sourceLabel[r.source] ?? r.source}` : ""}
            {r.reason ? ` · ${t.errors[r.reason] ?? r.reason}` : ""}{r.detector ? ` · ${r.detector}` : ""}</span></li>)}</ol>
          : <p className="lns-empty">{t.empty.noTimeline}</p>}
      </section>
    </div>
    {!admin && <p className="lns-muted text-xs">{t.restricted}</p>}
  </>;
}

function EnginePanel({ snap, t }: { snap: LiveSnapshot; t: LiveNetworkLabels }) {
  const e = t.engines;
  const names: Record<string, string> = { suricata: "Suricata 8.0.8", zeek: "Zeek 9.0.2" };
  return <section className="lns-panel space-y-3" aria-labelledby="lns-engines" data-testid="engine-status">
    <h2 id="lns-engines" className="lns-h2">{e.title}</h2>
    <ul className="space-y-2">{Object.entries(snap.engines).map(([name, row]) => <li key={name} className="lns-engine">
      <span>{names[name] ?? name}</span>
      <Chip tone={row.state === "ready" ? "success" : row.state === "blocked" ? "warning" : "muted"} data={row.state ?? "unknown"}>
        {row.state === "ready" ? e.ready : row.state === "blocked" ? e.blocked : row.state === "unavailable" ? e.unavailable : e.unknown}</Chip></li>)}</ul>
    <p className="lns-muted text-xs">{e.liveBlocked}</p>
    <p className="lns-label">{e.detectors}</p>
    <ul className="flex flex-wrap gap-1" data-testid="live-detectors">{snap.events.liveDetectors.filter(d => d.liveAlert).map(d =>
      <li key={d.id}><Chip tone="primary" data={d.id}>{d.id}</Chip></li>)}</ul>
    <p className="lns-muted text-xs">{e.portscanOnly}</p>
  </section>;
}

function RecordedView({ data, t, locale }: { data: Recorded | null | "error"; t: LiveNetworkLabels; locale: Locale }) {
  const f = useFormat(locale);
  const title = t.titles.recorded_demo;
  if (data === "error") return <Notice tone="warning">{t.recorded.unavailable}</Notice>;
  if (!data) return <Notice tone="info">{t.stream.connecting}</Notice>;
  const kinds: Record<string, number> = {};
  for (const run of Object.values(data.runs)) for (const [k, v] of Object.entries(run.eventKinds)) kinds[k] = (kinds[k] ?? 0) + v;
  const total = Object.values(kinds).reduce((a, b) => a + b, 0);
  const engines = Object.values(data.runs).flatMap(r => Object.entries(r.engines).map(([n, e]) => `${n} ${e.version}`));
  return <div className="space-y-4" data-testid="recorded-view">
    <Notice tone="info">{t.recorded.note}</Notice>
    <div className="lns-kpis">{[[t.recorded.runs, f.n(Object.keys(data.runs).length)], [t.recorded.events, f.n(total)],
      [t.recorded.incidents, f.n(data.incidents.length)], [t.recorded.recordedAt, data.recordedAt]].map(([l, v]) =>
      <div className="lns-kpi" key={l}><p className="lns-kpi-label">{l}</p><p className="lns-kpi-value">{v}</p><p className="lns-kpi-note">{t.recorded.integrity}</p></div>)}</div>
    <div className="lns-grid-2">
      <section className="lns-panel" aria-labelledby="rec-kinds"><h2 id="rec-kinds" className="lns-h2">{title.protocols}</h2>
        <ul className="lns-bars">{Object.entries(kinds).sort((a, b) => b[1] - a[1]).map(([k, v]) => <li key={k}><span className="lns-bar-label">{k}</span>
          <span className="lns-bar" role="meter" aria-valuemin={0} aria-valuemax={total} aria-valuenow={v} aria-label={k}><span style={{ width: `${Math.max(2, (v / total) * 100)}%` }} /></span>
          <span className="lns-bar-value">{f.n(v)}</span></li>)}</ul>
        <p className="lns-muted text-xs">{t.recorded.engine}: {[...new Set(engines)].join(" · ")}</p></section>
      <section className="lns-panel" aria-labelledby="rec-events"><h2 id="rec-events" className="lns-h2">{title.events}</h2>
        <ul className="lns-list">{data.incidents.map((i, n) => <li key={n} className="lns-event">
          <span className="flex flex-wrap items-center gap-2"><Chip tone={i.severity === "high" || i.severity === "critical" ? "danger" : "warning"}>{i.severity}</Chip>
            <span className="font-medium">{locale === "tr" ? i.titleTr : i.titleEn}</span></span>
          <span className="lns-muted text-xs">{i.detectors.join(", ")} · {i.mitre.join(", ")}</span></li>)}</ul></section>
    </div>
  </div>;
}
