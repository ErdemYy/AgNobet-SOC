"use client";

import Link from "next/link";

/**
 * Why no model runs in the product. Recorded research results, not live values: model-decision.test.tsx reads the same
 * numbers from docs/evidence, so this table cannot drift from the record. The two groups were measured on different
 * data and are never put on one scale.
 */
export const CANDIDATES = {
  packets: [
    { id: "ai02b-rf", name: "Random Forest", version: "AI-02B", events: 933, limit: 0, reason: "marked" },
    { id: "ai02b-lgbm", name: "LightGBM", version: "AI-02B", events: 114, limit: 0, reason: "marked" },
    { id: "scan-rule", name: { tr: "İki eşikli tarama kuralı", en: "Two-threshold scan rule" }, version: "mf-scan-rule-1", events: 1, limit: 0, reason: "rule" },
  ],
  flows: [
    { id: "flow-logistic", name: { tr: "Lojistik regresyon", en: "Logistic regression" }, version: "m06-flow-1", events: 1, limit: 42, reason: "noGain" },
    { id: "flow-lgbm", name: "LightGBM", version: "m06-flow-1", events: 10, limit: 42, reason: "noGain" },
  ],
} as const;

const L = {
  tr: {
    title: "Onaylı model neden yok?", state: "Üründe onaylı model yok",
    lead: "Bütün alarmları kurallar üretir. Denenen dört model ve bir kural, sonuç görülmeden yazılan kabul koşullarını geçemedi.",
    groups: { packets: "Paket kayıtlarıyla ölçülenler", flows: "Akış özetleriyle ölçülenler" },
    candidate: "Aday", events: "Normal kayıtta işaretlenen olay", limit: "İzin verilen", why: "Neden elendi",
    reasons: { marked: "Normal cihazları işaretledi", rule: "Normal kayıtta bir olay; bir kayıtta yalın sayımdan geride", noGain: "Yalın hedef sayımının kaçırdığı hiçbir taramayı bulmadı" },
    note: "İki grup farklı veriyle ölçüldü, birbiriyle karşılaştırılamaz. Etiketler bağımsız doğrulanmadığı için doğruluk oranı yazılmaz.",
    lab: "Model kayıtlarını aç", coverage: "13 sınıfın kapsamını gör",
  },
  en: {
    title: "Why is there no approved model?", state: "There is no approved model in the product",
    lead: "Rules raise every alert. Four models and one rule were tried; none met the acceptance conditions written before the results were seen.",
    groups: { packets: "Measured on packet recordings", flows: "Measured on flow summaries" },
    candidate: "Candidate", events: "Events marked in normal recordings", limit: "Allowed", why: "Why it was rejected",
    reasons: { marked: "Marked normal devices", rule: "One event in a normal recording; behind the plain count in one recording", noGain: "Found no scan that the plain target count had missed" },
    note: "The two groups were measured on different data and cannot be compared. No accuracy is given because no label was verified independently.",
    lab: "Open the model records", coverage: "See the coverage of 13 classes",
  },
} as const;

export function ModelDecision({ locale }: { locale: string }) {
  const lang = locale === "en" ? "en" : "tr", t = L[lang];
  return <section className="lns-panel space-y-3" data-testid="model-decision" aria-labelledby="model-decision-title">
    <div className="lns-panel-head"><h2 id="model-decision-title" className="lns-h2">{t.title}</h2><span className="lns-muted text-sm">{t.state}</span></div>
    <p className="text-sm">{t.lead}</p>
    {(["packets", "flows"] as const).map(group => <div key={group} className="lns-table-wrap" tabIndex={0} role="region" aria-label={t.groups[group]}>
      <table className="lns-table cc-decision"><caption>{t.groups[group]}</caption>
        <thead><tr><th scope="col">{t.candidate}</th><th scope="col" className="num">{t.events}</th><th scope="col" className="num">{t.limit}</th><th scope="col">{t.why}</th></tr></thead>
        <tbody>{CANDIDATES[group].map(c => <tr key={c.id} data-candidate={c.id}>
          <th scope="row">{typeof c.name === "string" ? c.name : c.name[lang]}<span className="lns-muted"> · {c.version}</span></th>
          <td className="num" data-label={t.events}>{c.events.toLocaleString(locale)}</td><td className="num" data-label={t.limit}>{c.limit.toLocaleString(locale)}</td>
          <td data-label={t.why}>{t.reasons[c.reason]}</td></tr>)}</tbody></table></div>)}
    <p className="lns-muted text-sm">{t.note}</p>
    <p className="flex flex-wrap gap-x-5 gap-y-2 text-sm"><Link className="cc-link touch-target" href="/model-lab">{t.lab}</Link><Link className="cc-link touch-target" href="/detections#coverage">{t.coverage}</Link></p>
  </section>;
}
