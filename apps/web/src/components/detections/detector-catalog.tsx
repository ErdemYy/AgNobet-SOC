"use client";

import type { DetectorCatalog } from "@/lib/detections";
import { pick } from "@/lib/detections";
import { formatDateTime } from "@/lib/format";

import { Chip } from "../ui/primitives";
import type { DetectionLabels } from "./signal-detail";

const STATUS_TONE = { enabled: "success", disabled: "muted", not_deployed: "warning" } as const;
const WORKER_TONE = { active: "success", idle: "muted", never_run: "warning" } as const;

function value(v: unknown): string {
  if (Array.isArray(v)) return v.length ? v.join(", ") : "—";
  return typeof v === "string" || typeof v === "number" || typeof v === "boolean" ? String(v) : "—";
}

export function DetectorCatalogView({ catalog, labels, locale }: { catalog: DetectorCatalog; labels: DetectionLabels; locale: string }) {
  const t = labels.catalog;
  return (
    <section aria-labelledby="detector-catalog-title" className="space-y-4" data-testid="detector-catalog">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="detector-catalog-title" className="font-display text-2xl font-semibold tracking-tight text-fg">
            {t.title}
          </h2>
          <p className="mt-1 text-sm text-muted">{t.lead}</p>
        </div>
        <p className="flex items-center gap-2 font-mono text-xs text-muted" data-testid="worker-status" data-state={catalog.worker.state}>
          {t.worker}: <Chip tone={WORKER_TONE[catalog.worker.state]}>{t.workerState[catalog.worker.state]}</Chip>
          {catalog.worker.last_checkpoint_at && (
            <span>
              · {t.lastCheckpoint} {formatDateTime(catalog.worker.last_checkpoint_at)}
            </span>
          )}
        </p>
      </div>
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {catalog.detectors.map((d) => (
          <li key={d.id} className="card-surface flex min-w-0 flex-col gap-3 p-5" data-testid="detector-card" data-detector={d.id} data-status={d.status}>
            <div className="flex items-start justify-between gap-3">
              <h3 className="font-display text-lg font-semibold text-fg">{pick(d.name, locale)}</h3>
              <Chip tone={STATUS_TONE[d.status]} testId="detector-status" data={d.status}>
                {t.status[d.status]}
              </Chip>
            </div>
            <p className="text-sm leading-relaxed text-muted">{pick(d.description, locale)}</p>
            <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-3 gap-y-1 font-mono text-[11px]">
              <dt className="text-muted">{t.telemetry}</dt>
              <dd className="break-all text-fg">{d.telemetry.join(", ")}</dd>
              <dt className="text-muted">{t.techniques}</dt>
              <dd className="text-fg">{d.techniques.join(", ")}</dd>
              <dt className="text-muted">{t.rules}</dt>
              <dd className="break-all text-fg">{d.rules.join(", ")}</dd>
              <dt className="text-muted">{t.version}</dt>
              <dd className="text-fg">
                {d.version}
                {d.config_version ? ` · ${t.configVersion} ${d.config_version}` : ""}
              </dd>
              <dt className="text-muted">{t.windows}</dt>
              <dd className="text-fg" data-testid="detector-windows">{d.windows_evaluated}</dd>
              <dt className="text-muted">{t.signals}</dt>
              <dd className="text-fg" data-testid="detector-signals">{d.signals_visible}</dd>
              <dt className="text-muted">{t.late}</dt>
              <dd className="text-fg">{d.late_observations}</dd>
              <dt className="text-muted">{t.overflow}</dt>
              <dd className="text-fg">{d.overflow}</dd>
            </dl>
            {d.config && (
              <details className="text-[11px]" data-testid="detector-config">
                <summary className="cursor-pointer font-mono tracking-wide text-primary uppercase">{t.thresholds}</summary>
                <dl className="mt-2 grid grid-cols-[minmax(0,auto)_1fr] gap-x-3 gap-y-0.5 font-mono">
                  {Object.entries(d.config).map(([k, v]) => (
                    <div key={k} className="contents">
                      <dt className="break-all text-muted">{k}</dt>
                      <dd className="break-all text-fg">{value(v)}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
