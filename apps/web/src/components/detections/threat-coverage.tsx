"use client";

import { useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { COVERAGE_STATES, coverageText } from "@/i18n/coverage";
import { liveDetectorName } from "@/i18n/detector-names";
import { getCoverage, type Coverage, type CoverageDetector } from "@/lib/coverage";

import { Icon } from "@/components/shell/icons";

const names = (list: CoverageDetector[], locale: string) =>
  list.map((d) => `${liveDetectorName(d.id, locale) ?? d.id} ${d.version}`).join(", ");

/** Loads the table; a server that cannot answer leaves a sentence, never an empty table. */
export function CoverageSection({ locale }: { locale: string }) {
  const { request } = useSession();
  const [state, setState] = useState<Coverage | "loading" | "failed">("loading");
  useEffect(() => {
    const ctrl = new AbortController();
    void getCoverage(request, ctrl.signal).then((r) => { if (!ctrl.signal.aborted) setState(r.ok ? r.data : "failed"); });
    return () => ctrl.abort();
  }, [request]);
  if (state === "loading") return null;
  if (state === "failed") return <p className="cc-scope" role="status" data-testid="coverage-failed">{coverageText[locale === "en" ? "en" : "tr"].failed}</p>;
  return <ThreatCoverage coverage={state} locale={locale} />;
}

/** What this installation looks for in each of the 13 classes and where it is blind. Not a success rate. */
export function ThreatCoverage({ coverage, locale }: { coverage: Coverage; locale: string }) {
  const t = coverageText[locale === "en" ? "en" : "tr"];
  return (
    <section aria-labelledby="coverage-title" className="cc-panel" id="coverage" data-testid="threat-coverage" data-profile={coverage.profile}>
      <div className="cc-panel-head">
        <h2 id="coverage-title">{t.title}</h2>
        <span className="cc-chip">{t.profile[coverage.profile]}</span>
      </div>
      <p className="cc-catalog-lead">{t.lead} {t.noAlarm}</p>
      <dl className="cc-coverage-counts" aria-label={t.counts} data-testid="coverage-counts">
        {COVERAGE_STATES.map((s) => (
          <div key={s} data-state={s} title={t.stateHint[s]}>
            <dt><span className="cc-coverage-mark" data-state={s} aria-hidden />{t.state[s]}</dt>
            <dd>{coverage.counts[s]}</dd>
          </div>
        ))}
      </dl>
      <ul className="cc-coverage">
        {coverage.classes.map((row) => {
          const text = t.classes[row.id];
          return (
            <li key={row.id} data-testid="coverage-row" data-class={row.id} data-state={row.state}>
              <details>
                <summary>
                  <span className="cc-coverage-name">{text.name}</span>
                  <span className="cc-coverage-state" data-testid="coverage-state">
                    <span className="cc-coverage-mark" data-state={row.state} aria-hidden />{t.state[row.state]}
                  </span>
                  <span className="cc-coverage-sees">{text.sees}</span>
                  <Icon name="down" size={16} className="cc-disclosure-chevron" />
                </summary>
                <dl className="cc-coverage-more">
                  <div><dt>{t.columns.rule}</dt><dd data-testid="coverage-rule">{names(row.direct, locale) || t.noRule}</dd></div>
                  {row.indirect.length > 0 && <div><dt>{t.indirect}</dt><dd data-testid="coverage-indirect">{names(row.indirect, locale)}</dd></div>}
                  {row.sharesSignalWith.length > 0 && (
                    <div><dt>{t.shares}</dt><dd data-testid="coverage-shared">{row.sharesSignalWith.map((id) => t.classes[id].name).join(", ")}</dd></div>
                  )}
                  <div><dt>{t.blind}</dt><dd>{text.blind}</dd></div>
                  <div><dt>{t.normal}</dt><dd>{text.normal}</dd></div>
                </dl>
              </details>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
