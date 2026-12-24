"use client";

import { useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { formatDateTime } from "@/lib/format";
import { fmtNum, getDrift, type DriftItem } from "@/lib/ml";

import type { Column } from "../ui/data-table";
import { Notice } from "../ui/primitives";
import { CardSection, DriftChip, labelFor, LoadGate, useLoad, type MlLabels, MlTable } from "./shared";

function columns(labels: MlLabels): Column<DriftItem>[] {
  const t = labels.drift;
  return [
    {
      key: "model",
      header: t.columns.model,
      className: "font-mono text-xs",
      cell: (d) => (
        <span className="min-w-0 text-right break-all md:text-left">
          {d.model_id}
          <span className="block text-muted">{labels.origins[d.origin]}</span>
        </span>
      ),
    },
    { key: "metric", header: t.columns.metric, className: "text-xs", cell: (d) => <span data-testid="drift-metric">{labelFor(t.metrics, d.metric, labels.unknownValue)}</span> },
    { key: "feature", header: t.columns.feature, className: "font-mono text-xs", cell: (d) => <span className="break-all">{d.feature ?? "—"}</span> },
    { key: "value", header: t.columns.value, className: "font-mono text-xs", cell: (d) => <span data-testid="drift-value">{fmtNum(d.value, 4)}</span> },
    { key: "warn", header: t.columns.warn, className: "font-mono text-xs", cell: (d) => <span>{fmtNum(d.warn, 2)}</span> },
    { key: "alert", header: t.columns.alert, className: "font-mono text-xs", cell: (d) => <span>{fmtNum(d.alert, 2)}</span> },
    { key: "status", header: t.columns.status, cell: (d) => <DriftChip status={d.status} labels={labels} testId="drift-row-status" /> },
    { key: "rows", header: t.columns.rows, className: "font-mono text-xs", cell: (d) => <span>{d.rows}</span> },
    { key: "computed", header: t.columns.computed, className: "font-mono text-xs", cell: (d) => <span className="md:whitespace-nowrap">{formatDateTime(d.computed_at)}</span> },
  ];
}

export function DriftPanel({ labels }: { labels: MlLabels }) {
  const { request } = useSession();
  const t = labels.drift;
  const [retry, setRetry] = useState(0);
  const drift = useLoad((s) => getDrift(request, s), [request, retry]);

  return (
    <CardSection title={t.title} lead={t.lead} testId="drift-section">
      <div className="space-y-6">
        <Notice tone="info" testId="drift-note" live={false}>
          {t.note}
        </Notice>
        <LoadGate prefix="drift" load={drift} labels={labels} onRetry={() => setRetry((n) => n + 1)} loadingLabel={t.loading}>
          {(report) =>
            report.items.length === 0 ? (
              <div className="card-surface p-6 sm:p-8" role="status" data-testid="drift-empty">
                <p className="font-display text-xl font-semibold text-fg">{t.empty.title}</p>
                <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">{t.empty.body}</p>
              </div>
            ) : (
              <div className="space-y-4" data-testid="drift-state" data-state="ready">
                <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
                  <span>{t.overall}:</span>
                  <DriftChip status={report.overall} labels={labels} testId="drift-overall" />
                </p>
                <p className="text-xs text-muted">{labels.workbench.metricKey}</p>
                <p className="text-xs text-muted">{labels.workbench.lastDrift} · {
                  formatDateTime(report.items.reduce((latest, row) => Date.parse(row.computed_at) > Date.parse(latest) ? row.computed_at : latest, report.items[0]!.computed_at))
                }</p>
                <MlTable
                  columns={columns(labels)}
                  rows={report.items}
                  rowKey={(d) => `${d.model_id}|${d.origin}|${d.metric}|${d.feature ?? ""}`}
                  rowTestId="drift-row"
                  label={t.title}
                  testId="drift-table"
                  rowAttrs={(d) => ({ "data-status": d.status, "data-metric": d.metric })}
                />
              </div>
            )
          }
        </LoadGate>
      </div>
    </CardSection>
  );
}
