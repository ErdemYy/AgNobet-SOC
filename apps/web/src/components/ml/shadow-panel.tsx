"use client";

import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { useApi } from "@/components/command-center/use-api";
import { Fold } from "@/components/ui/fold";
import { Button, Chip, Notice } from "@/components/ui/primitives";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { parseShadow, parseSwitch, SHADOW, type Shadow, type ShadowResult, type ShadowWindow } from "@/lib/shadow";
import { analysisTexts } from "@/i18n/ai-analysis";
import { shadowText } from "@/i18n/shadow";
import { modelName } from "./live-line";

type Text = ReturnType<typeof shadowText>;
export const SHADOW_POLL_MS = 5000;
const TONE = { candidate: "warning", clear: "muted", abstained: "muted", error: "danger" } as const;

const why = (t: Text, code: string | null) => codeText(t.reasons, code, t.other, "");

function Result({ r, name, t, locale }: { r: ShadowResult; name: string; t: Text; locale: string }) {
  const limits = r.threshold !== null && typeof r.threshold === "object" ? r.threshold : null;
  const shown = (v: number | null | undefined) => v === null || v === undefined ? "—" : v.toLocaleString(locale, { maximumFractionDigits: 3 });
  return <div className="space-y-2" data-testid="shadow-result" data-state={r.state}>
    <p className="flex flex-wrap items-center gap-2"><Chip tone={TONE[r.state]}>{t.results[r.state]}</Chip>
      <span className="text-sm">{name}</span></p>
    {r.reason && <p className="text-sm text-muted" data-code={r.reason}>{why(t, r.reason)}</p>}
    {r.values && r.state !== "error" && <dl className="cc-runtime-grid">{Object.entries(r.values).map(([k, v]) =>
      <div key={k}><dt data-code={k}>{codeText(t.values, k, t.otherValue)}</dt><dd>{shown(v)}{limits?.[k] !== undefined && <span className="font-normal text-muted"> · {t.limit} {shown(limits[k])}</span>}</dd></div>)}</dl>}
    {r.score !== null && <p className="text-sm" data-testid="shadow-score">{t.score}: {shown(r.score)}{typeof r.threshold === "number" && ` · ${t.limit} ${shown(r.threshold)}`} <span className="text-muted">({t.scoreNote})</span></p>}
  </div>;
}

function WindowHead({ w, t, locale }: { w: ShadowWindow; t: Text; locale: string }) {
  return <p className="text-xs text-muted">{[new Date(w.start).toLocaleTimeString(locale), format(t.device, { n: String(w.device) }), format(t.packets, { n: w.quality.packets.toLocaleString(locale) }),
    ...(w.missing ? [format(t.missing, { n: String(w.missing) })] : []), ...(w.late ? [t.late] : [])].join(" · ")}</p>;
}

function Run({ data, t, locale }: { data: Shadow; t: Text; locale: string }) {
  const run = data.run!, a = analysisTexts[locale === "en" ? "en" : "tr"];
  const { coverage: c, timing, queue } = run;
  const n = (v: number) => v.toLocaleString(locale);
  const ms = (v: number | null) => v === null ? "—" : `${v.toLocaleString(locale, { maximumSignificantDigits: 3 })} ${t.ms} (${t.half})`;
  const [latest, ...older] = run.latest;
  const missing = Object.entries(c.reasons);
  const nameOf = (id: string | null) => id !== null && Object.hasOwn(t.names, id) ? `${t.names[id]} · ${t.rule}` : modelName(run.evaluators, id ?? "", locale === "en" ? "en" : "tr");
  const version = run.featureSchema?.match(/v(\d+)$/)?.[1];
  return <div className="space-y-4">
    {queue.full && data.state === "running" && <Notice tone="warning" testId="shadow-queue-full">{t.queueFull}</Notice>}
    <div className="space-y-3" data-testid="shadow-latest"><h3 className="text-sm font-semibold">{t.latest}</h3>
      {latest ? <><WindowHead w={latest} t={t} locale={locale} />{latest.results.map(r => <Result key={r.id} r={r} name={nameOf(r.id)} t={t} locale={locale} />)}</>
        : <p className="text-sm text-muted">{["starting", "running"].includes(data.state) ? t.noResult : t.noResultEnded}</p>}</div>
    <Fold title={a.technical} testId="shadow-technical"><dl className="cc-runtime-grid" data-testid="shadow-facts">{([
      [t.facts.source, t.origins[run.session.origin]], [t.facts.windows, n(c.windows)], [t.facts.candidate, n(c.candidate)], [t.facts.clear, n(c.clear)],
      [t.facts.abstained, n(c.abstained)], ...(c.error ? [[t.facts.error, n(c.error)]] : []),
      [t.facts.skipped, n(Object.values(c.skipped).reduce((a, b) => a + b, 0))], [t.facts.queue, `${n(queue.depth)} / ${n(queue.capacity)}`],
      [t.facts.evaluation, ms(timing.evaluationMs.p50)], [t.facts.latency, ms(timing.latencyMs.p50)], [a.input, run.featureCount === null ? "—" : format(a.inputs, { n: n(run.featureCount), v: version ?? "—" })],
    ] as [string, string][]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></Fold>
    {run.comparison && run.comparison.judged > 0 && <div data-testid="shadow-comparison"><h3 className="text-sm font-semibold">{t.comparison}</h3>
      <p className="text-sm">{format(t.compare, Object.fromEntries(Object.entries(run.comparison).map(([k, v]) => [k, String(v)])))}</p>
      <p className="text-xs text-muted">{t.comparisonNote}</p></div>}
    <div><h3 className="mb-1 text-sm font-semibold">{t.evaluators}</h3><ul className="space-y-1 text-sm" data-testid="shadow-evaluators">{run.evaluators.map((e, i) =>
      <li key={i} data-state={e.state}>{e.state === "no_model" ? t.noModel : `${nameOf(e.id)} · ${e.state === "ready" ? t.ready : t.refused}`}
        {e.reason && <span className="text-muted" data-code={e.reason}> — {why(t, e.reason)}</span>}</li>)}</ul></div>
    {missing.length > 0 && <Fold title={t.facts.abstained} aside={c.abstained + c.error}><ul className="space-y-1 text-sm">{missing.map(([k, v]) => <li key={k} data-code={k}>{why(t, k)} · {n(v)}</li>)}</ul></Fold>}
    {older.length > 0 && <Fold title={t.history} aside={older.length}><ul className="space-y-2" data-testid="shadow-history">{older.map((w, i) => <li key={i} className="border-t border-line pt-2">
      <WindowHead w={w} t={t} locale={locale} />{w.results.map(r => <p key={r.id} className="text-sm">{t.results[r.state]}{r.reason && <span className="text-muted" data-code={r.reason}> — {why(t, r.reason)}</span>}</p>)}</li>)}</ul></Fold>}
  </div>;
}

/** One reader of the shadow resource for the page. It opens no event stream. */
export function useShadow() {
  const { request } = useSession();
  const [revision, setRevision] = useState(0);
  const result = useApi<Shadow>(useCallback((signal: AbortSignal) => request(SHADOW, { parse: parseShadow, signal }), [request]), revision);
  const supported = result.status !== "absent" && !(result.status === "ready" && !result.data.supported);
  useEffect(() => {
    if (!supported) return;
    const timer = setInterval(() => { if (document.visibilityState === "visible") setRevision(n => n + 1); }, SHADOW_POLL_MS);
    return () => clearInterval(timer);
  }, [supported]);
  return { status: result.status, data: result.status === "ready" ? result.data : null, refresh: useCallback(() => setRevision(n => n + 1), []) };
}
export type ShadowSource = ReturnType<typeof useShadow>;

export const ShadowPanel = ({ locale }: { locale: string }) => <ShadowView locale={locale} source={useShadow()} />;

/** AI-03: what the shadow path saw, and the administrator's switch. */
export function ShadowView({ locale, source: result }: { locale: string; source: ShadowSource }) {
  const t = shadowText(locale);
  const { request, isAdmin } = useSession();
  const [agreed, setAgreed] = useState(false), [busy, setBusy] = useState(false), [failed, setFailed] = useState(false);

  async function change(enabled: boolean) {
    setBusy(true); setFailed(false);
    try {
      const res = await request(`${SHADOW}/switch`, { method: "POST", parse: parseSwitch, body: enabled ? { enabled, acknowledged: true } : { enabled } });
      setFailed(!res.ok);
      if (res.ok) setAgreed(false);
    } finally { setBusy(false); result.refresh(); }
  }

  const data = result.data;
  const state = data?.state ?? (result.status === "absent" ? "unsupported" : null);
  return <section className="lns-panel space-y-4" data-testid="shadow-panel" data-state={state ?? result.status} aria-labelledby="shadow-title">
    <div className="lns-panel-head"><h2 id="shadow-title" className="lns-h2">{t.title}</h2>
      {state && <Chip tone={state === "running" ? "success" : state === "failed" ? "danger" : "muted"} testId="shadow-state" data={state}>{t.states[state]}</Chip>}</div>
    <p className="text-sm text-muted">{t.what}</p>
    {result.status === "loading" && <p className="text-sm text-muted">{t.loading}</p>}
    {(result.status === "error" || result.status === "restricted") && <Notice tone="danger" testId="shadow-unreadable">{t.unreadable}</Notice>}
    {result.status === "absent" && <p className="text-sm">{t.absent}</p>}
    {data && !data.supported && <p className="text-sm">{t.unsupportedServer}</p>}
    {data?.supported && <>
      {data.state === "off" && <p className="text-sm">{t.off}</p>}
      {data.state === "waiting" && <p className="text-sm">{t.waiting}</p>}
      {data.reason && <p className="text-sm" data-testid="shadow-reason" data-code={data.reason}>{why(t, data.reason)}</p>}
      {data.run && <Run data={data} t={t} locale={locale} />}
      {!isAdmin ? <p className="text-xs text-muted">{t.analyst}</p> : data.enabled
        ? <Button disabled={busy} onClick={() => void change(false)} data-testid="shadow-disable">{t.disable}</Button>
        : <div className="space-y-3"><label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5 size-5 shrink-0" checked={agreed} disabled={busy}
            onChange={e => setAgreed(e.target.checked)} data-testid="shadow-acknowledge" />{t.acknowledge}</label>
          <Button disabled={busy || !agreed} onClick={() => void change(true)} data-testid="shadow-enable">{t.enable}</Button></div>}
      {failed && <p role="alert" className="text-sm text-danger" data-testid="shadow-switch-failed">{t.switchFailed}</p>}
    </>}
  </section>;
}
