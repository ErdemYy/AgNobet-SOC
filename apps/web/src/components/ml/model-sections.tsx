"use client";

import { format, formatDateTime } from "@/lib/format";
import {
  BASELINE_KEYS,
  fmtInterval,
  fmtNum,
  fmtPercent,
  type EvaluationItem,
  type GateCheck,
  type ModelDetail,
  type ModelEvent,
  type ReliabilityBin,
  type ThresholdEval,
} from "@/lib/ml";

import type { Column } from "../ui/data-table";
import { Chip, Notice } from "../ui/primitives";
import { Bar, CardSection, Eyebrow, labelFor, type MlLabels, MlTable } from "./shared";

const evalOf = (evals: EvaluationItem[], split: EvaluationItem["split"]) => evals.find((e) => e.split === split) ?? null;

// --------------------------------------------------------------------------- metrics

function MetricCard({ label, value, interval, testId }: { label: string; value: string; interval?: string | undefined; testId: string }) {
  return (
    <div className="card-surface p-4" data-testid={testId}>
      <Eyebrow>{label}</Eyebrow>
      <p className="mt-2 font-display text-2xl font-semibold text-fg" data-testid={`${testId}-value`}>
        {value}
      </p>
      {interval !== undefined && (
        <p className="mt-1.5 font-mono text-[11px] leading-snug text-muted [overflow-wrap:anywhere]" data-testid={`${testId}-ci`}>
          {interval}
        </p>
      )}
    </div>
  );
}

export function MetricsSection({ model, labels }: { model: ModelDetail; labels: MlLabels }) {
  const t = labels.detail.metrics;
  const s = model.summary;
  const ci = (key: string): string | undefined => {
    const i = s.bootstrap_95[key];
    return i ? format(t.ci, { range: fmtInterval(i) }) : t.noInterval;
  };
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-metrics">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        <MetricCard label={t.precision} value={fmtNum(s.precision)} interval={ci("precision")} testId="metric-precision" />
        <MetricCard label={t.recall} value={fmtNum(s.recall)} interval={ci("recall")} testId="metric-recall" />
        <MetricCard label={t.f1} value={fmtNum(s.f1)} interval={ci("f1")} testId="metric-f1" />
        <MetricCard label={t.macroF1} value={fmtNum(s.macro_f1)} testId="metric-macro-f1" />
        <MetricCard label={t.prAuc} value={fmtNum(s.pr_auc)} interval={ci("pr_auc")} testId="metric-pr-auc" />
        <MetricCard label={t.rocAuc} value={fmtNum(s.roc_auc)} testId="metric-roc-auc" />
        <MetricCard label={t.fpr} value={fmtNum(s.fpr, 4)} testId="metric-fpr" />
        <MetricCard label={t.fnr} value={fmtNum(s.fnr, 4)} testId="metric-fnr" />
        <MetricCard label={t.brier} value={fmtNum(s.brier, 4)} testId="metric-brier" />
        <MetricCard label={t.ece} value={fmtNum(s.ece, 4)} testId="metric-ece" />
        <MetricCard label={t.threshold} value={fmtNum(s.operating_threshold, 4)} testId="metric-threshold" />
        <MetricCard label={t.testRows} value={s.test_rows === null ? "—" : String(s.test_rows)} interval={`${t.attackShare}: ${fmtPercent(s.test_attack_share, 1)}`} testId="metric-test-rows" />
      </div>
      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="min-w-0">
          <dt className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.seeds}</dt>
          <dd className="mt-1 font-mono text-xs text-fg" data-testid="metric-seeds">
            {s.seed_pr_auc && s.seed_pr_auc.pr_auc.length > 0
              ? format(t.seedsValue, { values: s.seed_pr_auc.pr_auc.map((v) => v.toFixed(4)).join(", "), spread: fmtNum(s.seed_pr_auc.spread) })
              : "—"}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.latency}</dt>
          <dd className="mt-1 font-mono text-xs [overflow-wrap:anywhere] text-fg" data-testid="metric-latency">
            {Object.keys(s.latency).length === 0
              ? "—"
              : Object.entries(s.latency)
                  .map(([name, value]) => format(t.latencyItem, { name, value: String(value) }))
                  .join(" · ")}
          </dd>
        </div>
      </dl>
    </CardSection>
  );
}

// --------------------------------------------------------------------------- confusion

function Cell({ label, value, tone, testId }: { label: string; value: number; tone: "good" | "bad"; testId: string }) {
  return (
    <div className={`rounded-md border p-3 ${tone === "good" ? "border-success/40 bg-success/10" : "border-warning/40 bg-warning/10"}`} data-testid={testId}>
      <p className="font-mono text-[10px] tracking-widest text-muted uppercase">{label}</p>
      <p className="mt-1 font-display text-2xl font-semibold text-fg" data-testid={`${testId}-value`}>
        {value}
      </p>
    </div>
  );
}

export function ConfusionSection({ evals, labels }: { evals: EvaluationItem[]; labels: MlLabels }) {
  const t = labels.detail.confusion;
  const c = evalOf(evals, "test")?.metrics.at.operating?.confusion ?? null;
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-confusion">
      {c === null ? (
        <p className="text-sm text-muted" data-testid="confusion-none">
          {t.none}
        </p>
      ) : (
        <div className="max-w-xl space-y-2" role="group" aria-label={t.title}>
          <div className="grid grid-cols-[auto_1fr_1fr] items-stretch gap-2 text-sm">
            <span />
            <span className="px-1 text-center font-mono text-[10px] tracking-widest text-muted uppercase">
              {t.predicted}: {t.attack}
            </span>
            <span className="px-1 text-center font-mono text-[10px] tracking-widest text-muted uppercase">
              {t.predicted}: {t.benign}
            </span>
            <span className="flex items-center font-mono text-[10px] tracking-widest text-muted uppercase [writing-mode:vertical-rl] rotate-180">
              {t.actual}: {t.attack}
            </span>
            <Cell label={t.tp} value={c.tp} tone="good" testId="confusion-tp" />
            <Cell label={t.fn} value={c.fn} tone="bad" testId="confusion-fn" />
            <span className="flex items-center font-mono text-[10px] tracking-widest text-muted uppercase [writing-mode:vertical-rl] rotate-180">
              {t.actual}: {t.benign}
            </span>
            <Cell label={t.fp} value={c.fp} tone="bad" testId="confusion-fp" />
            <Cell label={t.tn} value={c.tn} tone="good" testId="confusion-tn" />
          </div>
        </div>
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- calibration

export function CalibrationSection({ evals, labels }: { evals: EvaluationItem[]; labels: MlLabels }) {
  const t = labels.detail.calibration;
  const bins = evalOf(evals, "test")?.metrics.reliability ?? [];
  const columns: Column<ReliabilityBin>[] = [
    { key: "bin", header: t.bin, className: "font-mono text-xs", cell: (b) => `${b.bin_low.toFixed(2)} – ${b.bin_high.toFixed(2)}` },
    { key: "count", header: t.count, className: "font-mono text-xs", cell: (b) => <span data-testid="reliability-count">{b.count}</span> },
    {
      key: "predicted",
      header: t.predicted,
      className: "font-mono text-xs",
      cell: (b) => <span data-testid="reliability-predicted">{fmtNum(b.mean_predicted)}</span>,
    },
    {
      key: "observed",
      header: t.observed,
      className: "font-mono text-xs",
      cell: (b) => <span data-testid="reliability-observed">{fmtNum(b.observed_rate)}</span>,
    },
    {
      key: "bars",
      header: t.title,
      unlabeled: true,
      className: "md:w-48",
      cell: (b) => (
        <span className="block w-full space-y-1" role="img" aria-label={format(t.barLabel, { predicted: fmtNum(b.mean_predicted), observed: fmtNum(b.observed_rate) })}>
          <Bar value={b.mean_predicted ?? 0} max={1} tone="primary" />
          <Bar value={b.observed_rate ?? 0} max={1} tone="warning" />
        </span>
      ),
    },
  ];
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-calibration">
      {bins.length === 0 ? (
        <p className="text-sm text-muted" data-testid="calibration-none">
          {t.none}
        </p>
      ) : (
        <MlTable columns={columns} rows={bins} rowKey={(b) => String(b.bin_low)} rowTestId="reliability-row" label={t.title} testId="reliability-table" />
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- baselines

interface BaselineRow {
  key: string;
  name: string;
  data: ThresholdEval;
  self: boolean;
}

export function BaselinesSection({ evals, labels }: { evals: EvaluationItem[]; labels: MlLabels }) {
  const t = labels.detail.baselines;
  const own = evalOf(evals, "test")?.metrics.at.operating ?? null;
  const base = evalOf(evals, "baselines")?.metrics.baselines ?? null;
  const rows: BaselineRow[] = [];
  if (own) rows.push({ key: "model", name: t.thisModel, data: own, self: true });
  if (base) {
    const known = BASELINE_KEYS.filter((k) => base[k]);
    const extra = Object.keys(base).filter((k) => !(BASELINE_KEYS as readonly string[]).includes(k));
    for (const k of [...known, ...extra]) rows.push({ key: k, name: labelFor(t.names, k, k), data: base[k]!, self: false });
  }
  const columns: Column<BaselineRow>[] = [
    { key: "method", header: t.columns.method, cell: (r) => <span className={`text-right md:text-left ${r.self ? "font-medium text-fg" : ""}`}>{r.name}</span> },
    { key: "macro", header: t.columns.macroF1, className: "font-mono text-xs", cell: (r) => <span data-testid="baseline-macro-f1">{fmtNum(r.data.macro_f1)}</span> },
    { key: "precision", header: t.columns.precision, className: "font-mono text-xs", cell: (r) => <span>{fmtNum(r.data.attack?.precision)}</span> },
    { key: "recall", header: t.columns.recall, className: "font-mono text-xs", cell: (r) => <span>{fmtNum(r.data.attack?.recall)}</span> },
    { key: "fpr", header: t.columns.fpr, className: "font-mono text-xs", cell: (r) => <span>{fmtNum(r.data.fpr)}</span> },
  ];
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-baselines">
      {rows.length === 0 ? (
        <p className="text-sm text-muted" data-testid="baselines-none">
          {t.none}
        </p>
      ) : (
        <MlTable columns={columns} rows={rows} rowKey={(r) => r.key} rowTestId="baseline-row" label={t.title} testId="baselines-table" rowAttrs={(r) => ({ "data-key": r.key })} />
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- categories

export function CategoriesSection({ evals, labels }: { evals: EvaluationItem[]; labels: MlLabels }) {
  const t = labels.detail.categories;
  const rows = evalOf(evals, "test")?.metrics.recall_by_category ?? [];
  type Row = (typeof rows)[number];
  const columns: Column<Row>[] = [
    { key: "category", header: t.columns.category, cell: (r) => <span className="text-right md:text-left">{r.benign_specificity !== null ? t.benign : r.category}</span> },
    { key: "support", header: t.columns.support, className: "font-mono text-xs", cell: (r) => <span>{r.support}</span> },
    { key: "value", header: t.columns.value, className: "font-mono text-xs", cell: (r) => <span data-testid="category-rate">{fmtPercent(r.benign_specificity ?? r.recall, 1)}</span> },
  ];
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-categories">
      {rows.length === 0 ? (
        <p className="text-sm text-muted" data-testid="categories-none">
          {t.none}
        </p>
      ) : (
        <MlTable columns={columns} rows={rows} rowKey={(r) => r.category} rowTestId="category-row" label={t.title} testId="categories-table" />
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- gates

export function GatesSection({ model, labels }: { model: ModelDetail; labels: MlLabels }) {
  const t = labels.detail.gates;
  type Row = { key: string; check: GateCheck };
  const rows: Row[] = Object.entries(model.gate_checks).map(([key, check]) => ({ key, check }));
  const columns: Column<Row>[] = [
    { key: "check", header: t.columns.check, cell: (r) => <span className="text-right md:text-left">{labelFor(t.names, r.key, r.key)}</span> },
    {
      key: "value",
      header: t.columns.value,
      className: "font-mono text-xs",
      cell: (r) => <span data-testid="gate-value">{typeof r.check.value === "number" ? fmtNum(r.check.value) : (r.check.value ?? "—")}</span>,
    },
    {
      key: "threshold",
      header: t.columns.threshold,
      className: "font-mono text-xs",
      cell: (r) => (r.check.min !== null ? format(t.min, { n: r.check.min }) : r.check.max !== null ? format(t.max, { n: r.check.max }) : "—"),
    },
    {
      key: "result",
      header: t.columns.result,
      cell: (r) => (
        <Chip tone={r.check.pass ? "success" : "danger"} testId="gate-result" data={String(r.check.pass)}>
          {r.check.pass ? t.passed : t.failed}
        </Chip>
      ),
    },
  ];
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-gates">
      {rows.length === 0 ? (
        <p className="text-sm text-muted" data-testid="gates-none">
          {t.none}
        </p>
      ) : (
        <div className="space-y-4">
          <p data-testid="gates-summary" data-passed={String(model.dataset_gates_passed)}>
            <Chip tone={model.dataset_gates_passed ? "success" : "warning"}>{model.dataset_gates_passed ? t.summaryPassed : t.summaryFailed}</Chip>
          </p>
          <MlTable columns={columns} rows={rows} rowKey={(r) => r.key} rowTestId="gate-row" label={t.title} testId="gates-table" rowAttrs={(r) => ({ "data-key": r.key, "data-pass": String(r.check.pass) })} />
        </div>
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- SHAP

export function ShapSection({ model, labels }: { model: ModelDetail; labels: MlLabels }) {
  const t = labels.detail.shap;
  const max = model.mean_abs_shap.reduce((m, r) => Math.max(m, r.value), 0);
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-shap">
      {model.mean_abs_shap.length === 0 ? (
        <p className="text-sm text-muted" data-testid="shap-none">
          {t.none}
        </p>
      ) : (
        <div className="space-y-3">
          {model.explanation_method && <p className="font-mono text-[11px] text-muted [overflow-wrap:anywhere]">{format(t.method, { method: model.explanation_method })}</p>}
          <ul className="space-y-2.5" data-testid="shap-list">
            {model.mean_abs_shap.map((r) => (
              <li key={r.feature} className="grid gap-1 sm:grid-cols-[minmax(0,14rem)_1fr_5rem] sm:items-center sm:gap-3" data-testid="shap-row" data-feature={r.feature}>
                <span className="font-mono text-xs break-all text-fg">{r.feature}</span>
                <Bar value={r.value} max={max} />
                <span className="font-mono text-xs text-muted sm:text-right" data-testid="shap-value">
                  {r.value.toFixed(4)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- blockers

export function BlockersSection({ model, labels }: { model: ModelDetail; labels: MlLabels }) {
  const t = labels.detail.blockers;
  return (
    <CardSection title={t.title} lead={t.lead} testId="model-blockers">
      {model.status === "active" ? (
        <p className="text-sm text-muted" data-testid="blockers-active">
          {t.active}
        </p>
      ) : model.activation_blockers.length === 0 ? (
        <Notice tone="success" testId="blockers-none" live={false}>
          {t.none}
        </Notice>
      ) : (
        <ul className="space-y-2" data-testid="blockers-list">
          {model.activation_blockers.map((b) => (
            <li key={b} data-testid="blocker" data-code={b}>
              <Notice tone="warning" live={false}>
                {labelFor(labels.blockers, b, labels.unknownValue)}
              </Notice>
            </li>
          ))}
        </ul>
      )}
    </CardSection>
  );
}

// --------------------------------------------------------------------------- events

export function EventsSection({ model, labels }: { model: ModelDetail; labels: MlLabels }) {
  const t = labels.detail.events;
  const columns: Column<ModelEvent>[] = [
    { key: "when", header: t.columns.when, className: "font-mono text-xs", cell: (e) => <span className="md:whitespace-nowrap">{formatDateTime(e.occurred_at)}</span> },
    { key: "actor", header: t.columns.actor, className: "text-xs", cell: (e) => <span>{labelFor(t.actors, e.actor_type, labels.unknownValue)}</span> },
    { key: "action", header: t.columns.action, className: "text-xs", cell: (e) => <span data-testid="event-action">{labelFor(t.actions, e.action, labels.unknownValue)}</span> },
    {
      key: "transition",
      header: t.columns.transition,
      className: "font-mono text-xs",
      cell: (e) => <span>{`${e.from_status ? labelFor(labels.modelStatus, e.from_status, labels.unknownValue) : "—"} → ${e.to_status ? labelFor(labels.modelStatus, e.to_status, labels.unknownValue) : "—"}`}</span>,
    },
    { key: "reason", header: t.columns.reason, className: "text-xs", cell: (e) => <span className="min-w-0 text-right [overflow-wrap:anywhere] md:text-left">{e.reason ?? "—"}</span> },
  ];
  return (
    <CardSection title={t.title} testId="model-events">
      {model.events.length === 0 ? (
        <p className="text-sm text-muted" data-testid="events-none">
          {t.none}
        </p>
      ) : (
        <MlTable columns={columns} rows={model.events} rowKey={(e) => `${e.occurred_at}|${e.action}|${e.to_status}`} rowTestId="event-row" label={t.title} testId="events-table" />
      )}
    </CardSection>
  );
}
