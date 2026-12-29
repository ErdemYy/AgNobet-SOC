import { codeText } from "@/lib/code-text";
import { format } from "@/lib/format";
import { titleOf, type IncidentDetail } from "@/lib/incidents";

import { CardSection, shortHash, type IncidentLabels } from "./shared";

/**
 * Explains the heuristic risk score component by component, exactly as the
 * correlator recorded it. Nothing here is recomputed in the browser.
 */
export function RiskBreakdown({ detail, labels, locale }: { detail: IncidentDetail; labels: IncidentLabels; locale: string }) {
  const b = detail.score_breakdown;
  const t = labels.risk;
  const names = new Map(detail.signals.map((s) => [s.id, titleOf(s, locale)]));
  const comps = t.components as Record<string, { label: string; hint: string }>;
  const roles = labels.signals.roles as Record<string, string>;

  // Names for the recorded inputs; numbers are shown as recorded.
  const value = (key: string, v: unknown) => {
    const s = String(v);
    if (key.endsWith("severity")) return codeText(labels.severity, s, labels.unknownValue);
    if (key === "rule") return codeText(labels.rules, s, labels.unknownValue);
    if (key === "detectors") return s.split(",").map((d) => codeText(labels.detectors, d, labels.unknownValue)).join(", ");
    return key === "basis" && s === "heuristic" ? labels.heuristic : s;
  };

  return (
    <CardSection title={t.title} lead={t.lead} testId="risk-breakdown" id="incident-risk">
      <ul className="cc-risk">
        {b.components.map((c) => {
          const meta = comps[c.id];
          const label = meta?.label ?? labels.unknownValue;
          const pct = c.max > 0 ? Math.min(100, Math.max(0, (c.points / c.max) * 100)) : 0;
          const inputs = Object.entries(c.inputs);
          return (
            <li key={c.id} data-testid="risk-component" data-id={c.id} data-points={c.points} data-max={c.max}>
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-sm text-fg">{label}</span>
                <span className="font-mono text-xs whitespace-nowrap text-fg">{format(t.points, { points: c.points, max: c.max })}</span>
              </div>
              <div
                role="meter"
                aria-label={label}
                aria-valuemin={0}
                aria-valuemax={c.max}
                aria-valuenow={c.points}
                className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-line"
              >
                <div className="h-full rounded-full bg-primary motion-safe:transition-[width]" style={{ width: `${pct}%` }} />
              </div>
              {meta && <p className="mt-1.5 text-xs leading-relaxed text-muted">{meta.hint}</p>}
              {inputs.length > 0 && (
                <p className="mt-1 font-mono text-[11px] leading-relaxed text-muted [overflow-wrap:anywhere]">
                  {inputs.map(([k, v]) => `${codeText(t.inputs, k, t.otherInput)}: ${value(k, v)}`).join(" · ")}
                </p>
              )}
            </li>
          );
        })}
      </ul>

      <dl className="mt-6 grid gap-x-6 gap-y-2 border-t border-line pt-4 text-sm sm:grid-cols-[minmax(0,14rem)_1fr]">
        <dt className="text-muted">{t.raw}</dt>
        <dd className="font-mono text-fg" data-testid="risk-raw">
          {b.raw.toFixed(2)}
        </dd>
        <dt className="text-muted">{t.entityFactor}</dt>
        <dd className="text-fg" data-testid="risk-factor">
          {format(b.anchor_internal ? t.entityInternal : t.entityExternal, { factor: b.entity_factor.toFixed(2) })}
        </dd>
        <dt className="text-muted">{t.finalScore}</dt>
        <dd className="font-display text-2xl font-semibold text-fg" data-testid="risk-score">
          {b.score.toFixed(1)}
        </dd>
        <dt className="text-muted">{t.band}</dt>
        <dd className="text-fg" data-testid="risk-band" data-value={b.severity}>
          {labels.severity[b.severity]}
        </dd>
        <dt className="text-muted">{t.bands}</dt>
        <dd className="font-mono text-xs text-muted" data-testid="risk-bands">
          {(["low", "medium", "high", "critical"] as const).map((k) => `${labels.severity[k]} ≥ ${b.bands[k]}`).join(" · ")}
        </dd>
        <dt className="text-muted">{t.model}</dt>
        <dd className="font-mono text-xs text-muted [overflow-wrap:anywhere]">
          {b.model} · {labels.heuristic}
        </dd>
      </dl>
      <p className="mt-3 text-xs leading-relaxed text-muted" data-testid="risk-heuristic-note">
        {t.heuristicNote}
      </p>

      <div className="mt-6 border-t border-line pt-4">
        <h3 className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.signalsTitle}</h3>
        <ul className="mt-3 space-y-2" data-testid="risk-signals">
          {b.signals.map((s) => {
            const duplicate = s.role === "duplicate";
            return (
              <li
                key={s.signal_id}
                className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 text-sm"
                data-testid="risk-signal"
                data-role={s.role}
                data-counted={s.counted ? "true" : "false"}
              >
                <span className="min-w-0 text-fg [overflow-wrap:anywhere]">{names.get(s.signal_id) ?? shortHash(s.signal_id, 8)}</span>
                <span className="font-mono text-[11px] text-muted">{roles[s.role] ?? s.role}</span>
                <span className="font-mono text-[11px] text-muted">{format(t.independence, { value: s.independence.toFixed(2) })}</span>
                <span className={`font-mono text-[11px] ${s.counted ? "text-success" : "text-warning"}`}>
                  {duplicate ? t.duplicateNotCounted : s.counted ? t.counted : t.notCounted}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </CardSection>
  );
}
