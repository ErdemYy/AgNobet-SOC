"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { format, formatDateTime } from "@/lib/format";
import {
  EMPTY_MATCH_FILTERS,
  INDICATOR_TYPES,
  isMatchFiltered,
  listMatches,
  MATCH_FIELDS,
  MATCH_METHODS,
  MATCH_STATUS_FILTERS,
  PAGE_SIZE,
  SIGNAL_ORIGINS,
  type MatchFilters,
  type MatchItem,
  type MatchPage,
  type ProviderItem,
} from "@/lib/intelligence";

import { DataTable, type Column } from "../ui/data-table";
import { Chip, SelectField } from "../ui/primitives";
import {
  CardSection,
  ExplorerResults,
  FilterButtons,
  LabBadge,
  labelFor,
  MethodChip,
  providerNames,
  providerOptions,
  shortHash,
  useLoad,
  type IntelLabels,
  type Load,
} from "./shared";

/** Columns shared by the match explorer and the indicator detail (which hides the indicator column). */
export function matchColumns(labels: IntelLabels, names: ReadonlyMap<string, string>, opts: { withIndicator: boolean } = { withIndicator: true }): Column<MatchItem>[] {
  const t = labels.matches;
  const columns: Column<MatchItem>[] = [
    {
      key: "entity",
      header: t.columns.entity,
      cell: (m) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block font-mono text-xs break-all text-fg" data-testid="match-entity">
            {m.observed_value}
          </span>
          <span className="mt-0.5 flex flex-wrap items-center justify-end gap-1.5 md:justify-start">
            <span className="font-mono text-[11px] text-muted" data-testid="match-field" data-value={m.field}>
              {labelFor(t.fields, m.field, labels.unknownValue)}
            </span>
            {m.is_synthetic && <LabBadge labels={labels} />}
          </span>
        </span>
      ),
    },
    {
      key: "indicator",
      header: t.columns.indicator,
      cell: (m) => (
        <span className="min-w-0 text-right md:text-left">
          <Link
            href={`/intelligence/indicators/${m.indicator_id}`}
            className="block font-mono text-xs break-all text-primary underline-offset-2 hover:underline"
            data-testid="match-indicator"
            aria-label={`${t.openIndicator}: ${m.indicator_value}`}
          >
            {m.indicator_value}
          </Link>
          <span className="mt-0.5 block font-mono text-[11px] text-muted [overflow-wrap:anywhere]">
            {labels.types[m.indicator_type]} · {m.providers.map((p) => names.get(p) ?? p).join(", ")}
          </span>
        </span>
      ),
    },
    {
      key: "method",
      header: t.columns.method,
      cell: (m) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <MethodChip method={m.method} labels={labels} />
          {m.method !== "exact" && <span className="max-w-xs text-right text-[11px] leading-snug text-muted md:text-left">{t.methodNotes[m.method]}</span>}
        </span>
      ),
    },
    {
      key: "provenance",
      header: t.columns.provenance,
      className: "font-mono text-[11px] text-muted",
      cell: (m) => (
        <span className="min-w-0 text-right md:text-left" data-testid="match-provenance">
          <span className="block text-fg">{format(t.engine, { engine: m.engine, event: m.engine_event_type })}</span>
          <span className="block [overflow-wrap:anywhere]">{format(t.logLine, { file: m.log_file, line: m.line_number })}</span>
          <span className="block" title={m.record_sha256}>
            {format(t.sha, { hash: shortHash(m.record_sha256) })}
          </span>
          <span className="block [overflow-wrap:anywhere]">{format(t.run, { pcap: m.pcap_name ?? shortHash(m.run_id, 8) })}</span>
          {m.sensor_name && <span className="block [overflow-wrap:anywhere]">{format(t.sensor, { name: m.sensor_name })}</span>}
          <span className="block [overflow-wrap:anywhere]">
            {format(t.flow, { src: m.src_ip, dst: m.dst_port !== null ? `${m.dst_ip}:${m.dst_port}` : m.dst_ip })}
          </span>
        </span>
      ),
    },
    {
      key: "observed",
      header: t.columns.observed,
      className: "font-mono text-xs",
      cell: (m) => (
        <span className="text-right md:text-left">
          <span className="block lg:whitespace-nowrap" data-testid="match-observed-at">
            {t.observedAt}: {formatDateTime(m.observed_at)}
          </span>
          <span className="block text-muted lg:whitespace-nowrap">
            {t.matchedAt}: {formatDateTime(m.matched_at)}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: `${t.columns.status} · ${t.columns.signal}`,
      cell: (m) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <Chip tone={m.status === "withdrawn" ? "warning" : "success"} testId="match-status" data={m.status}>
            {t.status[m.status]}
          </Chip>
          {m.status === "withdrawn" && (
            <span className="max-w-xs text-right text-[11px] leading-snug text-warning md:text-left" data-testid="match-withdrawn">
              {m.withdrawn_at ? `${format(t.withdrawnAt, { when: formatDateTime(m.withdrawn_at) })} · ` : ""}
              {t.withdrawnNote}
            </span>
          )}
          {m.signal_id ? (
            <Link href="/detections" className="font-mono text-[11px] text-primary underline-offset-2 hover:underline" data-testid="match-signal" title={m.signal_id}>
              {t.signalLink} ({format(t.signalId, { id: shortHash(m.signal_id, 8) })})
            </Link>
          ) : (
            <span className="font-mono text-[11px] text-muted" data-testid="match-signal-none">
              {t.columns.signal}: {t.signalNone}
            </span>
          )}
        </span>
      ),
    },
  ];
  return opts.withIndicator ? columns : columns.filter((c) => c.key !== "indicator");
}

export function MatchesPanel({ labels, providers }: { labels: IntelLabels; providers: Load<ProviderItem[]> }) {
  const { request } = useSession();
  const t = labels.matches;
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState<MatchFilters>(EMPTY_MATCH_FILTERS);
  const [filters, setFilters] = useState<MatchFilters>(EMPTY_MATCH_FILTERS);
  const [offset, setOffset] = useState(0);

  const page = useLoad<MatchPage>((s) => listMatches(request, filters, offset, s), [request, reload, filters, offset]);

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      setOffset(0);
      setFilters(draft);
    },
    [draft],
  );
  const reset = useCallback(() => {
    setDraft(EMPTY_MATCH_FILTERS);
    setFilters(EMPTY_MATCH_FILTERS);
    setOffset(0);
  }, []);

  const set = <K extends keyof MatchFilters>(key: K, value: string) => setDraft((d) => ({ ...d, [key]: value as MatchFilters[K] }));
  const any = { value: "", label: t.filters.any };
  const names = providerNames(providers);

  return (
    <CardSection title={t.title} lead={t.lead} testId="matches-section">
      <div className="space-y-6">
        <form role="search" aria-label={t.filters.label} onSubmit={apply} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="match-filters">
          <SelectField label={t.filters.field} value={draft.field} options={[any, ...MATCH_FIELDS.map((f) => ({ value: f, label: t.fields[f] }))]} onChange={(e) => set("field", e.target.value)} data-testid="filter-field" />
          <SelectField label={t.filters.method} value={draft.method} options={[any, ...MATCH_METHODS.map((m) => ({ value: m, label: t.methods[m] }))]} onChange={(e) => set("method", e.target.value)} data-testid="filter-method" />
          <SelectField label={t.filters.status} value={draft.status} options={MATCH_STATUS_FILTERS.map((s) => ({ value: s, label: t.filters.statuses[s] }))} onChange={(e) => set("status", e.target.value)} data-testid="filter-status" />
          <SelectField label={t.filters.origin} value={draft.origin} options={[any, ...SIGNAL_ORIGINS.map((o) => ({ value: o, label: t.filters.origins[o] }))]} onChange={(e) => set("origin", e.target.value)} data-testid="filter-origin" />
          <SelectField label={t.filters.provider} value={draft.provider} options={providerOptions(providers, t.filters.any)} onChange={(e) => set("provider", e.target.value)} data-testid="filter-provider" />
          <SelectField label={t.filters.indicatorType} value={draft.indicatorType} options={[any, ...INDICATOR_TYPES.map((i) => ({ value: i, label: labels.types[i] }))]} onChange={(e) => set("indicatorType", e.target.value)} data-testid="filter-indicator-type" />
          <FilterButtons apply={t.filters.apply} reset={t.filters.reset} onReset={reset} />
        </form>

        <ExplorerResults<MatchItem>
          prefix="matches"
          load={page}
          filtered={isMatchFiltered(filters)}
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
              columns={matchColumns(labels, names)}
              rows={items}
              rowKey={(m) => m.id}
              rowTestId="match-row"
              label={t.title}
              testId="matches-table"
              rowAttrs={(m) => ({ "data-id": m.id, "data-method": m.method, "data-status": m.status, "data-field": m.field, "data-origin": m.origin })}
            />
          )}
        </ExplorerResults>
      </div>
    </CardSection>
  );
}
