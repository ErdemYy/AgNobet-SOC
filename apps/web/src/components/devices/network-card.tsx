import { useState, type FormEvent, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { Fold } from "@/components/ui/fold";
import { Button, CONTROL, Dialog, FieldShell, Notice } from "@/components/ui/primitives";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { networkLabels, type NetworkLabels } from "@/i18n/device-network";
import { apiFailureCode } from "@/lib/api";
import { describeNetwork, PLACES, refreshMemory, type DeviceMemory, type KnownNetwork, type Place } from "@/lib/device-memory";
import { plainError } from "@/lib/error-messages";
import type { Inventory, NetworkLink } from "@/lib/inventory";
import { clock, day, type D } from "./device-look";

export const networkName = (n: Pick<KnownNetwork, "name" | "medium">, w: NetworkLabels) => n.name || w.unnamed[n.medium ?? "other"];

/** Name and place of a network, in the person's own words. */
export function NetworkEditor({ net, max, d, locale, onClose }: { net: KnownNetwork; max: number; d: D; locale: Locale; onClose: () => void }) {
  const { request } = useSession();
  const w = networkLabels[locale];
  const [name, setName] = useState(net.name);
  const [place, setPlace] = useState<Place | null>(net.place);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    const r = await describeNetwork(request, net.id, { name, place });
    setBusy(false);
    refreshMemory();
    if (r.ok) onClose(); else setFailed(plainError(locale, apiFailureCode(r.failure), { ...d.errors, ...w.errors }));
  }
  return <Dialog title={net.name ? w.rename : w.name} onClose={onClose} testId="network-editor" closeLabel={d.memory.no}>
    <form className="ak-edit" onSubmit={e => void save(e)}>
      <FieldShell id="ak-net-name" label={w.nameLabel} hint={w.nameHint}><input id="ak-net-name" className={CONTROL} value={name} maxLength={max} autoComplete="off" data-testid="network-name" onChange={e => setName(e.target.value)} /></FieldShell>
      <FieldShell id="ak-net-place" label={w.placeLabel}><select id="ak-net-place" className={CONTROL} value={place ?? ""} data-testid="network-place" onChange={e => setPlace((e.target.value || null) as Place | null)}>
        <option value="">{w.placeNone}</option>{PLACES.map(p => <option key={p} value={p}>{w.place[p]}</option>)}</select></FieldShell>
      <Button type="submit" disabled={busy || (name === net.name && place === net.place)} data-testid="network-save">{w.save}</Button>
      {failed && <Notice tone="warning">{failed}</Notice>}
    </form></Dialog>;
}

/** Which network this is and how the computer is connected to it. What is only likely says so; the rest is one layer down. */
export function NetworkCard({ data, memory, tally, d, locale, children }: {
  data: Inventory; memory: DeviceMemory | null; d: D; locale: Locale; /** How many devices were seen. */ children?: ReactNode;
  /** Of the devices listed below: new ones and ones the person described. Null while nobody can tell. */ tally: { fresh: number; described: number } | null;
}) {
  const w = networkLabels[locale], env = data.environment;
  const [editing, setEditing] = useState(false);
  const net = memory?.networks.find(n => n.current) ?? null;
  const links = env?.links ?? null;
  const main: NetworkLink | null = links?.find(l => l.watched) ?? links?.find(l => l.internet) ?? links?.find(l => l.gateway) ?? null;
  const left = data.sources?.windows_neighbors.reason === "network_changed";
  const title = net && !left ? networkName({ name: net.name, medium: main?.medium ?? net.medium }, w) : main ? w.unnamed[main.medium] : links ? w.none : data.session ? w.unnamed.other : env?.state === "unavailable" ? w.unknown : null;
  if (title === null) return null;   // nothing was read yet and nothing is monitored
  const facts = [main && w.link[main.medium], net?.place && !left && w.place[net.place]].filter((x): x is string => !!x);
  const versions = (l: NetworkLink) => w.versions[l.ipv4 && l.ipv6 ? "both" : l.ipv4 ? "four" : l.ipv6 ? "six" : "none"];
  const say = (testId: string, text: string, tone?: "warning") => <p className="ak-attention" data-testid={testId} data-tone={tone}><Icon name={tone ? "alert" : "info"} size={18} /><span>{text}</span></p>;
  return <section className="ak-network" aria-labelledby="ak-network" data-testid="network-card">
    <p className="ak-eyebrow">{w.eyebrow}</p>
    <div className="ak-network-head"><h2 id="ak-network" data-testid="network-title">{title}</h2>
      {net && !left && <button type="button" className="cc-button" data-testid="network-edit" onClick={() => setEditing(true)}>{net.name ? w.rename : w.name}</button>}</div>
    {facts.length > 0 && <p className="ak-fine" data-testid="network-facts">{facts.join(" · ")}</p>}
    {children}
    {data.state === "ready" && !left && (tally ? <p className="ak-tally" data-testid="network-tally"><span data-some={tally.fresh > 0 || undefined}>{fill(w.fresh, { n: tally.fresh.toLocaleString(locale) })}</span><span>{fill(w.described, { n: tally.described.toLocaleString(locale) })}</span></p>
      : memory && <p className="ak-fine" data-testid="network-tally-off">{memory.settings.remember ? w.learning : <a className="cc-link" href="#device-memory">{w.off}</a>}</p>)}
    {left && say("network-left", w.left, "warning")}
    {main?.hotspot && !net?.place && say("network-hotspot", w.hotspot)}
    {links?.some(l => l.sharing) && say("network-sharing", w.sharing)}
    {env?.vpn?.carries && say("network-vpn", w.vpn[env.vpn.carries])}
    {data.onlyGateway && !left && say("network-only-gateway", w.onlyGateway)}
    {env && links && <Fold title={w.more} testId="network-more">
      <ul className="ak-evidence">{links.map((l, i) => <li key={i} data-testid="network-link"><strong>{l.name ?? w.link[l.medium]}</strong>
        <span>{[l.name && w.link[l.medium], versions(l), !l.gateway && w.noGateway, l.watched && w.watched].filter(Boolean).join(" · ")}</span></li>)}</ul>
      {!env.vpn?.carries && <p className="ak-fine">{w.vpn.none}</p>}
      <h3>{w.changes}</h3>
      {env.changes.length ? <ul className="ak-evidence" data-testid="network-changes">{env.changes.map((c, i) => <li key={i}><strong>{Object.hasOwn(w.change, c.what) ? w.change[c.what] : w.changeOther}</strong><span>{day(c.at, locale)}</span></li>)}</ul> : <p className="ak-fine">{w.noChanges}</p>}
      <p className="ak-fine">{w.basis}{env.readAt && ` ${fill(w.readAt, { t: clock(env.readAt, locale) })}`}</p></Fold>}
    {editing && net && memory && <NetworkEditor net={net} max={memory.policy.maxName} d={d} locale={locale} onClose={() => setEditing(false)} />}
  </section>;
}
