"use client";

import { useState, type ChangeEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Fold } from "@/components/ui/fold";
import { Button, Notice } from "@/components/ui/primitives";
import type { AkisLabels } from "@/i18n/akis";
import type { Locale } from "@/i18n/config";
import { apiFailureCode, type ApiResult } from "@/lib/api";
import { plainError } from "@/lib/error-messages";
import { ACKNOWLEDGEMENTS, LIST_MAX_BYTES, SOURCE_IDS, refreshInventory, sendClientList, switchSources, type Inventory, type OptionalSource } from "@/lib/inventory";

type L = AkisLabels["devices"];
const OPTIONAL = SOURCE_IDS.filter((s): s is OptionalSource => s !== "traffic");

/** Where the list comes from, and the administrator's switch for the two sources that stay off by default. */
export function SourcePanel({ data, admin, t, locale }: { data: Inventory | null; admin: boolean; t: L; locale: Locale }) {
  const { request } = useSession();
  const [wanted, setWanted] = useState<Record<string, boolean>>({});
  const [acks, setAcks] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ tone: "info" | "warning"; text: string } | null>(null);
  const on = data?.access.enabled ? data.access.sources : [];
  const chosen = OPTIONAL.filter(s => wanted[s]);
  const said = ACKNOWLEDGEMENTS.every(a => acks[a]);

  async function send(call: Promise<ApiResult<unknown>>, done: string) {
    setBusy(true); setNote(null);
    const r = await call;
    setBusy(false);
    setNote(r.ok ? { tone: "info", text: done } : { tone: "warning", text: plainError(locale, apiFailureCode(r.failure), t.errors) });
    if (r.ok) { setWanted({}); setAcks({}); }
    refreshInventory();
  }
  async function file(e: ChangeEvent<HTMLInputElement>) {
    const input = e.currentTarget, f = input.files?.[0];
    if (!f) return;
    const refuse = (code: string) => setNote({ tone: "warning", text: t.errors[code]! });
    if (f.size > LIST_MAX_BYTES) refuse("client_list_too_large");
    else {
      let list: unknown;
      try { list = JSON.parse(await f.text()); } catch { list = null; }
      if (typeof list !== "object" || list === null || Array.isArray(list)) refuse("client_list_invalid");
      else await send(sendClientList(request, list), t.uploaded);
    }
    input.value = "";
  }

  return <section className="ak-block" aria-labelledby="ak-sources"><h2 id="ak-sources">{t.sources}</h2>
    <p className="ak-fine">{t.sourcesLead}</p>
    <ul className="ak-sources" data-testid="device-sources">{SOURCE_IDS.map(id => {
      const h = data?.sources?.[id];
      const idle = id === "traffic" && data?.state === "idle";
      const state = h ? h.state : id === "traffic" ? "waiting" : on.includes(id) ? "waiting" : "off";
      return <li key={id} data-testid={`source-${id}`} data-state={data ? state : "unknown"}><strong>{t.source[id]}</strong><span>{t.sourceNote[id]}</span>
        <span className="ak-source-state">{!data ? t.sourceStateOther : idle ? t.sourceIdle : Object.hasOwn(t.sourceState, state) ? t.sourceState[state] : t.sourceStateOther}
          {h?.reason && Object.hasOwn(t.sourceReason, h.reason) && <small>{t.sourceReason[h.reason]}</small>}</span></li>; })}</ul>
    {admin && data && <Fold title={t.choose} testId="device-source-switch" open={on.length > 0}>
      {on.length > 0 ? <>
        <Button variant="danger" disabled={busy} data-testid="sources-disable" onClick={() => void send(switchSources(request, []), t.closed)}>{t.disable}</Button>
        {on.includes("router_client_list") && <label className="ak-upload"><span>{t.upload}</span><input type="file" accept="application/json,.json" disabled={busy} data-testid="client-list-file" onChange={e => void file(e)} /><small>{t.uploadNote}</small></label>}
      </> : <fieldset className="ak-checks" disabled={busy}><legend className="sr-only">{t.choose}</legend>
        {OPTIONAL.map(s => <label key={s}><input type="checkbox" checked={!!wanted[s]} data-testid={`want-${s}`} onChange={e => setWanted(w => ({ ...w, [s]: e.target.checked }))} /><span>{t.source[s]}</span></label>)}
        <hr />
        {ACKNOWLEDGEMENTS.map(a => <label key={a}><input type="checkbox" checked={!!acks[a]} data-testid={`source-ack-${a}`} onChange={e => setAcks(s => ({ ...s, [a]: e.target.checked }))} /><span>{t.acks[a]}</span></label>)}
        <Button disabled={busy || !chosen.length || !said} data-testid="sources-enable" onClick={() => void send(switchSources(request, chosen), t.saved)}>{t.enable}</Button></fieldset>}
      <p className="ak-fine">{t.keep}</p></Fold>}
    {note && <Notice tone={note.tone} testId="source-note">{note.text}</Notice>}
  </section>;
}
