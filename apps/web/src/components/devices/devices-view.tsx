"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { useCompact, useNarrow } from "@/components/ui/fold";
import { Dialog, Notice } from "@/components/ui/primitives";
import { akisLabels } from "@/i18n/akis";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { deviceLabels } from "@/i18n/device-inventory";
import { networkLabels } from "@/i18n/device-network";
import { DEVICE_KINDS, isDescribed, recordOf, refreshMemory, reliabilityOf, useDeviceMemory, type Description, type DeviceKind, type DeviceMemory } from "@/lib/device-memory";
import { DEVICE_STATES, refreshInventory, useInventory, type Inventory } from "@/lib/inventory";
import { useLiveFeed } from "@/lib/live-feed";
import { atLeast, endpointsCapped, type Connection, type LiveEvent } from "@/lib/live-network";
import { fold } from "@/lib/navigation";
import type { Poll } from "@/lib/shared-poll";
import { DeviceDetail } from "./device-detail";
import { bytes, clock, KIND_ICON, lookOf, SECTION, type D, type Growth, type L, type Look, type ViewId } from "./device-look";
import { DeviceMap } from "./device-map";
import type { GroupBy } from "./map-layout";
import { DeviceSummary, DeviceTotal, NewDeviceNotice } from "./device-summary";
import { MemoryPanel } from "./memory-panel";
import { NetworkCard } from "./network-card";
import { SourcePanel } from "./source-panel";

type Sort = "state" | "name" | "traffic" | "seen";
type Filter = "all" | "new" | "known" | "unfamiliar" | "check" | "traffic" | "noKind" | DeviceKind;
const toCheck = (l: Look) => l.fresh || l.alerts > 0 || reliabilityOf(l.row) === "unclear";
const FILTERS: Record<Exclude<Filter, DeviceKind>, (l: Look) => boolean> = {
  all: () => true, new: l => l.fresh, known: l => !!l.record?.known, unfamiliar: l => !l.record?.known, check: toCheck, traffic: l => l.row.traffic !== null, noKind: l => l.kind === "unknown",
};
const passes = (f: Filter, l: Look) => ((DEVICE_KINDS as readonly string[]).includes(f) ? l.kind === f : FILTERS[f as keyof typeof FILTERS](l));

export function DevicesView({ locale }: { locale: Locale }) {
  const t = akisLabels[locale].devices, d = deviceLabels[locale];
  const { request, expire, isAdmin } = useSession();
  const { data, failed, stale, readAt } = useInventory(request);
  const memory = useDeviceMemory(request, isAdmin);
  const { snap } = useLiveFeed({ request, expire });
  // A session that begins or ends changes the list at once; the shared feed says so before the next regular read.
  const session = snap?.session.state;
  useEffect(() => { if (session) { refreshInventory(); refreshMemory(); } }, [session]);
  const last = snap && snap.mode === "idle" && snap.session.captureSource ? atLeast(snap.devices.count, endpointsCapped(snap.devices), locale) : null;
  const ready = !failed && data?.state === "ready";
  return <div className="ak-devices" data-testid="devices" data-state={failed ? "failed" : data?.state ?? "loading"} data-stale={stale || undefined}>
    {!failed && data && !ready && <NetworkCard data={data} memory={memory.data} tally={null} d={d} locale={locale} />}
    {failed ? <Notice tone="warning" testId="devices-failed">{t.failed}</Notice>
      : !data || data.state === "waiting" ? <Empty title={t.waiting} testId="devices-waiting" />
      : data.state === "unavailable" ? <Notice tone="warning" testId="devices-unavailable">{t.unavailable}</Notice>
      : data.state === "idle" ? <Empty title={t.idle} testId="devices-idle"><p>{t.idleBody} {last && fill(t.idleLast, { n: last })}</p><Link className="cc-button" href="/live">{t.start}</Link></Empty>
      : <>{stale && readAt !== null && <Notice tone="warning" testId="devices-stale"><strong>{d.staleTitle}</strong> {fill(d.stale, { t: clock(readAt, locale) })}</Notice>}
        <Ready key={data.session!.id} data={data} memory={memory} stale={stale} admin={isAdmin} t={t} d={d} locale={locale} events={snap?.events.items ?? []} connections={snap?.connections.items ?? []} /></>}
    {isAdmin && !ready && <NewDeviceNotice memory={memory.data} d={d} locale={locale} />}
    {isAdmin && <MemoryPanel poll={memory} sourcesOn={!!data?.access.enabled} d={d} locale={locale} />}
    <SourcePanel data={failed ? null : data} admin={isAdmin} t={t} locale={locale} />
  </div>;
}

function Empty({ title, testId, children }: { title: string; testId: string; children?: React.ReactNode }) {
  return <section className="ak-void" data-testid={testId}><span aria-hidden><Icon name="topology" size={34} /></span><h2>{title}</h2>{children}</section>;
}

/** Rows whose traffic with this computer grew between the last two readings: the only thing on the map that moves. */
function useGrowth(data: Inventory): ReadonlyMap<string, Growth> {
  const read = (): ReadonlyMap<string, Growth> => new Map([data.sections!.networkDevices, data.sections!.internetEndpoints].flatMap(s => s.items ?? []).map(r => [r.id, { all: r.traffic?.bytes ?? 0, toUs: r.traffic ? r.traffic.sent : 0 }]));
  const [last, setLast] = useState<{ at: string | null; seen: ReadonlyMap<string, Growth>; grew: ReadonlyMap<string, Growth> }>(() => ({ at: data.observedAt, seen: read(), grew: new Map() }));
  if (last.at !== data.observedAt) {
    const seen = read();
    setLast({ at: data.observedAt, seen, grew: new Map([...seen].flatMap(([id, n]) => {
      const was = last.seen.get(id);
      return was && n.all > was.all ? [[id, { all: n.all - was.all, toUs: n.toUs === null || was.toUs === null ? null : Math.max(0, n.toUs - was.toUs) }] as const] : [];
    })) });
  }
  return last.grew;
}
const NOTHING: ReadonlyMap<string, Growth> = new Map(), NO_DRAFT: Partial<Description> = {};

/** Remounted for every capture session: nothing chosen or typed for one network is carried to the next. */
function Ready({ data, memory, stale, admin, t, d, locale, events, connections }: {
  data: Inventory; memory: Poll<DeviceMemory>; stale: boolean; admin: boolean; t: L; d: D; locale: Locale; events: LiveEvent[]; connections: Connection[];
}) {
  const [view, setView] = useState<ViewId>("devices");
  const [form, setForm] = useState<"map" | "list">("map");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [by, setBy] = useState<GroupBy>("kind");
  const [sort, setSort] = useState<Sort>("state");
  const [chosen, setChosen] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ of: string; part: Partial<Description> } | null>(null);
  const compact = useCompact(), narrow = useNarrow();
  const grew = useGrowth(data);
  const sections = data.sections!, section = sections[SECTION[view]];
  // Alerts name their source with the tag that the capture's own table uses; the same tag names the device's address.
  const alertsOf = (l: { row: Look["row"] }) => events.filter(e => e.sourceEndpoint && l.row.addresses.some(a => e.sourceEndpoint!.includes(a.tag)));
  const devices = useMemo(() => (sections.networkDevices.items ?? []).map(r => lookOf(r, recordOf(memory.data, r),
    events.filter(e => e.sourceEndpoint && r.addresses.some(a => e.sourceEndpoint!.includes(a.tag))).length, t, "devices")), [sections, memory.data, events, t]);
  const items = useMemo(() => {
    const q = fold(query.trim());
    const all = view === "devices" ? devices : (section.items ?? []).map(r => lookOf(r, null, 0, t, view));
    return all.filter(l => (view !== "devices" || passes(filter, l)) && (!q || fold(`${l.name} ${d.kind[l.kind]} ${l.record?.note ?? ""} ${t.states[l.row.state]} ${l.row.id} ${l.row.addresses.map(a => a.tag).join(" ")}`).includes(q)))
      .sort((a, b) => Number(b.row.roles.includes("gateway")) - Number(a.row.roles.includes("gateway"))
        || (sort === "name" ? a.name.localeCompare(b.name, locale) : sort === "traffic" ? (b.row.traffic?.bytes ?? -1) - (a.row.traffic?.bytes ?? -1) : sort === "seen" ? (b.row.lastObservedAt ?? "").localeCompare(a.row.lastObservedAt ?? "") : 0)
        || DEVICE_STATES.indexOf(a.row.state) - DEVICE_STATES.indexOf(b.row.state) || a.row.id.localeCompare(b.row.id));
  }, [section.items, devices, query, filter, sort, t, d, view, locale]);
  // The map keeps every device in its place while the search lights up what it found.
  const mapped = useMemo(() => devices.filter(l => passes(filter, l)), [devices, filter]);
  const net = useMemo(() => (sections.internetEndpoints.items ?? []).map(r => lookOf(r, null, 0, t, "internet")), [sections, t]);
  const found = useMemo(() => (query.trim() ? new Set(items.map(l => l.row.id)) : null), [query, items]);
  // A record that has left the list is no longer shown as chosen.
  const look = items.find(l => l.row.id === chosen) ?? (view === "devices" && form === "map" ? net.find(l => l.row.id === chosen) : null) ?? null;
  const step = (by: number) => { const i = items.findIndex(l => l.row.id === look?.row.id); setChosen(items[(i + by + items.length) % items.length]!.row.id); };
  const go = (next: ViewId, f: Filter = "all", id: string | null = null) => { setView(next); setFilter(f); setQuery(""); setChosen(id); };
  const showMap = view === "devices" && form === "map" && items.length > 0;
  const detail = (onClose?: () => void) => look && <DeviceDetail key={look.row.id} look={look} memory={memory.data} t={t} d={d} locale={locale} events={alertsOf(look)} connections={connections} draft={draft?.of === look.row.id ? draft.part : NO_DRAFT} onDraft={part => setDraft({ of: look.row.id, part })} {...(onClose ? { onClose } : {})} {...(items.length > 1 ? { onStep: step } : {})} />;
  // Counted over the rows below, one record once. While a network is being learned nobody can say what is new.
  const records = new Map(devices.flatMap(l => (l.record ? [[l.record.id, l.record] as const] : []))), m = memory.data;
  const tally = m?.settings.remember && m.counts && (!m.network?.learning || m.counts.new > 0)
    ? { fresh: [...records.values()].filter(r => r.review === "new").length, described: [...records.values()].filter(r => r.review !== "new" && isDescribed(r)).length } : null;
  const tools = <div className="nm-view">
    <label className="ak-filter"><span>{d.groupBy.label}</span><select value={by} data-testid="devices-group" onChange={e => setBy(e.target.value as GroupBy)}>{(["kind", "state"] as const).map(b => <option key={b} value={b}>{d.groupBy[b]}</option>)}</select></label>
          {form === "list" && <label className="ak-filter"><span>{d.sort.label}</span><select value={sort} data-testid="devices-sort" onChange={e => setSort(e.target.value as Sort)}>{(["state", "name", "traffic", "seen"] as const).map(s => <option key={s} value={s}>{d.sort[s]}</option>)}</select></label>}
    <div role="group" aria-label={t.viewAs} className="ak-segment">{(["map", "list"] as const).map(f =>
      <button key={f} type="button" aria-pressed={form === f} data-testid={`devices-as-${f}`} onClick={() => setForm(f)}>{t[f]}</button>)}</div></div>;
  const kinds = DEVICE_KINDS.filter(k => devices.some(l => l.kind === k));

  return <>
    {admin && <NewDeviceNotice memory={memory.data} d={d} locale={locale} onLook={id => go("devices", "all", id)} />}
    <div className="ak-top-two">
      <NetworkCard data={data} memory={memory.data} tally={tally} d={d} locale={locale}><DeviceTotal data={data} t={t} locale={locale} /></NetworkCard>
      <DeviceSummary data={data} poll={memory} admin={admin} t={t} d={d} locale={locale} onCheck={() => go("devices", "check")}
      todo={{ fresh: devices.filter(l => l.fresh).length, unclear: devices.filter(l => reliabilityOf(l.row) === "unclear").length, alerts: devices.filter(l => l.alerts > 0).length }} /></div>

    <div className="ak-bar">
      <div role="tablist" className="ak-segment" aria-label={t.sources}>{(Object.keys(SECTION) as ViewId[]).filter(v => v !== "other" || sections.otherNetworks.listed > 0).map(v =>
        <button key={v} type="button" role="tab" aria-selected={view === v} data-testid={`devices-view-${v}`} onClick={() => go(v)}>{t.views[v]} <small>{sections[SECTION[v]].listed.toLocaleString(locale)}</small></button>)}</div>
      {!data.restricted && (section.items?.length ?? 0) > 0 && <>
        <label className="ak-find"><Icon name="search" size={16} /><span className="sr-only">{t.search}</span>
          <input type="search" value={query} placeholder={t.search} data-testid="devices-search" onChange={e => setQuery(e.target.value)} /></label>
        {view === "devices" && <>
          <label className="ak-filter"><span>{d.filter.label}</span><select value={filter} data-testid="devices-filter" onChange={e => setFilter(e.target.value as Filter)}>
            <option value="all">{d.filter.all}</option>
            <optgroup label={d.filter.state}>{(["check", "traffic", ...(memory.data?.settings.remember ? ["new", "known", "unfamiliar"] as const : [])] as const).map(f => <option key={f} value={f}>{d.filter[f]}</option>)}</optgroup>
            <optgroup label={d.filter.kind}>{kinds.map(k => <option key={k} value={k}>{d.kind[k]}</option>)}<option value="noKind">{d.filter.noKind}</option></optgroup></select></label></>}</>}
    </div>
    {view !== "devices" && <p className="ak-fine">{t.viewNote[view]}</p>}
    {section.left > 0 && <p className="ak-attention" data-testid="devices-limit"><Icon name="info" size={18} /><span>{fill(t.limit, { n: data.limits.itemsPerSection.toLocaleString(locale), left: section.left.toLocaleString(locale) })}</span></p>}

    {data.restricted ? <div data-testid="devices-restricted"><p className="ak-fine">{t.restricted}</p>
        <dl className="ak-facts">{DEVICE_STATES.filter(s => section.byState[s]).map(s => <div key={s}><dt>{t.states[s]}</dt><dd>{section.byState[s]!.toLocaleString(locale)}</dd></div>)}</dl></div>
      : items.length === 0 ? <div className="ak-empty" data-testid="devices-empty"><p>{query ? t.noMatch : filter !== "all" ? d.noFilter : t.none}</p>
        {(query || filter !== "all") && <button type="button" className="cc-button" onClick={() => go(view)}>{d.clear}</button>}</div>
      : showMap ? <DeviceMap key={narrow ? "narrow" : "wide"} items={mapped} internet={net} more={sections.internetEndpoints.listed} matches={found} live={stale ? NOTHING : grew} by={by} t={t} d={d} locale={locale} chosen={look?.row.id ?? null} onChoose={setChosen} shape={narrow ? "narrow" : "wide"} tools={tools}>
          {!compact && detail(() => setChosen(null))}</DeviceMap>
      : <div className="ak-master" data-detail={!!look || undefined}>
          <div>{view === "devices" && tools}<List items={items} t={t} d={d} locale={locale} chosen={look?.row.id ?? null} onChoose={setChosen} by={view === "devices" ? by : null} /></div>
          {!compact && <aside className="ak-side">{detail(() => setChosen(null)) ?? <p className="ak-empty">{t.pick}</p>}</aside>}
        </div>}
    {compact && look && <Dialog title={look.name} closeLabel={t.close} testId="device-sheet" size="wide" onClose={() => setChosen(null)}>{detail()}</Dialog>}
  </>;
}

function List({ items, t, d, locale, chosen, onChoose, by }: { items: Look[]; t: L; d: D; locale: Locale; chosen: string | null; onChoose: (id: string | null) => void; by: GroupBy | null }) {
  const row = (l: Look) => <li key={l.row.id} data-testid="device-row" data-state={l.row.state}>
    <button type="button" className="ak-device" aria-pressed={chosen === l.row.id} onClick={() => onChoose(chosen === l.row.id ? null : l.row.id)}>
      <span className="ak-device-icon" aria-hidden><Icon name={by ? KIND_ICON[l.kind] : "globe"} size={20} /></span>
      <span><strong>{l.name}{l.fresh && <span className="ak-tag">{d.fresh.tag}</span>}{l.record?.known && <span className="ak-tag" data-tone="known">{d.detail.known}</span>}</strong>
        <small><span className="ak-device-mark" data-state={l.row.state} aria-hidden />{t.states[l.row.state]}{l.kind !== "unknown" && ` · ${d.kind[l.kind]}${l.confidence === "probable" ? ` (${networkLabels[locale].probable})` : ""}`}{l.alerts > 0 && ` · ${t.detail.events}: ${l.alerts}`}</small></span>
      <span className="ak-device-traffic">{l.row.traffic ? bytes(l.row.traffic.bytes, locale) : t.detail.trafficNone}</span></button></li>;
  if (!by) return <ul className="ak-device-list" data-testid="device-list">{items.map(row)}</ul>;
  const parts = (by === "kind" ? [...DEVICE_KINDS, "unknown" as const].map(id => ({ id, name: d.kind[id], of: items.filter(l => l.kind === id) })) : DEVICE_STATES.map(id => ({ id, name: t.groups[id], of: items.filter(l => l.row.state === id) }))).filter(p => p.of.length > 0);
  return <div data-testid="device-list">{parts.map(p => <section key={p.id} aria-label={p.name}>
    <h3 className="ak-group">{p.name} <small>{p.of.length}</small></h3>
    <ul className="ak-device-list">{p.of.map(row)}</ul></section>)}</div>;
}
