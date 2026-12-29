"use client";

import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Icon } from "@/components/shell/icons";
import { Fold } from "@/components/ui/fold";
import { Button, Dialog, Notice } from "@/components/ui/primitives";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import { networkLabels } from "@/i18n/device-network";
import { apiFailureCode, type ApiResult } from "@/lib/api";
import { forgetDevice, forgetNetwork, MEMORY_ACKNOWLEDGEMENTS, refreshMemory, setMemory, type Description, type DeviceMemory, type DeviceRecord, type KnownNetwork } from "@/lib/device-memory";
import type { Poll } from "@/lib/shared-poll";
import { plainError } from "@/lib/error-messages";
import { useTabletDevice } from "@/lib/tablet-device";
import { DescribeForm } from "./device-detail";
import { day, KIND_ICON, type D } from "./device-look";
import { networkName } from "./network-card";
import { NetworkHistory } from "./network-history";

const FIRST = 8;

/** The switch of the device memory, what it holds and how it is deleted. Turning it on, pausing and deleting stay on the PC. */
export function MemoryPanel({ poll, sourcesOn, d, locale }: { poll: Poll<DeviceMemory>; sourcesOn: boolean; d: D; locale: Locale }) {
  const { request } = useSession();
  const tablet = useTabletDevice();
  const [acks, setAcks] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ tone: "info" | "warning"; text: string } | null>(null);
  const [asking, setAsking] = useState<"all" | DeviceRecord | null>(null);
  const [leaving, setLeaving] = useState<KnownNetwork | null>(null);
  const [editing, setEditing] = useState<{ id: string; draft: Partial<Description> } | null>(null);
  const [every, setEvery] = useState(false);
  const m = d.memory, w = networkLabels[locale], data = poll.data;
  const remember = data?.settings.remember ?? false;

  async function send(call: Promise<ApiResult<unknown>>, done: string) {
    setBusy(true); setNote(null);
    const r = await call;
    setBusy(false);
    setNote(r.ok ? { tone: "info", text: done } : { tone: "warning", text: plainError(locale, apiFailureCode(r.failure), { ...d.errors, ...w.errors }) });
    if (r.ok) setAcks({});
    refreshMemory();
  }
  const rows = data ? (every ? data.items : data.items.slice(0, FIRST)) : [];
  const edited = data?.items.find(i => i.id === editing?.id) ?? null;

  return <section className="ak-block" id="device-memory" aria-labelledby="ak-memory" data-testid="device-memory" data-state={data ? remember ? "on" : "off" : poll.failed ? "failed" : "loading"}>
    <h2 id="ak-memory">{m.title}{data && <span className="ak-tag" data-tone={remember ? "known" : "quiet"}>{remember ? m.on : m.off}</span>}</h2>
    <p className="ak-fine">{m.lead} {m.private}</p>
    {poll.failed && <Notice tone="warning" testId="memory-failed">{m.failed}</Notice>}
    {data?.damaged && <Notice tone="warning" testId="memory-damaged">{m.damaged}</Notice>}
    {remember && data?.network?.learning && <p className="ak-attention" data-testid="memory-learning"><Icon name="info" size={18} /><span>{m.learning}</span></p>}
    {remember && !sourcesOn && <p className="ak-attention" data-testid="memory-needs"><Icon name="info" size={18} /><span>{m.needs}</span></p>}
    {data && !remember && (tablet ? <p className="ak-fine" data-testid="memory-computer">{m.computer}</p> : <fieldset className="ak-checks" disabled={busy}><legend className="sr-only">{m.enable}</legend>
      {MEMORY_ACKNOWLEDGEMENTS.map(a => <label key={a}><input type="checkbox" checked={!!acks[a]} data-testid={`memory-ack-${a}`} onChange={e => setAcks(s => ({ ...s, [a]: e.target.checked }))} /><span>{m.acks[a]}</span></label>)}
      <Button disabled={busy || !MEMORY_ACKNOWLEDGEMENTS.every(a => acks[a])} data-testid="memory-enable" onClick={() => void send(setMemory(request, true, true, true), m.enabled)}>{m.enable}</Button></fieldset>)}
    {data && remember && (tablet ? <p className="ak-fine" data-testid="memory-computer">{m.computer}</p> : <div className="ak-memory-switch">
      <label className="ak-check"><input type="checkbox" checked={data.settings.notify} disabled={busy} data-testid="memory-notify" onChange={e => void send(setMemory(request, true, e.target.checked, false), e.target.checked ? m.notifyOn : m.notifyOff)} /><span>{m.notify}</span></label>
      <Button variant="secondary" disabled={busy} data-testid="memory-pause" onClick={() => void send(setMemory(request, false, data.settings.notify, false), m.paused)}>{m.pause}</Button></div>)}
    <div aria-live="polite">{note && <Notice tone={note.tone} testId="memory-note">{note.text}</Notice>}</div>
    {data && (remember || data.items.length > 0) && <Fold title={m.past} aside={data.items.length} testId="memory-past">
      {data.items.length === 0 ? <p className="ak-fine">{m.pastNone}</p> : <ul className="ak-remembered">{rows.map(r => <li key={r.id} data-testid="memory-row">
        <span className="ak-device-icon" aria-hidden><Icon name={KIND_ICON[r.kind ?? "unknown"]} size={20} /></span>
        <span><strong>{r.name || d.nameless} <span className="font-mono">{r.id.slice(-4).toUpperCase()}</span></strong>
          <small>{r.thisNetwork === null ? "" : `${r.thisNetwork ? m.here : m.elsewhere} · `}{r.present ? m.present : r.lastSeenAt ? fill(m.last, { t: day(r.lastSeenAt, locale) }) : d.unknown} · {fill(m.until, { t: new Date(r.forgottenAfter).toLocaleDateString(locale) })}</small></span>
        <span className="ak-row-tools"><button type="button" className="cc-button" data-testid="memory-edit" onClick={() => setEditing({ id: r.id, draft: {} })}>{m.open}</button>
          {!tablet && <button type="button" className="cc-button" data-testid="memory-forget" disabled={busy} onClick={() => setAsking(r)}>{m.forget}</button>}</span></li>)}</ul>}
      {data.items.length > rows.length && <button type="button" className="cc-button" onClick={() => setEvery(true)}>{fill(m.more, { n: data.items.length - rows.length })}</button>}
      {!tablet && data.items.length > 0 && <Button variant="danger" disabled={busy} data-testid="memory-forget-all" onClick={() => setAsking("all")}>{m.forgetAll}</Button>}
    </Fold>}
    {data && (remember || data.networks.length > 0) && <NetworkHistory data={data} tablet={tablet} busy={busy} d={d} locale={locale} onForget={setLeaving} />}
    {data && <p className="ak-fine" data-testid="memory-keep">{fill(m.keep, { a: data.policy.keepDays, b: data.policy.keepRandomizedDays, c: data.policy.keepDescribedDays })}</p>}
    {asking && <Dialog title={asking === "all" ? m.forgetAll : m.forget} onClose={() => setAsking(null)} testId="memory-confirm">
      <p>{asking === "all" ? m.forgetAllAsk : `${asking.name || d.nameless}: ${m.forgetAsk}`}</p>
      <div className="ak-row-tools mt-5"><Button variant="secondary" onClick={() => setAsking(null)}>{m.no}</Button>
        <Button variant="danger" data-testid="memory-confirm-yes" onClick={() => { const what = asking; setAsking(null); void send(forgetDevice(request, what === "all" ? null : what.id), what === "all" ? m.forgottenAll : m.forgotten); }}>{m.yes}</Button></div></Dialog>}
    {leaving && <Dialog title={`${w.forgetNetwork}: ${networkName(leaving, w)}`} onClose={() => setLeaving(null)} testId="network-confirm">
      <p>{fill(w.forgetNetworkAsk, { n: leaving.devices })}</p>
      <div className="ak-row-tools mt-5"><Button variant="secondary" onClick={() => setLeaving(null)}>{m.no}</Button>
        <Button variant="danger" data-testid="network-confirm-yes" onClick={() => { const id = leaving.id; setLeaving(null); void send(forgetNetwork(request, id), w.networkForgotten); }}>{m.yes}</Button></div></Dialog>}
    {edited && data && <Dialog title={edited.name || d.nameless} onClose={() => setEditing(null)} testId="memory-editor" closeLabel={m.no}>
      <DescribeForm record={edited} policy={data.policy} d={d} locale={locale} draft={editing!.draft} onDraft={draft => setEditing({ id: edited.id, draft })} onDone={() => setEditing(null)} /></Dialog>}
  </section>;
}
