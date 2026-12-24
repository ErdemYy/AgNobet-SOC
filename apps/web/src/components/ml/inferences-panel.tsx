"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { format, formatDateTime } from "@/lib/format";
import {
  ABOVE_FILTERS,
  EMPTY_INFERENCE_FILTERS,
  INFERENCE_OUTCOMES,
  isInferenceFiltered,
  listInferences,
  PAGE_SIZE,
  fmtPercent,
  ML_ORIGINS,
  type InferenceFilters,
  type InferenceItem,
  type ModelItem,
  type Page,
} from "@/lib/ml";

import type { Column } from "../ui/data-table";
import { Chip, SelectField } from "../ui/primitives";
import { CardSection, ExplorerResults, FilterButtons, flowOf, labelFor, LINK_BUTTON, useLoad, type Load, type MlLabels, MlTable } from "./shared";

export function OutcomeChip({ outcome, labels }: { outcome: InferenceItem["outcome"]; labels: MlLabels }) {
  return (
    <Chip tone={outcome === "scored" ? "primary" : outcome === "abstained" ? "muted" : "danger"} testId="inference-outcome" data={outcome}>
      {labels.outcomes[outcome]}
    </Chip>
  );
}

function columns(labels: MlLabels): Column<InferenceItem>[] {
  const t = labels.inferences;
  return [
    {
      key: "flow",
      header: t.columns.flow,
      className: "font-mono text-xs",
      cell: (r) => (
        <span className="min-w-0 text-right break-all md:text-left" data-testid="inference-flow">
          {flowOf(r)}
        </span>
      ),
    },
    {
      key: "observed",
      header: t.columns.observed,
      className: "font-mono text-xs",
      cell: (r) => <span className="md:whitespace-nowrap">{formatDateTime(r.observed_at)}</span>,
    },
    {
      key: "outcome",
      header: t.columns.outcome,
      cell: (r) => (
        <span className="flex min-w-0 flex-col items-end gap-1 md:items-start">
          <OutcomeChip outcome={r.outcome} labels={labels} />
          {r.reason && (
            <span className="max-w-xs text-right text-[11px] leading-snug text-muted md:text-left" data-testid="inference-reason">
              {labelFor(labels.reasons, r.reason, labels.unknownValue)}
            </span>
          )}
        </span>
      ),
    },
    {
      key: "probability",
      header: t.columns.probability,
      className: "font-mono text-xs",
      cell: (r) => (
        <span className="text-right md:text-left" data-testid="inference-probability" data-value={r.probability ?? ""}>
          {r.probability === null ? (r.outcome === "scored" ? "—" : t.abstainedNote) : fmtPercent(r.probability, 1)}
          {r.above_threshold !== null && (
            <span className="block text-muted" data-testid="inference-threshold" data-above={String(r.above_threshold)}>
              {r.above_threshold ? t.aboveYes : t.aboveNo}
            </span>
          )}
        </span>
      ),
    },
    {
      key: "model",
      header: t.columns.model,
      className: "font-mono text-xs",
      cell: (r) => (
        <span className="min-w-0 text-right break-all md:text-left">
          {r.model_id}
          {r.research_only && <span className="block text-muted">{t.researchOnly}</span>}
        </span>
      ),
    },
    {
      key: "details",
      header: t.columns.details,
      unlabeled: true,
      cell: (r) => (
        <Link href={`/ml/inferences/${r.id}`} className={LINK_BUTTON} data-testid="inference-open" aria-label={format(t.openAria, { flow: flowOf(r) })}>
          {t.open}
        </Link>
      ),
    },
  ];
}

export function InferencesPanel({ labels, models, initialModel = "" }: { labels: MlLabels; models: Load<ModelItem[]>; initialModel?: string }) {
  const { request } = useSession();
  const t = labels.inferences;
  const [reload, setReload] = useState(0);
  const [draft, setDraft] = useState<InferenceFilters>({ ...EMPTY_INFERENCE_FILTERS, model: initialModel });
  const [filters, setFilters] = useState<InferenceFilters>(draft);
  const [offset, setOffset] = useState(0);

  const page = useLoad<Page<InferenceItem>>((s) => listInferences(request, filters, offset, s), [request, reload, filters, offset]);

  const apply = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      setOffset(0);
      setFilters(draft);
    },
    [draft],
  );
  const reset = useCallback(() => {
    setDraft(EMPTY_INFERENCE_FILTERS);
    setFilters(EMPTY_INFERENCE_FILTERS);
    setOffset(0);
  }, []);

  const set = <K extends keyof InferenceFilters>(key: K, value: string) => setDraft((d) => ({ ...d, [key]: value as InferenceFilters[K] }));
  const any = { value: "", label: t.filters.any };
  const modelOptions = [any, ...(models.status === "ready" ? models.data.map((m) => ({ value: m.id, label: m.id })) : [])];

  return (
    <CardSection title={t.title} lead={t.lead} testId="inferences-section">
      <div className="space-y-6">
        <form role="search" aria-label={t.filters.label} onSubmit={apply} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="inference-filters">
          <SelectField label={t.filters.model} value={draft.model} options={modelOptions} onChange={(e) => set("model", e.target.value)} data-testid="filter-model" />
          <SelectField label={t.filters.outcome} value={draft.outcome} options={[any, ...INFERENCE_OUTCOMES.map((o) => ({ value: o, label: labels.outcomes[o] }))]} onChange={(e) => set("outcome", e.target.value)} data-testid="filter-outcome" />
          <SelectField
            label={t.filters.above}
            value={draft.above}
            options={ABOVE_FILTERS.map((v) => ({ value: v, label: v === "" ? t.filters.any : t.filters.aboveOptions[v] }))}
            onChange={(e) => set("above", e.target.value)}
            data-testid="filter-above"
          />
          <SelectField label={t.filters.origin} value={draft.origin} options={[any, ...ML_ORIGINS.map((o) => ({ value: o, label: labels.origins[o] }))]} onChange={(e) => set("origin", e.target.value)} data-testid="filter-origin" />
          <FilterButtons apply={t.filters.apply} reset={t.filters.reset} onReset={reset} />
        </form>

        <ExplorerResults<InferenceItem>
          prefix="inferences"
          load={page}
          filtered={isInferenceFiltered(filters)}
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
              rowKey={(r) => r.id}
              rowTestId="inference-row"
              label={t.title}
              testId="inferences-table"
              rowAttrs={(r) => ({ "data-id": r.id, "data-outcome": r.outcome, "data-origin": r.origin })}
            />
          )}
        </ExplorerResults>
      </div>
    </CardSection>
  );
}
