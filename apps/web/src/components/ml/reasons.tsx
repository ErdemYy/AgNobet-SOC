"use client";

import { analysisTexts } from "@/i18n/ai-analysis";
import type { Locale } from "@/i18n/config";
import { trialTexts } from "@/i18n/model-trials";
import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import type { Contribution } from "@/lib/shadow";

/** The server says from which size on a difference is worth telling; below that the model may lean on it, but there is nothing to say. */
export const isClear = (c: Contribution) => c.clear && c.value !== null && c.usual !== null;

const isShare = (name: string) => name.endsWith("_share") || name.endsWith("_share_1m");
export function amount(name: string, v: number, locale: string) {
  return isShare(name) ? v.toLocaleString(locale, { style: "percent", maximumFractionDigits: 0 })
    : v.toLocaleString(locale, { maximumFractionDigits: v !== 0 && Math.abs(v) < 10 ? 1 : 0 });
}

/** What was measured differently, in the order in which it raised the score: only measured values, never a cause. */
export function Reasons({ items, locale }: { items: readonly Contribution[]; locale: Locale }) {
  const a = analysisTexts[locale], t = trialTexts[locale], clear = items.filter(isClear);
  if (!clear.length) return <p className="ak-note" data-testid="reasons-none">{a.noDifference}</p>;
  return <ul className="ai-reasons" data-testid="reasons">{clear.map(c => {
    const way = Object.hasOwn(t.ways, c.name) ? t.ways[c.name]![c.value! >= c.usual! ? 0 : 1] : t.otherWay;
    return <li key={c.name} data-input={c.name}><p>{way}</p>
      <p className="ak-fine">{codeText(a.inputNames, c.name, a.otherInput)}: {format(a.measured, { value: amount(c.name, c.value!, locale), usual: amount(c.name, c.usual!, locale) })}</p>
      <span className="ai-effect" role="img" aria-label={format(a.effect, { n: String(Math.round(c.share * 100)) })}><i style={{ transform: `scaleX(${c.share})` }} /></span></li>; })}</ul>;
}
