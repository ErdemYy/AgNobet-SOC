"use client";

import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { Fold } from "@/components/ui/fold";
import { Button } from "@/components/ui/primitives";
import type { Locale } from "@/i18n/config";
import { permitTexts } from "@/i18n/research-permit";
import { shadowText } from "@/i18n/shadow";
import { isForbidden } from "@/lib/api";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { parseChange, RESEARCH, type ResearchPermit } from "@/lib/research-permit";
import type { ShadowSource } from "./shadow-panel";

const permitOf = (source: ShadowSource): ResearchPermit | null => source.data?.supported ? source.data.research ?? null : null;
/** True while a permission lasts: its band is then the headline of the page. */
export const researchOpen = (source: ShadowSource) => (permitOf(source)?.state ?? "closed") !== "closed";

/** Stays on the page for as long as a permission lasts, for everybody who looks at it. One button ends it. */
export function ResearchBand({ source, locale }: { source: ShadowSource; locale: Locale }) {
  const t = permitTexts[locale], permit = permitOf(source);
  const { request, isAdmin } = useSession();
  const [busy, setBusy] = useState(false), [failed, setFailed] = useState(false);
  if (!permit || permit.state === "closed") return null;
  const minutes = Math.floor(permit.secondsLeft! / 60), measuring = permit.state === "measuring";
  const time = new Date(permit.until!).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });

  async function stop() {
    setBusy(true); setFailed(false);
    try { setFailed(!(await request(`${RESEARCH}/stop`, { method: "POST", body: {}, parse: parseChange })).ok); }
    finally { setBusy(false); source.refresh(); }
  }
  return <section className="rp-band" data-testid="research-band" data-state={permit.state} aria-label={t.mode}>
    <p><b>{t.mode}</b> <strong data-testid="research-label">{t.notAlarm}</strong></p>
    <p className="rp-time">{minutes ? format(t.left, { n: String(minutes) }) : t.lessThanAMinute} · {format(t.ends, { time })}</p>
    {measuring ? <p className="rp-note" data-testid="research-measuring">{t.measuring} {format(t.soFar, { n: String(Math.floor((permit.measurement?.hours ?? 0) * 60)) })}</p>
      : source.data?.state === "waiting" && <p className="rp-note">{t.waiting}</p>}
    {isAdmin && <Button disabled={busy} onClick={() => void stop()} data-testid="research-stop">{t.stop}</Button>}
    {failed && <p role="alert" className="rp-note text-danger" data-testid="research-stop-failed">{t.stopFailed}</p>}
  </section>;
}

function Opening({ permit, source, locale }: { permit: ResearchPermit; source: ShadowSource; locale: Locale }) {
  const t = permitTexts[locale], measure = permit.may === "measure";
  const { request, isAdmin } = useSession();
  const [minutes, setMinutes] = useState(permit.minutes[0]!), [agreed, setAgreed] = useState(false), [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  if (!isAdmin) return <p className="ak-fine" data-testid="research-analyst">{t.analyst}</p>;

  async function open() {
    setBusy(true); setFailure(null);
    try {
      const res = await request(`${RESEARCH}/start`, { method: "POST", parse: parseChange,
        body: { purpose: permit.may, minutes: measure ? permit.measureMinutes : minutes, model: permit.model!.mark, acknowledged: true } });
      if (!res.ok) setFailure(isForbidden(res.failure) ? t.forbidden : t.failed);
    } finally { setBusy(false); setAgreed(false); source.refresh(); }
  }
  const length = (n: number) => n % 60 ? format(t.minutes, { n: String(n) }) : format(t.hours, { n: String(n / 60) });
  return <div className="rp-open" data-testid="research-open-form" data-purpose={permit.may}>
    {measure ? <><h3 className="lns-h2">{t.measureTitle}</h3><p>{format(t.measureWhat, { n: String(permit.measureMinutes / 60) })}</p></>
      : <fieldset><legend>{t.duration}</legend><div className="cc-seg">{permit.minutes.map(n => <button key={n} type="button" aria-pressed={n === minutes} disabled={busy} onClick={() => setMinutes(n)}>{length(n)}</button>)}</div></fieldset>}
    <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5 size-5 shrink-0" checked={agreed} disabled={busy} onChange={e => setAgreed(e.target.checked)} data-testid="research-acknowledge" />{measure ? t.measureAgree : t.agree}</label>
    <Button disabled={busy || !agreed} onClick={() => void open()} data-testid="research-start">{measure ? t.measure : t.open}</Button>
    <p className="ak-fine">{t.notStarted}</p>
    {failure && <p role="alert" className="text-sm text-danger" data-testid="research-start-failed">{failure}</p>}
  </div>;
}

/** Closed: why, what is still missing, and — only when nothing is — how to open it. */
export function ResearchCard({ source, locale }: { source: ShadowSource; locale: Locale }) {
  const t = permitTexts[locale], permit = permitOf(source);
  if (!permit || permit.state !== "closed") return null;
  const met = permit.checks.filter(c => c.state === "met").length;
  return <Fold title={t.title} aside={format(t.tally, { n: String(met), all: String(permit.checks.length) })} open={permit.may !== null || permit.endedBy !== null} testId="research-card">
    <div className="rp-card">
      <p>{t.what}</p>
      {permit.endedBy && <p data-testid="research-ended" data-code={permit.endedBy}>{codeText(t.ended, permit.endedBy, shadowText(locale).other)}</p>}
      {permit.reason && <p data-testid="research-reason" data-code={permit.reason}>{codeText({ ...shadowText(locale).reasons, ...t.why }, permit.reason, shadowText(locale).other)}</p>}
      {permit.may && <Opening key={permit.may} permit={permit} source={source} locale={locale} />}
      <h3 className="lns-h2">{t.conditions}</h3>
      <ul className="ak-layers" data-testid="research-checks">{permit.checks.map(c => <li key={c.id} data-state={c.state}><span>{t.checks[c.id]}</span><span>{t.states[c.state]}</span></li>)}</ul>
    </div>
  </Fold>;
}
