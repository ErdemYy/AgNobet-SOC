import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { Notice } from "@/components/ui/primitives";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { apiFailureCode } from "@/lib/api";
import { newDevices, refreshMemory, reviewDevices, type DeviceMemory } from "@/lib/device-memory";
import { plainError } from "@/lib/error-messages";
import type { Inventory } from "@/lib/inventory";
import type { Poll } from "@/lib/shared-poll";
import { clock, day, type D, type L } from "./device-look";

/** Told once: a device leaves this notice for good when the person has seen it. Nothing here calls it an attacker. */
export function NewDeviceNotice({ memory, d, locale, onLook }: { memory: DeviceMemory | null; d: D; locale: Locale; onLook?: (id: string) => void }) {
  const { request } = useSession();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  const fresh = newDevices(memory);
  if (!fresh.length) return null;
  const here = fresh.find(r => r.current !== null);
  async function seen() {
    setBusy(true);
    const r = await reviewDevices(request, fresh.map(f => f.id));
    setBusy(false);
    setFailed(r.ok ? null : plainError(locale, apiFailureCode(r.failure), d.errors));
    refreshMemory();
  }
  return <section className="ak-fresh" role="status" data-testid="new-device">
    <Icon name="info" size={22} />
    <div><h2>{fresh.length === 1 ? d.fresh.title : fill(d.fresh.titleMany, { n: fresh.length })}</h2>
      <p>{d.fresh.note}{fresh.some(f => f.randomized) && ` ${d.fresh.noteRandom}`}{fresh.length === 1 && fresh[0]!.firstSeenAt && ` ${fill(d.fresh.first, { t: day(fresh[0]!.firstSeenAt, locale) })}.`}</p>
      {failed && <Notice tone="warning">{failed}</Notice>}
      <div className="ak-row-tools">{here && onLook && <button type="button" className="cc-button" data-variant="primary" data-testid="new-device-look" onClick={() => onLook(here.current!)}>{d.fresh.look}</button>}
        <button type="button" className="cc-button" disabled={busy} data-testid="new-device-seen" onClick={() => void seen()}>{d.fresh.seen}</button></div></div>
  </section>;
}

/** What is to be looked at, and the filter that shows it. */
export interface ToReview { fresh: number; unclear: number; alerts: number }

/** The devices this computer saw. The total of the network is unknown unless a source states it. */
export function DeviceTotal({ data, t, locale }: { data: Inventory; t: L; locale: Locale }) {
  const total = data.connected.total, devices = data.counts?.listed ?? data.sections!.networkDevices.listed;
  return <div aria-live="polite">
    <p className="ak-big" data-testid="devices-seen">{devices ? fill(t.seen, { n: devices.toLocaleString(locale) }) : t.seenNone}</p>
    <p className="ak-note" data-testid="devices-total" data-known={total !== null}>{total === null ? t.totalUnknown
      : <>{fill(t.total, { n: total.toLocaleString(locale) })}{data.connected.asOf && <small> · {fill(t.totalAt, { t: new Date(data.connected.asOf).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" }) })}</small>}</>}</p>
  </div>;
}

/** Which one is mine, is there a new one, anything to look at, how current. Five numbers, never added up. */
export function DeviceSummary({ data, poll, admin, t, d, locale, todo, onCheck }: { data: Inventory; poll: Poll<DeviceMemory>; admin: boolean; t: L; d: D; locale: Locale; todo: ToReview; onCheck: () => void }) {
  const n = data.counts;
  const list = data.sources!.router_client_list, listCurrent = list.state === "ok";
  const m = poll.data, notes = d.countNote;
  const why = !admin ? notes.admin : !m ? (poll.failed ? notes.failed : "…") : !m.settings.remember ? notes.beforeOff : !m.counts ? notes.noNetwork : null;
  const five: [keyof Omit<D["counts"], "label">, number | null, string][] = [
    ["confirmed", n && listCurrent ? n.confirmed : null, listCurrent ? notes.confirmed : notes.confirmedNone],
    ["present", n?.present ?? null, notes.present],
    ["before", why ? null : m!.counts!.seenBefore, why ?? notes.before],
    ["fresh", why || (m!.network?.learning && !m!.counts!.new) ? null : m!.counts!.new, why ?? (m!.network?.learning ? notes.learning : notes.fresh)],
    ["unclear", n?.unclear ?? null, notes.unclear],
  ];
  const checks = [todo.fresh && fill(d.review.fresh, { n: todo.fresh }), todo.unclear && fill(d.review.unclear, { n: todo.unclear }), todo.alerts && fill(d.review.alerts, { n: todo.alerts })].filter((x): x is string => !!x);
  const own = data.thisComputer;
  return <section className="ak-count">
    {data.session!.source === "lab_live" && <p className="ak-attention" data-testid="devices-lab"><Icon name="info" size={18} /><span>{t.lab}</span></p>}
    <dl className="ak-numbers" aria-label={d.counts.label} data-testid="device-counts">{five.map(([id, value, note]) => <div key={id} data-testid={`count-${id}`} data-known={value !== null}>
      <dt>{d.counts[id]}</dt><dd>{value === null ? <em>{d.unknown}</em> : value.toLocaleString(locale)}</dd><dd className="ak-numbers-note">{note}</dd></div>)}</dl>
    <dl className="ak-answers">
      <div data-testid="own-computer"><dt><Icon name="monitor" size={18} />{d.own}</dt><dd>{own?.addresses.length ? fill(d.ownNote, { a: own.addresses.map(a => a.tag).join(", ") }) : d.ownNoAddress}{own?.inClientList && ` ${d.ownListed}`}</dd></div>
      {!data.restricted && <div data-testid="to-review" data-open={checks.length > 0 || undefined}><dt><Icon name="info" size={18} />{d.review.label}</dt>
        <dd>{checks.length ? <>{checks.join(", ")} <button type="button" className="cc-link" data-testid="show-check" onClick={onCheck}>{d.review.show}</button></> : d.review.none}</dd></div>}
      {data.observedAt && <div data-testid="devices-as-of"><dt><Icon name="clock" size={18} />{fill(d.asOf, { t: clock(data.observedAt, locale) })}</dt></div>}
    </dl>
  </section>;
}
