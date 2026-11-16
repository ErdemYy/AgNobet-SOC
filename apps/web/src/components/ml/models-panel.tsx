"use client";

import Link from "next/link";

import { format, formatDateTime } from "@/lib/format";
import type { ModelItem } from "@/lib/ml";

import type { Column } from "../ui/data-table";
import { Chip } from "../ui/primitives";
import { CardSection, labelFor, LINK_BUTTON, LoadGate, ModelStatusChip, type Load, type MlLabels, MlTable } from "./shared";

export function parityTone(status: string | null): "success" | "danger" | "muted" {
  return status === "verified" || status === "by_construction" ? "success" : status === null ? "muted" : "danger";
}

function columns(labels: MlLabels): Column<ModelItem>[] {
  const t = labels.modelsPanel;
  return [
    {
      key: "model",
      header: t.columns.model,
      cell: (m) => (
        <span className="min-w-0 text-right md:text-left">
          <span className="block font-mono text-xs break-all text-fg" data-testid="model-id">
            {m.id}
          </span>
          <span className="mt-0.5 block text-xs text-muted [overflow-wrap:anywhere]">{m.name}</span>
        </span>
      ),
    },
    { key: "status", header: t.columns.status, cell: (m) => <ModelStatusChip status={m.status} labels={labels} /> },
    {
      key: "research",
      header: t.columns.research,
      className: "text-xs",
      cell: (m) => (
        <span data-testid="model-research" data-value={String(m.research_only)}>
          {m.research_only ? t.researchOnly : t.operational}
        </span>
      ),
    },
    { key: "dataset", header: t.columns.dataset, className: "font-mono text-xs", cell: (m) => <span data-testid="model-dataset">{m.dataset_source ?? "—"}</span> },
    {
      key: "parity",
      header: t.columns.parity,
      cell: (m) => (
        <Chip tone={parityTone(m.parity_status)} testId="model-parity" data={m.parity_status ?? "unknown"}>
          {labelFor(labels.parity, m.parity_status ?? "unknown")}
        </Chip>
      ),
    },
    {
      key: "gates",
      header: t.columns.gates,
      cell: (m) => (
        <Chip tone={m.dataset_gates_passed ? "success" : "warning"} testId="model-gates" data={String(m.dataset_gates_passed)}>
          {m.dataset_gates_passed ? t.gatesPassed : t.gatesFailed}
        </Chip>
      ),
    },
    { key: "trained", header: t.columns.trained, className: "font-mono text-xs", cell: (m) => <span className="md:whitespace-nowrap">{formatDateTime(m.trained_at)}</span> },
    {
      key: "open",
      header: t.columns.open,
      unlabeled: true,
      cell: (m) => (
        <Link href={`/ml/models/${encodeURIComponent(m.id)}`} className={LINK_BUTTON} data-testid="model-open" aria-label={format(t.openAria, { id: m.id })}>
          {t.open}
        </Link>
      ),
    },
  ];
}

export function ModelsPanel({ labels, models, onReload }: { labels: MlLabels; models: Load<ModelItem[]>; onReload: () => void }) {
  const t = labels.modelsPanel;
  return (
    <CardSection title={t.title} lead={t.lead} testId="models-section">
      <LoadGate prefix="models" load={models} labels={labels} onRetry={onReload} loadingLabel={labels.states.loading}>
        {(items) =>
          items.length === 0 ? (
            <div className="card-surface p-6 sm:p-8" role="status" data-testid="models-empty">
              <p className="font-display text-xl font-semibold text-fg">{t.states.emptyTitle}</p>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted [overflow-wrap:anywhere]">{t.states.emptyBody}</p>
            </div>
          ) : (
            <div data-testid="models-state" data-state="ready">
              <MlTable
                columns={columns(labels)}
                rows={items}
                rowKey={(m) => m.id}
                rowTestId="model-row"
                label={t.title}
                testId="models-table"
                rowAttrs={(m) => ({ "data-id": m.id, "data-status": m.status })}
              />
            </div>
          )
        }
      </LoadGate>
    </CardSection>
  );
}
