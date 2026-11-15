"use client";

import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { format } from "@/lib/format";
import {
  checkQuery,
  EMPTY_VULN_FILTERS,
  isVulnFiltered,
  listVulnerabilities,
  PAGE_SIZE,
  type VulnFilters,
  type VulnItem,
  type VulnPage,
} from "@/lib/intelligence";

import { DataTable, type Column } from "../ui/data-table";
import { Chip, Notice, SelectField, TextField } from "../ui/primitives";
import { CardSection, ExplorerResults, FilterButtons, useLoad, type IntelLabels } from "./shared";

export function VulnsPanel({ labels }: { labels: IntelLabels }) {
  const { request } = useSession();
  const t = labels.vulns;
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState<VulnFilters>(EMPTY_VULN_FILTERS);
  const [filters, setFilters] = useState<VulnFilters>(EMPTY_VULN_FILTERS);
  const [offset, setOffset] = useState(0);
  const [qError, setQError] = useState<string | null>(null);

  const page = useLoad<VulnPage>((s) => listVulnerabilities(request, filters, offset, s), [request, reload, filters, offset]);

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      const q = checkQuery(draft.q);
      if (!q.ok) {
        setQError(labels.indicators.filters.qInvalid);
        return;
      }
      setQError(null);
      setOffset(0);
      setFilters({ ...draft, q: q.value });
    },
    [draft, labels.indicators.filters.qInvalid],
  );

  const reset = useCallback(() => {
    setQError(null);
    setDraft(EMPTY_VULN_FILTERS);
    setFilters(EMPTY_VULN_FILTERS);
    setOffset(0);
  }, []);

  const columns: Column<VulnItem>[] = [
    {
      key: "cve",
      header: t.columns.cve,
      className: "font-mono text-xs",
      cell: (v) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block font-medium break-all text-fg" data-testid="vuln-cve">
            {v.cve_id}
          </span>
          <span className="block text-[10px] text-muted">{format(t.catalog, { version: v.catalog_version })}</span>
        </span>
      ),
    },
    {
      key: "product",
      header: t.columns.product,
      className: "text-xs",
      cell: (v) => (
        <span className="min-w-0 text-right [overflow-wrap:anywhere] md:text-left">
          <span className="block text-fg">{v.vendor}</span>
          <span className="block text-muted">{v.product}</span>
        </span>
      ),
    },
    {
      key: "description",
      header: t.columns.description,
      className: "text-xs",
      cell: (v) => (
        <span className="min-w-0 text-right [overflow-wrap:anywhere] md:text-left">
          <span className="block text-sm text-fg">{v.name}</span>
          <span className="mt-1 block leading-relaxed text-muted">{v.short_description}</span>
          <span className="mt-1 block leading-relaxed text-muted">
            <span className="font-mono text-[10px] tracking-widest uppercase">{t.requiredAction}: </span>
            {v.required_action}
          </span>
          {v.cwes.length > 0 && (
            <span className="mt-1 block font-mono text-[11px] text-muted">
              {t.cwes}: {v.cwes.join(", ")}
            </span>
          )}
        </span>
      ),
    },
    {
      key: "dates",
      header: t.columns.dates,
      className: "font-mono text-xs",
      cell: (v) => (
        <span className="text-right md:text-left">
          <span className="block lg:whitespace-nowrap">{format(t.added, { date: v.date_added ?? labels.none })}</span>
          <span className="block text-muted lg:whitespace-nowrap">{format(t.due, { date: v.due_date ?? labels.none })}</span>
        </span>
      ),
    },
    {
      key: "ransomware",
      header: t.columns.ransomware,
      cell: (v) => (
        <span data-testid="vuln-ransomware" data-value={v.known_ransomware_use ?? ""}>
          {v.known_ransomware_use === "Known" ? (
            <Chip tone="danger">{t.ransomwareKnown}</Chip>
          ) : (
            <Chip tone="muted">{v.known_ransomware_use === null ? t.ransomwareNone : t.ransomwareUnknown}</Chip>
          )}
        </span>
      ),
    },
  ];

  return (
    <CardSection title={t.title} lead={t.lead} testId="vulns-section">
      <div className="space-y-6">
        <Notice tone="warning" testId="vulns-note" live={false}>
          {t.note}
        </Notice>

        <form role="search" aria-label={t.filters.label} onSubmit={apply} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="vuln-filters" noValidate>
          <div className="sm:col-span-2">
            <TextField
              label={t.filters.q}
              hint={t.filters.qHint}
              error={qError}
              value={draft.q}
              onChange={(e) => setDraft((d) => ({ ...d, q: e.target.value }))}
              maxLength={300}
              spellCheck={false}
              autoComplete="off"
              data-testid="filter-q"
            />
          </div>
          <SelectField
            label={t.filters.ransomware}
            value={draft.ransomware}
            options={[
              { value: "", label: t.filters.any },
              { value: "true", label: t.filters.known },
              { value: "false", label: t.filters.notKnown },
            ]}
            onChange={(e) => setDraft((d) => ({ ...d, ransomware: e.target.value as VulnFilters["ransomware"] }))}
            data-testid="filter-ransomware"
          />
          <FilterButtons apply={t.filters.apply} reset={t.filters.reset} onReset={reset} />
        </form>

        <ExplorerResults<VulnItem>
          prefix="vulns"
          load={page}
          filtered={isVulnFiltered(filters)}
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
            <DataTable columns={columns} rows={items} rowKey={(v) => v.cve_id} rowTestId="vuln-row" label={t.title} testId="vulns-table" rowAttrs={(v) => ({ "data-id": v.cve_id })} />
          )}
        </ExplorerResults>
      </div>
    </CardSection>
  );
}
