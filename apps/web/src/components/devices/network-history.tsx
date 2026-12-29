import { useState } from "react";

import { Fold } from "@/components/ui/fold";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { networkLabels } from "@/i18n/device-network";
import type { DeviceMemory, KnownNetwork } from "@/lib/device-memory";
import { day, type D } from "./device-look";
import { NetworkEditor, networkName } from "./network-card";

const FIRST = 8;

/** The networks on record, each with devices of its own, and what was told about them. */
export function NetworkHistory({ data, tablet, busy, d, locale, onForget }: { data: DeviceMemory; tablet: boolean; busy: boolean; d: D; locale: Locale; onForget: (net: KnownNetwork) => void }) {
  const w = networkLabels[locale];
  const [editing, setEditing] = useState<string | null>(null);
  const [every, setEvery] = useState(false);
  const edited = data.networks.find(n => n.id === editing);
  const events = every ? data.events : data.events.slice(0, FIRST), open = data.events.filter(e => !e.seenAt).length;
  const nameOf = (id: string) => { const n = data.networks.find(x => x.id === id); return n ? networkName(n, w) : w.gone; };
  const deviceOf = (id: string) => { const r = data.items.find(i => i.id === id); return r ? r.name || `${d.nameless} ${r.id.slice(-4).toUpperCase()}` : w.gone; };
  return <>
    <Fold title={w.history} aside={open ? `${open} ${w.open}` : data.events.length || undefined} testId="event-history">
      {events.length ? <ul className="ak-evidence">{events.map(e => <li key={e.id} data-testid="event-row" data-open={!e.seenAt || undefined}><strong>{fill(w.event[e.kind], { n: e.count.toLocaleString(locale) })}</strong>
        <span>{nameOf(e.network)} · {day(e.at, locale)}{e.kind === "new_devices" && <> · {e.seenAt ? w.seen : w.open}{!e.told && ` · ${w.silent}`}{e.private > 0 && ` · ${fill(w.private, { n: e.private })}`}
          {e.devices.length > 0 && <small>{e.devices.slice(0, 5).map(deviceOf).join(", ")}{e.devices.length > 5 && ` +${e.devices.length - 5}`}</small>}</>}</span></li>)}</ul> : <p className="ak-fine">{w.historyNone}</p>}
      {data.events.length > events.length && <button type="button" className="cc-button" onClick={() => setEvery(true)}>{fill(d.memory.more, { n: data.events.length - events.length })}</button>}
      <p className="ak-fine">{fill(w.historyNote, { n: data.policy.keepEventsDays })}</p></Fold>
    {data.networks.length > 0 && <Fold title={w.networks} aside={data.networks.length} testId="known-networks">
      <p className="ak-fine">{w.networksNote}</p>
      <ul className="ak-remembered" data-plain>{data.networks.map(n => <li key={n.id} data-testid="network-row">
        <span><strong>{networkName(n, w)}</strong><small>{[n.place && w.place[n.place], fill(w.networkDevices, { n: n.devices.toLocaleString(locale) }), n.current ? w.current : n.lastSeenAt && fill(d.memory.last, { t: day(n.lastSeenAt, locale) })].filter(Boolean).join(" · ")}</small></span>
        <span className="ak-row-tools"><button type="button" className="cc-button" data-testid="network-row-edit" onClick={() => setEditing(n.id)}>{d.memory.open}</button>
          {!tablet && <button type="button" className="cc-button" data-testid="network-forget" disabled={busy} onClick={() => onForget(n)}>{w.forgetNetwork}</button>}</span></li>)}</ul></Fold>}
    {edited && <NetworkEditor net={edited} max={data.policy.maxName} d={d} locale={locale} onClose={() => setEditing(null)} />}
  </>;
}
