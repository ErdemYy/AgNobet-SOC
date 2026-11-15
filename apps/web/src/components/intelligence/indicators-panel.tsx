"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { format, formatDateTime } from "@/lib/format";
import {
  checkQuery,
  EMPTY_INDICATOR_FILTERS,
  INDICATOR_SORTS,
  INDICATOR_STATUS_FILTERS,
  INDICATOR_TYPES,
  isIndicatorFiltered,
  listIndicators,
  PAGE_SIZE,
  type IndicatorFilters,
  type IndicatorItem,
  type IndicatorPage,
  type ProviderItem,
} from "@/lib/intelligence";

import { DataTable, type Column } from "../ui/data-table";
import { Chip, SelectField, TextField } from "../ui/primitives";
import { CardSection, ExplorerResults, FilterButtons, LINK_BUTTON, providerNames, providerOptions, useLoad, type IntelLabels, type Load } from "./shared";

/** Provider-reported confidence: the provider's own value with its caveat, or "not published". Never a probability. */
export function ConfidenceText({ value, notPublished, template }: { value: number | null; notPublished: string; template: string }) {
  return value === null ? (
    <span className="text-muted" data-testid="indicator-confidence" data-published="false">
      {notPublished}
    </span>
  ) : (
    <span data-testid="indicator-confidence" data-published="true">
      {format(template, { n: value })}
    </span>
  );
}

export function IndicatorStatusChip({ status, labels }: { status: IndicatorItem["status"]; labels: IntelLabels }) {
  return (
    <Chip tone={status === "active" ? "success" : "muted"} testId="indicator-status" data={status}>
      {labels.indicators.status[status]}
    </Chip>
  );
}

export function IndicatorsPanel({ labels, providers }: { labels: IntelLabels; providers: Load<ProviderItem[]> }) {
  const { request } = useSession();
  const t = labels.indicators;
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState<IndicatorFilters>(EMPTY_INDICATOR_FILTERS);
  const [filters, setFilters] = useState<IndicatorFilters>(EMPTY_INDICATOR_FILTERS);
  const [offset, setOffset] = useState(0);
  const [qError, setQError] = useState<string | null>(null);

  const page = useLoad<IndicatorPage>((s) => listIndicators(request, filters, offset, s), [request, reload, filters, offset]);
  const names = providerNames(providers);

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      const q = checkQuery(draft.q);
      if (!q.ok) {
        // The server answers 422 for these; do not send what it would reject.
        setQError(t.filters.qInvalid);
        return;
      }
      setQError(null);
      setOffset(0);
      setFilters({ ...draft, q: q.value });
    },
    [draft, t.filters.qInvalid],
  );

  const reset = useCallback(() => {
    setQError(null);
    setDraft(EMPTY_INDICATOR_FILTERS);
    setFilters(EMPTY_INDICATOR_FILTERS);
    setOffset(0);
  }, []);

  const set = <K extends keyof IndicatorFilters>(key: K, value: string) => setDraft((d) => ({ ...d, [key]: value as IndicatorFilters[K] }));
  const any = { value: "", label: t.filters.any };

  // Five columns: related fields share a cell so the table fits 768px (DataTable
  // stacks to cards below md).
  const columns: Column<IndicatorItem>[] = [
    {
      key: "value",
      header: `${t.columns.type} · ${t.columns.value}`,
      cell: (i) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block font-mono text-[11px] text-muted" data-testid="indicator-type" data-value={i.type}>
            {labels.types[i.type]}
          </span>
          <span className="block font-mono text-xs break-all text-fg" data-testid="indicator-value">
            {i.value}
          </span>
          {!i.matchable && (
            <span className="mt-1 inline-block" data-testid="indicator-not-matchable">
              <Chip tone="muted">{labels.notMatchable}</Chip>
            </span>
          )}
        </span>
      ),
    },
    {
      key: "providers",
      header: `${t.columns.providers} · ${t.columns.confidence}`,
      className: "text-xs",
      cell: (i) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block [overflow-wrap:anywhere]" data-testid="indicator-providers">
            {i.providers.map((p) => names.get(p) ?? p).join(", ") || labels.none}
          </span>
          <span className="block font-mono text-[11px] text-muted">
            <ConfidenceText value={i.max_provider_confidence} notPublished={t.confidenceNotPublished} template={t.confidenceValue} />
          </span>
        </span>
      ),
    },
    {
      key: "classification",
      header: `${t.columns.classification} · ${t.columns.status}`,
      className: "text-xs",
      cell: (i) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <span className="[overflow-wrap:anywhere]" data-testid="indicator-classification">
            {/* Feed-derived text: always rendered as plain text. */}
            {i.classifications.length > 0 ? i.classifications.join(", ") : labels.none}
          </span>
          <IndicatorStatusChip status={i.status} labels={labels} />
          <span className="font-mono text-[11px] text-muted">{format(t.sources, { n: i.active_sources, total: i.sources })}</span>
        </span>
      ),
    },
    {
      key: "seen",
      header: `${t.columns.seen} · ${t.columns.expires}`,
      className: "font-mono text-xs",
      cell: (i) => (
        <span className="text-right md:text-left">
          <span className="block">
            {t.first}: {formatDateTime(i.first_seen)}
          </span>
          <span className="block text-muted">
            {t.last}: {formatDateTime(i.last_seen)}
          </span>
          <span className="block text-muted" data-testid="indicator-expires">
            {t.columns.expires}: {i.expires_at ? formatDateTime(i.expires_at) : t.expiresNone}
          </span>
        </span>
      ),
    },
    {
      key: "actions",
      header: t.columns.actions,
      unlabeled: true,
      cell: (i) => (
        <Link href={`/intelligence/indicators/${i.id}`} className={LINK_BUTTON} data-testid="indicator-open" aria-label={format(t.openAria, { value: i.value })}>
          {t.open}
        </Link>
      ),
    },
  ];

  return (
    <CardSection title={t.title} lead={t.lead} testId="indicators-section">
      <div className="space-y-6">
        <form role="search" aria-label={t.filters.label} onSubmit={apply} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="indicator-filters" noValidate>
          <SelectField label={t.filters.type} value={draft.type} options={[any, ...INDICATOR_TYPES.map((i) => ({ value: i, label: labels.types[i] }))]} onChange={(e) => set("type", e.target.value)} data-testid="filter-type" />
          <SelectField label={t.filters.provider} value={draft.provider} options={providerOptions(providers, t.filters.any)} onChange={(e) => set("provider", e.target.value)} data-testid="filter-provider" />
          <SelectField label={t.filters.status} value={draft.status} options={INDICATOR_STATUS_FILTERS.map((s) => ({ value: s, label: t.filters.statuses[s] }))} onChange={(e) => set("status", e.target.value)} data-testid="filter-status" />
          <SelectField label={t.filters.sort} value={draft.sort} options={INDICATOR_SORTS.map((s) => ({ value: s, label: t.filters.sorts[s] }))} onChange={(e) => set("sort", e.target.value)} data-testid="filter-sort" />
          <div className="sm:col-span-2 lg:col-span-4">
            <TextField
              label={t.filters.q}
              hint={t.filters.qHint}
              error={qError}
              value={draft.q}
              onChange={(e) => set("q", e.target.value)}
              maxLength={300}
              spellCheck={false}
              autoComplete="off"
              data-testid="filter-q"
            />
          </div>
          <FilterButtons apply={t.filters.apply} reset={t.filters.reset} onReset={reset} />
        </form>

        <ExplorerResults<IndicatorItem>
          prefix="indicators"
          load={page}
          filtered={isIndicatorFiltered(filters)}
          offset={offset}
          pageSize={PAGE_SIZE}
          states={t.states}
          errors={labels.errors}
          paging={labels.paging}
          pagingLabel={t.paging}
          loadingLabel={t.loading}
          onOffset={setOffset}
          onReload={() => setReload((n) => n + 1)}
        >
          {(items) => (
            <DataTable
              columns={columns}
              rows={items}
              rowKey={(i) => i.id}
              rowTestId="indicator-row"
              label={t.title}
              testId="indicators-table"
              rowAttrs={(i) => ({ "data-id": i.id, "data-type": i.type, "data-status": i.status })}
            />
          )}
        </ExplorerResults>
      </div>
    </CardSection>
  );
}
