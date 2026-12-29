"use client";

import type { DetectorCatalog } from "@/lib/detections";
import { pick } from "@/lib/detections";
import { formatDateTime } from "@/lib/format";

import { Icon } from "@/components/shell/icons";

import type { DetectionLabels } from "./signal-detail";

function value(v: unknown): string {
  if (Array.isArray(v)) return v.length ? v.join(", ") : "—";
  return typeof v === "string" || typeof v === "number" || typeof v === "boolean" ? String(v) : "—";
}

/** What each detector is, whether it runs and what it has produced; telemetry, rules and versions stay one click away. */
export function DetectorCatalogView({ catalog, labels, locale }: { catalog: DetectorCatalog; labels: DetectionLabels; locale: string }) {
  const t = labels.catalog;
  const n = (v: number) => v.toLocaleString(locale);
  const recorded = catalog.scope === "recorded_runs";
  return (
    <section aria-labelledby="detector-catalog-title" className="cc-panel" data-testid="detector-catalog" data-scope={catalog.scope}>
      <div className="cc-panel-head">
        <h2 id="detector-catalog-title">{recorded ? t.recordedTitle : t.title}</h2>
        <span className="cc-chip" data-testid="analysis-method" data-method="rules">{t.method}</span>
        {recorded ? (
          <p className="cc-panel-tools cc-catalog-worker" data-testid="recorded-status">
            <span className="cc-mono-muted">{t.recordedRuns}: {n(catalog.worker.messages_committed ?? 0)}</span>
          </p>
        ) : <p className="cc-panel-tools cc-catalog-worker" data-testid="worker-status" data-state={catalog.worker.state}>
          <span className="cc-state-line" data-state={catalog.worker.state}>
            <span className="cc-source-dot" aria-hidden />{t.worker}: {t.workerState[catalog.worker.state]}
          </span>
          {catalog.worker.last_checkpoint_at && <span className="cc-mono-muted">{t.lastCheckpoint} {formatDateTime(catalog.worker.last_checkpoint_at)}</span>}
        </p>}
      </div>
      <p className="cc-catalog-lead">{recorded ? t.recordedLead : t.lead} {t.methodNote}</p>
      <ul className="cc-catalog">
        {catalog.detectors.map((d) => (
          <li key={d.id} data-testid="detector-card" data-detector={d.id} data-status={d.status}>
            <div className="cc-catalog-head">
              <h3>{pick(d.name, locale)}</h3>
              <span className="cc-pill" data-status={d.status} data-testid="detector-status" data-value={d.status}>{t.status[d.status]}</span>
            </div>
            <p className="cc-catalog-text">{pick(d.description, locale)}</p>
            <dl className="cc-catalog-stats">
              <div><dt>{t.signals}</dt><dd data-testid="detector-signals">{n(d.signals_visible)}</dd></div>
              <div><dt>{t.windows}</dt><dd data-testid="detector-windows">{n(d.windows_evaluated)}</dd></div>
              <div><dt>{t.late}</dt><dd>{n(d.late_observations)}</dd></div>
              <div><dt>{t.overflow}</dt><dd>{n(d.overflow)}</dd></div>
            </dl>
            <details className="cc-catalog-more">
              <summary><Icon name="down" size={14} className="cc-disclosure-chevron" />{t.details}</summary>
              <dl className="cc-kv">
                <dt>{t.telemetry}</dt><dd>{d.telemetry.join(", ") || "—"}</dd>
                <dt>{t.techniques}</dt><dd>{d.techniques.join(", ") || "—"}</dd>
                <dt>{t.rules}</dt><dd><code>{d.rules.join(", ") || "—"}</code></dd>
                <dt>{t.version}</dt><dd>{d.version}{d.config_version ? ` · ${t.configVersion} ${d.config_version}` : ""}</dd>
              </dl>
            </details>
            {d.config && (
              <details className="cc-catalog-more" data-testid="detector-config">
                <summary><Icon name="down" size={14} className="cc-disclosure-chevron" />{t.thresholds}</summary>
                <dl className="cc-kv">
                  {Object.entries(d.config).map(([k, v]) => <div key={k} className="contents"><dt><code>{k}</code></dt><dd><code>{value(v)}</code></dd></div>)}
                </dl>
              </details>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
