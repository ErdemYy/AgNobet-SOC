"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";

import { useSession } from "@/components/auth/session-provider";
import { formatDateTime } from "@/lib/format";
import { getHealth, limitationsOf, MODEL_STATUSES, type ModelItem } from "@/lib/ml";

import { Chip, Notice } from "../ui/primitives";
import { MetricCard } from "../ui/soc";
import { DriftChip, Eyebrow, labelFor, LoadGate, useLoad, type MlLabels } from "./shared";

function Stat({ label, value, note, testId }: { label: string; value: string; note: ReactNode; testId: string }) {
  return <MetricCard label={label} value={value} note={note} testId={testId} />;
}

export function OverviewPanel({ labels, locale, models, onShowModels }: { labels: MlLabels; locale: string; models: ModelItem[] | undefined; onShowModels: () => void }) {
  const { request } = useSession();
  const t = labels.overview;
  const [retry, setRetry] = useState(0);
  const health = useLoad((s) => getHealth(request, s), [request, retry]);

  return (
    <LoadGate prefix="ml-overview" load={health} labels={labels} onRetry={() => setRetry((n) => n + 1)} loadingLabel={labels.states.loading} rows={4}>
      {(h) => {
        const noModels = MODEL_STATUSES.every((s) => (h.models[s] ?? 0) === 0);
        const driftEntries = Object.entries(h.drift);
        const hostEntries = Object.entries(h.host_windows);
        return (
          <div className="space-y-6" data-testid="ml-overview-state" data-state="ready">
            {noModels && (
              <Notice tone="info" testId="ml-empty-hint" live={false}>
                {t.emptyHint}
              </Notice>
            )}

            <section aria-label={t.label} className="space-y-4" data-testid="ml-summary">
              <div className="soc-metric-grid">
                <Stat
                  label={t.operational}
                  value={h.operational_inference === "enabled" ? t.enabled : t.disabled}
                  note={h.operational_detail ? <span data-code={h.operational_detail}>{labelFor(t.details, h.operational_detail, labels.unknownValue)}</span> : t.operationalNote}
                  testId="summary-operational"
                />
                <Stat label={t.activeModel} value={h.active_model ?? t.noActiveModel} note={t.operationalNote} testId="summary-active-model" />
                <Stat label={t.researchRows} value={process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? "—" : String(h.research_inference_rows)} note={t.researchRowsNote} testId="summary-research-rows" />
                <Stat label={t.abstained} value={process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? "—" : String(h.abstained_rows)} note={t.abstainedNote} testId="summary-abstained" />
              </div>

              <div className="grid gap-4 lg:grid-cols-3">
                <div className="card-surface p-5">
                  <Eyebrow>{t.models}</Eyebrow>
                  <p className="mt-2 text-lg font-semibold text-fg" data-testid="ml-registry-total">
                    {MODEL_STATUSES.reduce((sum, key) => sum + (h.models[key] ?? 0), 0).toLocaleString(locale)}
                  </p>
                  <ul className="mt-3 flex flex-wrap gap-1.5" aria-label={t.models} data-testid="ml-model-counts">
                    {MODEL_STATUSES.map((s) => (
                      <li key={s} data-status={s} data-count={h.models[s] ?? 0}>
                        <Chip tone="muted">
                          {labels.modelStatus[s]} {h.models[s] ?? 0}
                        </Chip>
                      </li>
                    ))}
                  </ul>
                  {models?.length ? <ul className="mt-3 space-y-1 text-xs">
                    {models.map(model => <li key={model.id}><Link href={`/ml/models/${encodeURIComponent(model.id)}`} className="break-all text-primary underline">{model.id}</Link> · {model.version}</li>)}
                  </ul> : null}
                  <button type="button" onClick={onShowModels} className="mt-4 font-mono text-xs tracking-wide text-primary uppercase underline-offset-2 hover:underline" data-testid="ml-view-models">
                    {labels.tabs.models}
                  </button>
                </div>

                <div className="card-surface p-5">
                  <Eyebrow>{t.drift}</Eyebrow>
                  {driftEntries.length === 0 ? (
                    <p className="mt-2 text-sm text-muted" data-testid="ml-drift-none">
                      {t.driftNone}
                    </p>
                  ) : (
                    <ul className="mt-3 space-y-2" data-testid="ml-drift-summary">
                      {driftEntries.map(([key, status]) => (
                        <li key={key} className="flex flex-wrap items-center justify-between gap-2" data-key={key} data-status={status}>
                          <span className="min-w-0 font-mono text-xs break-all text-muted">{key}</span>
                          <DriftChip status={status} labels={labels} testId="ml-drift-chip" />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="card-surface p-5">
                  <Eyebrow>{t.hostWindows}</Eyebrow>
                  {hostEntries.length === 0 ? (
                    <p className="mt-2 text-sm text-muted" data-testid="ml-host-none">
                      {t.hostWindowsNone}
                    </p>
                  ) : (
                    <ul className="mt-3 flex flex-wrap gap-1.5" data-testid="ml-host-windows">
                      {hostEntries.map(([k, n]) => (
                        <li key={k} data-key={k} data-count={n}>
                          <Chip tone={k === "anomalous" ? "warning" : "muted"}>
                            {labelFor(t.hostWindowLabels, k, labels.unknownValue)} {n}
                          </Chip>
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="mt-3 text-xs text-muted">{labels.workbench.latestAnomaly} · {formatDateTime(h.last_anomaly_at, labels.never)}</p>
                </div>
              </div>

              <div className="grid gap-4 lg:grid-cols-3">
                <div className="card-surface p-5">
                  <Eyebrow>{t.lastInference}</Eyebrow>
                  <p className="mt-2 font-mono text-sm text-fg" data-testid="summary-last-inference">
                    {h.last_inference_at ? formatDateTime(h.last_inference_at) : labels.never}
                  </p>
                </div>
                <Stat label={labels.workbench.explained} value={h.explained_rows?.toLocaleString(locale) ?? labels.none} note={labels.workbench.scopeNote} testId="summary-explanations" />
                <div className="card-surface p-5">
                  <Eyebrow>{t.signals}</Eyebrow>
                  <p className="mt-2 font-mono text-sm text-fg" data-testid="summary-signals">
                    {t.signalsValue}
                  </p>
                  <p className="mt-2 text-xs leading-relaxed text-muted">{t.signalsNote}</p>
                </div>
              </div>
            </section>

            <section aria-label={t.limitations} className="card-surface p-5 sm:p-6" data-testid="ml-limitations">
              <h2 className="font-display text-xl font-semibold text-fg">{t.limitations}</h2>
              <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted">
                {limitationsOf(h.limitations, locale).map((text, i) => (
                  <li key={i} data-testid="ml-limitation">
                    {text}
                  </li>
                ))}
              </ul>
            </section>
          </div>
        );
      }}
    </LoadGate>
  );
}
