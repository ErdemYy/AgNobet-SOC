import type { ReactNode } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";

export type TelemetryLabels = Dictionary["telemetry"];

/** Looks up a backend enum value in a label map, falling back to the raw value. */
export function labelOf(map: object, key: string | null | undefined, fallback = "—"): string {
  if (key === null || key === undefined || key === "") return fallback;
  const value = (map as Record<string, unknown>)[key];
  return typeof value === "string" ? value : key;
}

export type ProvenanceKind = "lab" | "authorized" | "unknown";

/** Maps backend origin / classification to the provenance wording we are allowed to show. */
export function provenanceKind(origin?: string | null, classification?: string | null): ProvenanceKind {
  if (origin === "lab_simulation" || classification === "lab_fixture") return "lab";
  if (origin === "pcap_replay" || classification === "authorized_capture") return "authorized";
  return "unknown";
}

const BADGE_TONE: Record<ProvenanceKind, string> = {
  lab: "border-warning/40 bg-warning/10 text-warning",
  authorized: "border-primary/40 bg-primary/10 text-primary",
  unknown: "border-line-strong bg-surface text-muted",
};

export function ProvenanceBadge({
  origin,
  classification,
  labels,
  testId = "provenance-badge",
  compact = false,
}: {
  origin?: string | null;
  classification?: string | null;
  labels: TelemetryLabels["provenance"];
  testId?: string | undefined;
  compact?: boolean;
}) {
  const kind = provenanceKind(origin, classification);
  const text = kind === "lab" ? labels.lab : kind === "authorized" ? labels.authorized : (origin ?? classification ?? "—");
  return (
    <span
      data-testid={testId}
      data-provenance={kind}
      className={`inline-flex max-w-full items-center gap-1.5 rounded-full border font-mono tracking-wide ${
        compact ? "px-2 py-0.5 text-[10px]" : "px-3 py-1 text-[11px]"
      } ${BADGE_TONE[kind]}`}
    >
      <span className="size-1.5 shrink-0 rounded-full bg-current" aria-hidden />
      <span className="min-w-0 break-words">{text}</span>
    </span>
  );
}

export function provenanceNote(kind: ProvenanceKind, labels: TelemetryLabels["provenance"]): string {
  return kind === "lab" ? labels.labNote : kind === "authorized" ? labels.authorizedNote : labels.unknownNote;
}

/** Label / value pair for definition lists. */
export function Field({
  label,
  children,
  mono = false,
  title,
  testId,
}: {
  label: string;
  children: ReactNode;
  mono?: boolean;
  title?: string | undefined;
  testId?: string | undefined;
}) {
  return (
    <div className="min-w-0">
      <dt className="section-index">{label}</dt>
      <dd
        className={`mt-1 text-sm break-words text-fg ${mono ? "font-mono text-xs break-all" : ""}`}
        title={title}
        data-testid={testId}
      >
        {children}
      </dd>
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-surface-2 ${className}`} aria-hidden />;
}

export function formatNumber(value: number | null | undefined, locale: string, fallback = "—"): string {
  return value === null || value === undefined ? fallback : value.toLocaleString(locale);
}
