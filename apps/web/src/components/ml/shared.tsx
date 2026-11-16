"use client";

import type { ReactNode } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";
import { errorMessage } from "@/lib/error-messages";
import { isUnavailable, type DriftStatus, type ModelStatus } from "@/lib/ml";

import { Skeleton } from "../telemetry/shared";
import { DataTable } from "../ui/data-table";
import { Chip } from "../ui/primitives";
import { FailurePanel, type Load } from "../incidents/shared";

export { CardSection, Eyebrow, FailurePanel, LINK_BUTTON, shortHash, TextAreaField, useLoad } from "../incidents/shared";
export type { Load } from "../incidents/shared";
export { ExplorerResults, FilterButtons } from "../intelligence/shared";

export type MlLabels = Dictionary["ml"];

const MODEL_TONE: Record<ModelStatus, "muted" | "primary" | "warning" | "success" | "danger"> = {
  experimental: "warning",
  validated: "primary",
  active: "success",
  retired: "muted",
  failed: "danger",
};

const DRIFT_TONE: Record<DriftStatus, "muted" | "success" | "warning" | "danger"> = {
  stable: "success",
  warning: "warning",
  alert: "danger",
  insufficient_data: "muted",
};

/** Looks up a label by backend value; unknown values fall back to the raw (text-rendered) value. */
export const labelFor = (map: object, key: string | null | undefined): string => {
  if (key === null || key === undefined || key === "") return "—";
  const v = (map as Record<string, unknown>)[key];
  return typeof v === "string" ? v : key;
};

export function ModelStatusChip({ status, labels, testId = "model-status" }: { status: ModelStatus; labels: MlLabels; testId?: string }) {
  return (
    <Chip tone={MODEL_TONE[status]} testId={testId} data={status}>
      {labels.modelStatus[status]}
    </Chip>
  );
}

export function DriftChip({ status, labels, testId = "drift-status" }: { status: string; labels: MlLabels; testId?: string }) {
  const known = status in DRIFT_TONE;
  return (
    <Chip tone={known ? DRIFT_TONE[status as DriftStatus] : "muted"} testId={testId} data={status}>
      {labelFor(labels.driftStatus, status)}
    </Chip>
  );
}

/** Loading / error / unavailable states for one load; renders `children(data)` once ready. */
export function LoadGate<T>({
  prefix,
  load,
  labels,
  onRetry,
  loadingLabel,
  rows = 3,
  children,
}: {
  prefix: string;
  load: Load<T>;
  labels: MlLabels;
  onRetry: () => void;
  loadingLabel: string;
  rows?: number;
  children: (data: T) => ReactNode;
}) {
  if (load.status === "loading") {
    return (
      <div role="status" data-testid={`${prefix}-loading`} className="space-y-2">
        <p className="sr-only">{loadingLabel}</p>
        {Array.from({ length: rows }, (_, i) => (
          <Skeleton key={i} className="h-14" />
        ))}
      </div>
    );
  }
  if (load.status === "error") {
    const down = isUnavailable(load.failure);
    return (
      <FailurePanel
        testId={down ? `${prefix}-unavailable` : `${prefix}-error`}
        title={down ? labels.states.unavailableTitle : labels.states.errorTitle}
        body={down ? labels.states.unavailableBody : errorMessage(labels.errors, load.failure)}
        retryLabel={labels.states.retry}
        retryTestId={`${prefix}-retry`}
        onRetry={onRetry}
      />
    );
  }
  return <>{children(load.data)}</>;
}

/** Horizontal bar whose width is the value's share of `max` (a visual aid; the number is always printed too). */
export function Bar({ value, max, tone = "primary", testId }: { value: number; max: number; tone?: "primary" | "warning" | "danger" | "success"; testId?: string }) {
  const pct = max > 0 && Number.isFinite(value) ? Math.min(100, Math.max(0, (Math.abs(value) / max) * 100)) : 0;
  const color = { primary: "bg-primary", warning: "bg-warning", danger: "bg-danger", success: "bg-success" }[tone];
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-2" aria-hidden data-testid={testId}>
      <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Fact({ label, children, testId }: { label: string; children: ReactNode; testId?: string }) {
  return (
    <div className="min-w-0">
      <dt className="font-mono text-[10px] tracking-widest text-muted uppercase">{label}</dt>
      <dd className="mt-1 text-sm break-words text-fg [overflow-wrap:anywhere]" data-testid={testId}>
        {children}
      </dd>
    </div>
  );
}

export const flowOf = (r: { src_ip: string; dst_ip: string; dst_port: number | null }): string =>
  `${r.src_ip} → ${r.dst_port !== null ? `${r.dst_ip}:${r.dst_port}` : r.dst_ip}`;

/** The responsive table inside a horizontally scrollable container: wide tables scroll here, never the page. */
export function MlTable<T>(props: Parameters<typeof DataTable<T>>[0]) {
  return (
    <div className="max-w-full overflow-x-auto" data-testid={`${props.testId}-scroll`}>
      <DataTable {...props} />
    </div>
  );
}
