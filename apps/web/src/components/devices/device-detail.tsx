import Link from "next/link";
import { useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { Fold } from "@/components/ui/fold";
import { Button, CONTROL, FieldShell, Notice } from "@/components/ui/primitives";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { networkLabels } from "@/i18n/device-network";
import { apiFailureCode, type ApiFailure } from "@/lib/api";
import { DEVICE_KINDS, describeDevice, refreshMemory, reliabilityOf, reviewDevices, type Description, type DeviceKind, type DeviceMemory, type DeviceRecord } from "@/lib/device-memory";
import { plainError } from "@/lib/error-messages";
import { refreshIds } from "@/lib/ids-feed";
import { shortTag } from "@/lib/inventory";
import type { Connection, LiveEvent } from "@/lib/live-network";
import { bytes, clock, day, KIND_ICON, type D, type L, type Look } from "./device-look";

/** Name, kind, note and "I know it". Only what was changed is sent, so that a second screen loses nothing. */
export function DescribeForm({ record, policy, d, locale, draft, onDraft, onDone }: { record: DeviceRecord; policy: DeviceMemory["policy"]; d: D; locale: Locale;
  /** Held by the page: turning a tablet moves this form to another place, and what was typed must survive that. */
  draft: Partial<Description>; onDraft: (next: Partial<Description>) => void; onDone?: () => void }) {
  const { request } = useSession();
  const stored: Description = { name: record.name, kind: record.kindBasis === "person" ? record.kind : null, known: record.known, note: record.note };
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState<{ ok: true } | { ok: false; text: string } | null>(null);
  const now = { ...stored, ...draft }, id = `ak-edit-${record.id}`;
  const change = Object.fromEntries(Object.entries(draft).filter(([k, v]) => v !== stored[k as keyof Description])) as Partial<Description>;
  const put = (part: Partial<Description>) => { onDraft({ ...draft, ...part }); setSaid(null); };

  async function save(e: FormEvent) {
    e.preventDefault();
    if (busy || !Object.keys(change).length) return;
    setBusy(true);
    const r = await describeDevice(request, record.id, change);
    setBusy(false);
    if (!r.ok) return setSaid({ ok: false, text: plainError(locale, apiFailureCode(r.failure as ApiFailure), d.errors) });
    // The draft stays until the next reading brings what was stored, so the old name does not flash up in between.
    setSaid({ ok: true });
    refreshMemory();
    onDone?.();
  }
  return <form className="ak-edit" data-testid="device-edit" onSubmit={e => void save(e)}>
    <FieldShell id={`${id}-name`} label={d.edit.name}><input id={`${id}-name`} className={CONTROL} value={now.name} maxLength={policy.maxName} autoComplete="off" data-testid="edit-name" onChange={e => put({ name: e.target.value })} /></FieldShell>
    <FieldShell id={`${id}-kind`} label={d.edit.kind}><select id={`${id}-kind`} className={CONTROL} value={now.kind ?? ""} data-testid="edit-kind" onChange={e => put({ kind: (e.target.value || null) as DeviceKind | null })}>
      <option value="">{d.kind.unknown}</option>{DEVICE_KINDS.map(k => <option key={k} value={k}>{d.kind[k]}</option>)}</select></FieldShell>
    <FieldShell id={`${id}-note`} label={d.edit.note} hint={fill(d.edit.left, { n: policy.maxNote })}><textarea id={`${id}-note`} rows={3} className={CONTROL} value={now.note} maxLength={policy.maxNote} data-testid="edit-note" onChange={e => put({ note: e.target.value })} /></FieldShell>
    <label className="ak-check"><input type="checkbox" checked={now.known} data-testid="edit-known" onChange={e => put({ known: e.target.checked })} /><span>{d.edit.known}</span></label>
    <p className="ak-fine">{d.detail.knownNote}</p>
    <Button type="submit" disabled={busy || !Object.keys(change).length} data-testid="edit-save">{d.edit.save}</Button>
    <div aria-live="polite">{said && (said.ok ? <p className="ak-fine" data-testid="edit-saved">{d.edit.saved}</p> : <Notice tone="warning" testId="edit-failed">{said.text}</Notice>)}</div>
  </form>;
}

export function DeviceDetail({ look, memory, t, d, locale, events, connections, draft, onDraft, onStep, onClose }: {
  look: Look; memory: DeviceMemory | null; t: L; d: D; locale: Locale; events: LiveEvent[]; connections: Connection[]; draft: Partial<Description>; onDraft: (next: Partial<Description>) => void; onStep?: (by: number) => void;
  /** Absent inside a dialog, which has its own title and way out. */ onClose?: () => void;
}) {
  const { request } = useSession();
  const { row, record } = look, x = t.detail, w = networkLabels[locale];
  const guess = row.classification?.guess ?? null;
  const ground = look.kind !== "unknown" ? `${w.confidence[look.confidence!]}: ${w.kindBasis[look.basis!]}` : row.classification?.conflict ? w.kindConflict : guess ? fill(w.guess, { kind: d.kind[guess] }) : d.kindNone;
  const [failed, setFailed] = useState<string | null>(null);
  const unclear = [row.identity.ambiguity, row.identity.conflict].filter((c): c is string => c !== null);
  const own = new Set(row.addresses.map(a => a.tag));
  const open = connections.filter(c => own.has(c.source) || own.has(c.destination));
  async function seen() {
    const r = await reviewDevices(request, [record!.id]);
    setFailed(r.ok ? null : plainError(locale, apiFailureCode(r.failure), d.errors));
    refreshMemory();
  }
  return <article className="ak-detail" data-testid="device-detail">
    {onClose && <header><h2>{look.name}</h2><button type="button" className="cc-icon-button" aria-label={t.close} onClick={onClose}><Icon name="close" /></button></header>}
    <p className="ak-device-state" data-state={row.state}><span className="ak-device-icon" aria-hidden><Icon name={KIND_ICON[look.kind]} size={22} /></span><span className="ak-device-mark" data-state={row.state} aria-hidden />{t.states[row.state]}{record?.known && <span className="ak-tag" data-tone="known">{d.detail.known}</span>}</p>
    <p className="ak-fine">{t.stateNote[row.state]}</p>
    {look.fresh && <div className="ak-attention" data-testid="detail-fresh"><Icon name="info" size={18} /><div><strong>{d.fresh.title}</strong><p>{d.fresh.note}{record?.randomized && ` ${d.fresh.noteRandom}`}</p>
      <button type="button" className="cc-button" data-testid="detail-seen" onClick={() => void seen()}>{d.fresh.seen}</button></div></div>}
    {failed && <Notice tone="warning">{failed}</Notice>}
    {unclear.map(c => <p key={c} className="ak-attention" data-tone="warning"><Icon name="alert" size={18} /><span>{x.conflict}: {Object.hasOwn(t.conflicts, c) ? t.conflicts[c] : t.conflictOther}</span></p>)}
    {row.addressChanged && <p className="ak-fine" data-testid="detail-changed">{d.detail.changed}</p>}
    {row.identity.randomized && <p className="ak-fine">{x.private}</p>}
    <dl className="ak-facts">
      <div><dt>{d.detail.kind}</dt><dd data-testid="detail-kind">{d.kind[look.kind]}<small>{ground}</small></dd></div>
      <div><dt>{d.detail.first}</dt><dd data-testid="detail-first">{record?.firstSeenAt ? <time dateTime={record.firstSeenAt}>{day(record.firstSeenAt, locale)}</time> : memory?.settings.remember ? d.unknown : d.detail.firstOff}</dd></div>
      <div><dt>{x.last}</dt><dd>{row.lastObservedAt ? <time dateTime={row.lastObservedAt}>{clock(row.lastObservedAt, locale)}</time> : x.lastUnknown}</dd></div>
      <div><dt>{d.detail.reliability}</dt><dd data-testid="detail-reliability">{d.reliability[reliabilityOf(row)]}</dd></div>
      <div><dt>{x.traffic}</dt><dd>{row.traffic ? `${bytes(row.traffic.bytes, locale)} · ${fill(x.packets, { n: row.traffic.packets.toLocaleString(locale) })}` : x.trafficNone}</dd></div>
      {row.traffic && row.traffic.sent !== null && <><div data-testid="detail-in"><dt><i className="way" data-way="in" aria-hidden>↓</i>{d.way.in}</dt><dd>{bytes(row.traffic.sent, locale)}</dd></div>
        <div data-testid="detail-out"><dt><i className="way" data-way="out" aria-hidden>↑</i>{d.way.out}</dt><dd>{bytes(row.traffic.bytes - row.traffic.sent, locale)}</dd></div></>}
      <div><dt>{d.detail.tag}</dt><dd className="font-mono">{shortTag(row)}</dd></div>
    </dl>
    <p className="ak-fine">{x.trafficNote}</p>
    {record?.note && <p className="ak-device-note" data-testid="detail-note">{record.note}</p>}
    <h3>{x.events}</h3>
    {events.length ? <ul className="ak-evidence">{events.slice(0, 5).map(e => <li key={e.id}><Link className="cc-link" href={`/threats?alert=${encodeURIComponent(e.id)}`} onClick={refreshIds}>{x.openEvents}</Link>
      <span>{e.lastSeen && clock(e.lastSeen, locale)}</span></li>)}</ul> : <p className="ak-fine">{x.noEvents}</p>}
    <Fold title={d.edit.title} testId="device-edit-fold" key={record?.id ?? "none"} open={Object.keys(draft).length > 0}>{record && memory ? <DescribeForm record={record} policy={memory.policy} d={d} locale={locale} draft={draft} onDraft={onDraft} />
      : <p className="ak-fine">{memory?.settings.remember ? d.edit.none : d.edit.off} {!memory?.settings.remember && <a className="cc-link" href="#device-memory">{d.memory.title}</a>}</p>}</Fold>
    <Fold title={d.detail.connections} aside={open.length || undefined}>{open.length ? <ul className="ak-evidence" data-testid="detail-connections">{open.slice(0, 12).map((c, i) => <li key={i}><strong>{c.protocol}{(own.has(c.destination) ? c.destinationPort : c.sourcePort) !== null && ` · ${fill(d.detail.port, { p: own.has(c.destination) ? c.destinationPort! : c.sourcePort! })}`}</strong>
      <span>{bytes(c.bytes, locale)} · {clock(c.lastSeen, locale)}</span></li>)}</ul> : <p className="ak-fine">{d.detail.noConnections}</p>}</Fold>
    <Fold title={x.sources} aside={row.evidence.length}><ul className="ak-evidence">{row.evidence.map((e, i) => <li key={i}><strong>{Object.hasOwn(t.source, e.source) ? t.source[e.source as keyof L["source"]] : t.sourceStateOther}</strong>
      <span>{t.states[e.state]}{e.observedAt && ` · ${clock(e.observedAt, locale)}`}</span></li>)}</ul></Fold>
    {row.maker && <Fold title={w.maker} testId="detail-maker"><p>{row.maker}</p><p className="ak-fine">{w.makerNote}</p></Fold>}
    <Fold title={x.addresses} aside={row.addresses.length}>{row.addresses.length ? <ul className="ak-evidence">{row.addresses.map(a => <li key={a.tag}><span className="font-mono">{a.tag}</span><span>{fill(t.version, { v: a.version })}</span></li>)}</ul> : <p className="ak-fine">—</p>}</Fold>
    {onStep && <footer><button type="button" className="cc-button" onClick={() => onStep(-1)}>{t.previous}</button><button type="button" className="cc-button" onClick={() => onStep(1)}>{t.next}</button></footer>}
  </article>;
}
