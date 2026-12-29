"use client";

import Link from "next/link";

import { useDataSource } from "@/components/shell/topbar-tools";
import { Fold } from "@/components/ui/fold";
import { aiNow, DEVIATION } from "@/i18n/ai-now";
import { shadowText } from "@/i18n/shadow";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import type { ShadowSource } from "./shadow-panel";

/** One sentence about the live state. Without the server's diagnosis no reason is given. */
export function liveState(source: Pick<ShadowSource, "data" | "status">): "off" | "noModel" | "trial" | "unreadable" | "old" | "loading" {
  const { data, status } = source;
  if (status === "loading") return "loading";
  if (status === "absent" || (data && !data.supported)) return "old";
  if (!data) return "unreadable";
  if (!data.diagnosis) return "old";
  if (data.diagnosis.scoreAvailable) return "trial";
  return data.diagnosis.layers.some(l => l.id === "model" && l.reason === "no_approved_candidate") ? "noModel" : "off";
}

/** `quiet`: a result above already is the headline; only what runs beside it follows. */
export function AiNow({ source, locale, quiet = false }: { source: ShadowSource; locale: string; quiet?: boolean }) {
  const lang = locale === "en" ? "en" : "tr", t = aiNow[lang], shadow = shadowText(locale);
  const capture = useDataSource(true);
  const state = liveState(source), [title, note] = t.live[state], layers = source.data?.diagnosis?.layers;
  const reasons = { ...shadow.reasons, ...t.reasons };
  return <section data-testid="ai-now" data-state={state}>
    {!quiet && <><p className="ak-big" data-testid="ai-live">{title}</p><p className="ak-note">{note}</p></>}
    <dl className="ak-lines">
      <div><dt>{t.rules}</dt><dd>{t.rulesNote} <Link className="cc-link" href="/live/traffic#detectors">{t.rulesOpen}</Link></dd>
        <dd className="ak-line-state" data-on={capture === "real_live" || capture === "isolated_lab" || undefined} data-testid="ai-rules">{codeText(t.ruleState, capture, t.ruleState.unknown!)}</dd></div>
      <div><dt>{t.shadow}</dt><dd>{t.shadowNote}</dd>
        <dd className="ak-line-state" data-on={source.data?.state === "running" || undefined} data-testid="ai-shadow">{source.data ? shadow.states[source.data.state] : source.status === "absent" ? shadow.states.unsupported : t.ruleState.unknown}</dd></div>
    </dl>
    {layers && state !== "trial" && <Fold title={t.why} testId="ai-why"><p className="ak-fine">{t.whyNote}</p>
      <ol className="ak-layers">{layers.map(l => <li key={l.id} data-state={l.state}><span>{codeText(t.layers, l.id, t.otherLayer)}</span>
        <span>{codeText(t.layerStates, l.state, t.ruleState.unknown!)}{l.reason && <small data-code={l.reason}>{codeText(reasons, l.reason, t.otherReason)}</small>}</span></li>)}</ol></Fold>}
  </section>;
}

/** The deviation experiment, always labelled as research. */
export function DeviationTrial({ locale }: { locale: string }) {
  const t = aiNow[locale === "en" ? "en" : "tr"].trial, s = DEVIATION.sample;
  const pct = (v: number) => (v * 100).toLocaleString(locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return <section className="lns-panel space-y-3" data-testid="deviation-trial"><div className="lns-panel-head"><h2 className="lns-h2">{t.title}</h2><span className="ak-badge">{t.badge}</span></div>
    <p className="text-sm">{t.lead}</p>
    <dl className="ak-lines">{(["isolation", "robust"] as const).map(id => <div key={id}><dt>{t.rows[id][0]}</dt>
      <dd>{format(t.rows[id][2], { worst: pct(DEVIATION[id].worst), median: pct(DEVIATION[id].median) })}</dd><dd className="ak-line-state">{t.rows[id][1]}</dd></div>)}</dl>
    <p className="ak-fine">{format(t.sample, { all: String(s.all), scored: String(s.scored), left: String(s.all - s.scored) })}</p>
    <p className="ak-fine">{format(t.data, { n: String(DEVIATION.computers) })}</p></section>;
}
