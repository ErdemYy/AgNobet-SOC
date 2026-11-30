"use client";

import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { format, formatDateTime } from "@/lib/format";
import {
  ABOVE_FILTERS,
  ANOMALY_STATUSES,
  EMPTY_ANOMALY_FILTERS,
  fmtNum,
  isAnomalyFiltered,
  listAnomalies,
  PAGE_SIZE,
  ML_ORIGINS,
  type AnomalyFilters,
  type AnomalyItem,
  type Page,
} from "@/lib/ml";

import type { Column } from "../ui/data-table";
import { Chip, Notice, SelectField } from "../ui/primitives";
import { CardSection, ExplorerResults, FilterButtons, useLoad, type MlLabels, MlTable } from "./shared";

const STATUS_TONE = { scored: "primary", insufficient_baseline: "muted", excluded_shared: "muted" } as const;

function columns(labels: MlLabels): Column<AnomalyItem>[] {
  const t = labels.anomalies;
  return [
    {
      key: "host",
      header: t.columns.host,
      className: "font-mono text-xs",
      cell: (a) => (
        <span className="min-w-0 text-right break-all md:text-left" data-testid="anomaly-host">
          {a.host}
          {a.is_synthetic && <span className="block text-muted">{labels.labBadge}</span>}
        </span>
      ),
    },
    {
      key: "window",
      header: t.columns.window,
      className: "font-mono text-xs",
      cell: (a) => (
        <span className="text-right md:text-left">
          <span className="block md:whitespace-nowrap">{formatDateTime(a.window_start)}</span>
          <span className="block text-muted md:whitespace-nowrap">{formatDateTime(a.window_end)}</span>
        </span>
      ),
    },
    {
      key: "status",
      header: t.columns.status,
      cell: (a) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <Chip tone={STATUS_TONE[a.status]} testId="anomaly-status" data={a.status}>
            {t.statuses[a.status]}
          </Chip>
          {a.status !== "scored" && (
            <span className="max-w-xs text-right text-[11px] leading-snug text-muted md:text-left" data-testid="anomaly-status-note">
              {t.statusNotes[a.status]}
            </span>
          )}
          {a.status === "scored" ? (
            <Chip tone={a.anomalous ? "warning" : "muted"} testId="anomaly-flag" data={String(a.anomalous)}>
              {a.anomalous ? t.anomalous : t.normal}
            </Chip>
          ) : <span className="text-xs text-muted">{labels.workbench.unscored}</span>}
        </span>
      ),
    },
    {
      key: "score",
      header: t.columns.score,
      className: "font-mono text-xs",
      cell: (a) => <span data-testid="anomaly-score">{fmtNum(a.score, 2)}</span>,
    },
    {
      key: "history",
      header: t.columns.history,
      className: "font-mono text-xs",
      cell: (a) => <span>{format(t.historyWindows, { n: a.history_windows })}</span>,
    },
    {
      key: "deviations",
      header: t.columns.deviations,
      className: "text-xs",
      cell: (a) =>
        a.deviations.length === 0 ? (
          <span className="text-muted">{t.noDeviations}</span>
        ) : (
          <ul className="min-w-0 space-y-0.5 text-right font-mono text-[11px] [overflow-wrap:anywhere] md:text-left" data-testid="anomaly-deviations">
            {a.deviations.map((d) => (
              <li key={d.feature} data-feature={d.feature}>
                {format(t.deviation, { feature: d.feature, z: fmtNum(d.z, 1), value: fmtNum(d.value, 2), median: fmtNum(d.baseline_median, 2) })}
              </li>
            ))}
          </ul>
        ),
    },
  ];
}

export function AnomaliesPanel({ labels }: { labels: MlLabels }) {
  const { request } = useSession();
  const t = labels.anomalies;
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState<AnomalyFilters>(EMPTY_ANOMALY_FILTERS);
  const [filters, setFilters] = useState<AnomalyFilters>(EMPTY_ANOMALY_FILTERS);
  const [offset, setOffset] = useState(0);

  const page = useLoad<Page<AnomalyItem>>((s) => listAnomalies(request, filters, offset, s), [request, reload, filters, offset]);

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      setOffset(0);
      setFilters(draft);
    },
    [draft],
  );
  const reset = useCallback(() => {
    setDraft(EMPTY_ANOMALY_FILTERS);
    setFilters(EMPTY_ANOMALY_FILTERS);
    setOffset(0);
  }, []);

  const set = <K extends keyof AnomalyFilters>(key: K, value: string) => setDraft((d) => ({ ...d, [key]: value as AnomalyFilters[K] }));
  const any = { value: "", label: t.filters.any };

  return (
    <CardSection title={t.title} lead={t.lead} testId="anomalies-section">
      <div className="space-y-6">
        <Notice tone="info" testId="anomalies-note" live={false}>
          {t.note}
        </Notice>

        <form role="search" aria-label={t.filters.label} onSubmit={apply} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" data-testid="anomaly-filters">
          <SelectField label={t.filters.status} value={draft.status} options={[any, ...ANOMALY_STATUSES.map((s) => ({ value: s, label: t.statuses[s] }))]} onChange={(e) => set("status", e.target.value)} data-testid="filter-status" />
          <SelectField
            label={t.filters.anomalous}
            value={draft.anomalous}
            options={ABOVE_FILTERS.map((v) => ({ value: v, label: v === "" ? t.filters.any : t.filters.anomalousOptions[v] }))}
            onChange={(e) => set("anomalous", e.target.value)}
            data-testid="filter-anomalous"
          />
          <SelectField label={t.filters.origin} value={draft.origin} options={[any, ...ML_ORIGINS.map((o) => ({ value: o, label: labels.origins[o] }))]} onChange={(e) => set("origin", e.target.value)} data-testid="filter-origin" />
          <FilterButtons apply={t.filters.apply} reset={t.filters.reset} onReset={reset} />
        </form>

        <ExplorerResults<AnomalyItem>
          prefix="anomalies"
          load={page}
          filtered={isAnomalyFiltered(filters)}
          offset={offset}
          pageSize={PAGE_SIZE}
          states={{ ...t.states, errorTitle: labels.states.errorTitle, unavailableTitle: labels.states.unavailableTitle, unavailableBody: labels.states.unavailableBody, retry: labels.states.retry }}
          errors={labels.errors}
          paging={labels.paging}
          pagingLabel={t.paging}
          loadingLabel={t.loading}
          onOffset={setOffset}
          onReload={() => setReload((n) => n + 1)}
        >
          {(items) => (
            <MlTable
              columns={columns(labels)}
              rows={items}
              rowKey={(a) => a.id}
              rowTestId="anomaly-row"
              label={t.title}
              testId="anomalies-table"
              rowAttrs={(a) => ({ "data-id": a.id, "data-status": a.status, "data-anomalous": String(a.anomalous) })}
            />
          )}
        </ExplorerResults>
      </div>
    </CardSection>
  );
}
