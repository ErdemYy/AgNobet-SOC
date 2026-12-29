"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { KIND_ICON } from "@/components/devices/device-look";
import { SeriesChart } from "@/components/live-network/series-chart";
import { EndReason } from "@/components/ui/end-reason";
import { Icon, type AnyIcon } from "@/components/shell/icons";
import { akisLabels } from "@/i18n/akis";
import { plainAlert } from "@/i18n/alert-plain";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { deviceLabels } from "@/i18n/device-inventory";
import { homeLabels } from "@/i18n/home";
import { trialTexts } from "@/i18n/model-trials";
import { isDemoProfile } from "@/lib/data-profile";
import { useIdsStatus } from "@/lib/ids-feed";
import { DEVICE_KINDS, useInventory } from "@/lib/inventory";
import { lessonPoll } from "@/lib/lesson";
import { listAlerts, type LiveAlert } from "@/lib/live-ids";
import { atLeast, endpointsCapped, type Connection, type LiveSnapshot } from "@/lib/live-network";
import { byteParts, clockTime, wayRates } from "@/lib/monitor-state";
import { useTabletDevice } from "@/lib/tablet-device";

type H = (typeof homeLabels)["tr"];
interface Shared { snap: LiveSnapshot; locale: Locale; h: H }

const size = (n: number, locale: Locale) => { const p = byteParts(n, locale); return `${p.value} ${p.unit}`; };
const time = (iso: string, locale: Locale) => new Date(iso).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });

/** One answer of the start page. The heading says what it is about, the link leads to everything behind it. */
function Panel({ id, title, icon, href, go, aside, children }: { id: string; title: string; icon: AnyIcon; href: string; go: string; aside?: ReactNode; children: ReactNode }) {
  return <section className="hp sf" data-panel={id} data-testid={`home-${id}`} aria-labelledby={`hp-${id}`}>
    <header><h2 id={`hp-${id}`}><Icon name={icon} size={18} />{title}</h2>{aside}<Link className="ak-go" href={href}>{go}<Icon name="chevron" size={16} /></Link></header>
    {children}
  </section>;
}

function Traffic({ snap, locale, h, running, stale }: Shared & { running: boolean; stale: boolean }) {
  const a = akisLabels[locale].traffic, m = akisLabels[locale].monitor, s = snap.session, ways = wayRates(snap) !== null;
  const rate = (v: number) => `${size(v, locale)}/${m.perSecond}`;
  if (!running) return <Panel id="traffic" title={s.captureSource ? m.last : h.traffic} icon="pulse" href="/live/traffic" go={m.lastOpen}>
    {!s.captureSource ? <p className="hp-quiet" data-testid="monitor-last">{m.lastNone} {h.trafficIdle}</p>
      : <><dl className="hp-facts" data-testid="monitor-last"><div><dt>{h.lasted}</dt><dd>{clockTime(s.elapsedSeconds ?? 0)}</dd></div><div><dt>{h.packets}</dt><dd>{s.packets.toLocaleString(locale)}</dd></div>
        <div><dt>{h.volume}</dt><dd>{size(s.bytes, locale)}</dd></div><div><dt>{h.addresses}</dt><dd>{atLeast(snap.devices.count, endpointsCapped(snap.devices), locale)}</dd></div></dl>
        {s.reason && <p className="ak-fine">{m.lastWhy}: <EndReason code={s.reason} locale={locale} /></p>}</>}</Panel>;
  return <Panel id="traffic" title={h.traffic} icon="pulse" href="/live/traffic" go={m.details}>
    <SeriesChart locale={locale} points={stale ? [] : snap.traffic.series} now={snap.generatedAt} through={snap.traffic.seriesThrough} windowSeconds={snap.traffic.seriesSeconds} testId="home-chart" label={a.chart} format={rate}
      empty={stale ? m.reading.stale : m.reading.first} value={p => p.bytes} {...(ways ? { lines: [{ id: "in", label: a.inbound, mark: "↓", tone: "primary" as const, value: p => p.inboundBytes ?? 0 }, { id: "out", label: a.outbound, mark: "↑", tone: "blue" as const, value: p => p.outboundBytes ?? 0 }] } : {})} />
  </Panel>;
}

function Alerts({ locale, h, running }: { locale: Locale; h: H; running: boolean }) {
  const { request } = useSession(), m = akisLabels[locale].monitor;
  const ids = useIdsStatus(request), counts = ids.data?.counts, open = counts && !ids.failed ? counts.live.open + counts.lab_live.open : null;
  // The list is read only when the shared status says that the number of open alerts changed.
  const [waiting, setWaiting] = useState<LiveAlert[]>([]), live = counts?.live.open ?? 0, lab = counts?.lab_live.open ?? 0;
  useEffect(() => {
    const stop = new AbortController();
    void Promise.all([...(live ? ["live" as const] : []), ...(lab ? ["lab_live" as const] : [])].map(s => listAlerts(request, s, stop.signal))).then(pages => {
      if (!stop.signal.aborted) setWaiting(pages.flatMap(p => (p.ok ? p.data.items : [])).filter(a => a.status === "new" || a.status === "acknowledged"));
    });
    return () => stop.abort();
  }, [request, live, lab]);
  const news = [...waiting].sort((a, b) => b.lastSeen.localeCompare(a.lastSeen)).slice(0, 3);
  return <Panel id="alerts" title={h.alerts} icon="shield" href="/threats" go={h.all} aside={open ? <b className="hp-count" data-tone="warning">{open.toLocaleString(locale)}</b> : undefined}>
    {open === null ? <p className="hp-quiet">{ids.failed ? m.alarmUnknown : "…"}</p>
      : !news.length ? <p className="hp-quiet">{open ? fill(open === 1 ? m.alarmOne : m.alarmMany, { n: open }) : `${running ? m.noAlarm : h.alertsNone} ${h.notSafe}`}</p>
      : <ul className="hp-rows">{news.map(e => <li key={e.id}><Link href={`/threats?alert=${encodeURIComponent(e.id)}`}><Icon name="alert" size={18} className="hp-warn" /><span><strong>{plainAlert(e.attackType, locale).happened}</strong>
        <small>{h.severity[e.severity]} · {h.source[e.source]} · {time(e.lastSeen, locale)}</small></span></Link></li>)}</ul>}
  </Panel>;
}

/** The service behind a port, for the few that everybody meets. Any other port is told as its number. */
const portName = (c: Connection, h: H): string => {
  const known = [c.destinationPort, c.sourcePort].find(p => p !== null && Object.hasOwn(h.service, String(p)));
  return known ? h.service[String(known)]! : c.destinationPort === null ? h.otherService : fill(h.port, { p: Math.min(c.destinationPort, c.sourcePort ?? c.destinationPort) });
};

function Moves({ snap, locale, h }: Shared) {
  const items = [...snap.connections.items].sort((a, b) => b.lastSeen.localeCompare(a.lastSeen)).slice(0, 5), a = akisLabels[locale].traffic;
  const known = new Map((snap.devices.items ?? []).map(d => [d.tag, d]));
  /** Where the other end is, only when the table of addresses still says so. */
  const place = (c: Connection) => { const ends = [known.get(c.source), known.get(c.destination)];
    return ends.some(d => d?.addressClass === "public") ? "internet" : ends.every(d => d && ["private", "link_local"].includes(d.addressClass)) ? "local" : null; };
  return <Panel id="moves" title={h.moves} icon="flow" href="/live/traffic" go={h.all}>
    {snap.connections.restricted ? snap.protocols.length === 0 ? <p className="hp-quiet">{h.movesNone}</p>
      : <ul className="hp-bars">{snap.protocols.slice(0, 5).map(p => <li key={p.protocol}><span>{p.protocol}</span><i aria-hidden><i style={{ width: `${Math.max(2, p.share * 100)}%` }} /></i><b>{p.share.toLocaleString(locale, { style: "percent" })}</b></li>)}</ul>
      : !items.length ? <p className="hp-quiet">{h.movesNone}</p>
      : <ul className="hp-rows" aria-label={a.tabs.flows}>{items.map((c, i) => { const at = place(c); return <li key={i}><div><Icon name={at === "internet" ? "globe" : "node"} size={18} /><span><strong>{portName(c, h)}</strong>
        <small>{at ? `${h.place[at]} · ` : ""}{c.protocol}</small></span><span className="hp-right">{size(c.bytes, locale)}<small>{time(c.lastSeen, locale)}</small></span></div></li>; })}</ul>}
  </Panel>;
}

function Devices({ locale, h }: { locale: Locale; h: H }) {
  const { request } = useSession(), { data, failed } = useInventory(request), d = deviceLabels[locale], t = akisLabels[locale].devices;
  const rows = data?.sections?.networkDevices, items = rows?.items ?? [];
  const kindOf = (r: (typeof items)[number]) => r.classification?.kind ?? (r.roles.includes("gateway") ? "router" : "unknown");
  const kinds = [...DEVICE_KINDS, "unknown" as const].map(k => ({ k, n: items.filter(r => kindOf(r) === k).length })).filter(x => x.n > 0);
  return <Panel id="devices" title={h.devices} icon="topology" href="/devices" go={h.map}>
    {failed || !data || data.state !== "ready" || !rows ? <p className="hp-quiet">{failed || data?.state === "unavailable" ? t.failed : t.waiting}</p>
      : <><p className="hp-big"><b>{rows.listed.toLocaleString(locale)}</b> {h.observed}</p>
        {kinds.length > 0 && <ul className="hp-kinds">{kinds.map(({ k, n }) => <li key={k} title={d.kind[k]}><Icon name={KIND_ICON[k]} size={18} /><span className="sr-only">{d.kind[k]}: </span>{n}</li>)}</ul>}
        <p className="ak-fine">{data.connected.total === null ? t.totalUnknown : fill(t.total, { n: data.connected.total.toLocaleString(locale) })}</p></>}
  </Panel>;
}

/** Which model runs. Scores stay on the page of the models; a tablet and an analyst are only told where they are. */
function Ai({ locale, h, admin }: { locale: Locale; h: H; admin: boolean }) {
  const { request } = useSession(), tablet = useTabletDevice(), may = admin && !tablet && !isDemoProfile();
  const { data, failed } = lessonPoll.usePoll(request, may), names = trialTexts[locale].models;
  const a = data?.run?.addresses[0];
  return <Panel id="ai" title={h.ai} icon="spark" href="/ml" go={h.open}>
    <p className="hp-note">{h.aiNote}</p>
    {!may ? <p className="hp-quiet">{h.aiAdmin}</p> : failed || !data ? <p className="hp-quiet">{failed ? h.aiUnread : "…"}</p>
      : <ul className="hp-models">{data.models.map(m => { const line = a?.lines.find(l => l.id === m.id), phase = line?.phase ?? null, over = phase === "current" && line!.points.at(-1)!.over;
        return <li key={m.id} data-on={phase === "current" || undefined}><i className="hp-dot" aria-hidden data-tone={over ? "over" : phase === "current" ? "on" : undefined} /><span>{names[m.family][0]}</span><small>{m.reason ? h.aiOff : !data.run ? h.aiReady : phase === "current" ? (over ? h.aiOver : h.aiUnder) : phase === "failed" ? h.aiFailed : h.aiWarming}</small></li>; })}</ul>}
  </Panel>;
}

/** Below the button: what happens on the network, in five short answers. While nothing is monitored only three have something to say. */
export function HomePanels({ snap, locale, running, stale, admin }: { snap: LiveSnapshot; locale: Locale; running: boolean; stale: boolean; admin: boolean }) {
  const h = homeLabels[locale], shared = { snap, locale, h };
  return <div className="hp-grid" data-running={running || undefined} data-testid="home-panels">
    <Traffic {...shared} running={running} stale={stale} /><Alerts locale={locale} h={h} running={running} />
    {running && <><Moves {...shared} /><Devices locale={locale} h={h} /></>}
    <Ai locale={locale} h={h} admin={admin} />
  </div>;
}
