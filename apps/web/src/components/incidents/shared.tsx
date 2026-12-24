"use client";

import { useEffect, useId, useState, type ComponentProps, type ReactNode } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { ApiFailure } from "@/lib/api";
import { endpointName } from "@/lib/command-center";
import type { SignalOrigin } from "@/lib/detections";
import type { Severity, Status } from "@/lib/incidents";

import { Button, CONTROL, Chip, FieldShell } from "../ui/primitives";
import { SeverityMarker } from "../ui/severity";

export type IncidentLabels = Dictionary["incidents"];

export type Load<T> = { status: "loading" } | { status: "ready"; data: T } | { status: "error"; failure: ApiFailure };

type Outcome<T> = { ok: true; data: T } | { ok: false; failure: ApiFailure };

/** Loads on mount and whenever `deps` change; stale answers are dropped via abort. */
export function useLoad<T>(load: (signal: AbortSignal) => Promise<Outcome<T>>, deps: unknown[]): Load<T> {
  const [state, setState] = useState<Load<T>>({ status: "loading" });
  useEffect(() => {
    const ctrl = new AbortController();
    void load(ctrl.signal).then((r) => {
      if (!ctrl.signal.aborted) setState(r.ok ? { status: "ready", data: r.data } : { status: "error", failure: r.failure });
    });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- callers pass the exact dependencies
  }, deps);
  return state;
}

/** A counter that retry buttons bump to re-run a load. */
export function useRetry(): [number, () => void] {
  const [n, setN] = useState(0);
  return [n, () => setN((v) => v + 1)];
}

const STATUS_TONE: Record<Status, "muted" | "primary" | "warning" | "success"> = {
  new: "primary",
  triaged: "primary",
  investigating: "warning",
  resolved: "success",
  closed: "muted",
};

export function SeverityChip({ severity, labels, testId = "incident-severity" }: { severity: Severity; labels: IncidentLabels; testId?: string }) {
  return (
    <SeverityMarker severity={severity} labels={labels.severity} testId={testId} />
  );
}

export function StatusChip({ status, labels }: { status: Status; labels: IncidentLabels }) {
  return (
    <Chip tone={STATUS_TONE[status]} testId="incident-status" data={status}>
      {labels.status[status]}
    </Chip>
  );
}

export function LabBadge({ labels }: { labels: IncidentLabels }) {
  return (
    <Chip tone="muted" testId="incident-lab" data="lab">
      {labels.labBadge}
    </Chip>
  );
}

/** Live, virtual lab and replay incidents name their source; synthetic lab ones keep the lab badge. */
export function OriginBadge({ origin, labels }: { origin: SignalOrigin; labels: IncidentLabels }) {
  if (origin === "derived") return null;
  if (origin === "lab_simulation") return <LabBadge labels={labels} />;
  return (
    <Chip tone={origin === "live" ? "primary" : "muted"} testId="incident-origin" data={origin}>
      {labels.origin[origin]}
    </Chip>
  );
}

/** "74.5 · heuristic": the score is never presented as a probability. */
export const riskText = (score: number, labels: IncidentLabels) => `${score.toFixed(1)} · ${labels.heuristic}`;

export function CardSection({
  title,
  lead,
  testId,
  children,
  id,
}: {
  title: string;
  lead?: string | undefined;
  testId?: string | undefined;
  children: ReactNode;
  id?: string | undefined;
}) {
  const heading = useId();
  return (
    <section aria-labelledby={heading} className="cc-panel" data-testid={testId} id={id}>
      <div className="cc-panel-head"><h2 id={heading}>{title}</h2></div>
      <div className="cc-section-body">
        {lead && <p className="cc-section-lead">{lead}</p>}
        {children}
      </div>
    </section>
  );
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return <p className="font-mono text-[10px] tracking-widest text-muted uppercase">{children}</p>;
}

export function TextAreaField({
  label,
  hint,
  error,
  optionalLabel,
  className = "",
  ...rest
}: Omit<ComponentProps<"textarea">, "id"> & {
  label: string;
  hint?: string | undefined;
  error?: string | null | undefined;
  optionalLabel?: string | undefined;
}) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} hint={hint} error={error} optionalLabel={optionalLabel}>
      <textarea
        id={id}
        rows={3}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        className={`${CONTROL} resize-y ${className}`}
        {...rest}
      />
    </FieldShell>
  );
}

/** Failure panel with a retry button (kept consistent across list, detail and sub-sections). */
export function FailurePanel({
  title,
  body,
  testId,
  retryLabel,
  onRetry,
  retryTestId,
  diagnostic,
}: {
  title: string;
  body: string;
  testId: string;
  retryLabel: string;
  onRetry: () => void;
  retryTestId?: string;
  diagnostic?: { label: string; code: string };
}) {
  return (
    <div role="alert" className="card-surface p-6 sm:p-8" data-testid={testId}>
      <p className="font-display text-xl font-semibold text-danger">{title}</p>
      <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">{body}</p>
      {diagnostic && (
        <details className="mt-3 text-xs text-muted" data-testid="incidents-diagnostic">
          <summary className="cursor-pointer">{diagnostic.label}</summary>
          <code>{diagnostic.code}</code>
        </details>
      )}
      <div className="mt-5">
        <Button onClick={onRetry} data-testid={retryTestId}>
          {retryLabel}
        </Button>
      </div>
    </div>
  );
}

/** Short hash for display; the full value belongs in a `title`. */
export const shortHash = (hash: string, n = 12) => (hash.length > n ? `${hash.slice(0, n)}…` : hash);

export const LINK_BUTTON =
  "inline-flex items-center justify-center gap-2 rounded-md border border-line-strong px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary";

/** Flow description "src → dst:port" used in tables. */
export function flowText(s: { src_ip: string; dst_ip: string | null; dst_port: number | null; domain: string | null }, locale: string): string {
  const target = s.domain ?? (s.dst_ip ? `${endpointName(s.dst_ip, locale)}${s.dst_port !== null ? `:${s.dst_port}` : ""}` : s.dst_port !== null ? `*:${s.dst_port}` : "—");
  return `${endpointName(s.src_ip, locale)} → ${target}`;
}
