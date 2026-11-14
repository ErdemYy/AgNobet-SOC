"use client";

import { useId } from "react";

import { ENGINES, EVENT_KINDS, hasActiveFilters, EMPTY_FILTERS, type EventFilters } from "@/lib/telemetry";

import { labelOf, type TelemetryLabels } from "./shared";

const CONTROL =
  "w-full min-w-0 rounded-md border border-line bg-surface px-3 py-2 text-sm text-fg transition-colors hover:border-line-strong focus-visible:border-primary [color-scheme:dark]";

function Control({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="section-index mb-1.5 block">
        {label}
      </label>
      {children}
    </div>
  );
}

export function EventFiltersForm({
  filters,
  protocols,
  labels,
  onChange,
}: {
  filters: EventFilters;
  protocols: string[];
  labels: TelemetryLabels;
  onChange: (next: EventFilters) => void;
}) {
  const uid = useId();
  const t = labels.events;
  const set = <K extends keyof EventFilters>(key: K, value: EventFilters[K]) => onChange({ ...filters, [key]: value });
  // Offer only protocols the backend actually reported, plus the active one.
  const protocolOptions = filters.protocol && !protocols.includes(filters.protocol) ? [...protocols, filters.protocol] : protocols;

  return (
    <form
      role="search"
      aria-label={t.filtersLabel}
      onSubmit={(e) => e.preventDefault()}
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
    >
      <Control id={`${uid}-engine`} label={t.engine}>
        <select
          id={`${uid}-engine`}
          data-testid="filter-engine"
          className={CONTROL}
          value={filters.engine}
          onChange={(e) => set("engine", e.target.value as EventFilters["engine"])}
        >
          <option value="">{t.all}</option>
          {ENGINES.map((engine) => (
            <option key={engine} value={engine}>
              {labelOf(labels.engines, engine)}
            </option>
          ))}
        </select>
      </Control>
      <Control id={`${uid}-protocol`} label={t.protocol}>
        <select
          id={`${uid}-protocol`}
          data-testid="filter-protocol"
          className={CONTROL}
          value={filters.protocol}
          onChange={(e) => set("protocol", e.target.value)}
        >
          <option value="">{t.all}</option>
          {protocolOptions.map((protocol) => (
            <option key={protocol} value={protocol}>
              {protocol.toUpperCase()}
            </option>
          ))}
        </select>
      </Control>
      <Control id={`${uid}-kind`} label={t.kind}>
        <select
          id={`${uid}-kind`}
          data-testid="filter-kind"
          className={CONTROL}
          value={filters.kind}
          onChange={(e) => set("kind", e.target.value)}
        >
          <option value="">{t.all}</option>
          {EVENT_KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {labelOf(labels.kinds, kind)}
            </option>
          ))}
        </select>
      </Control>
      <Control id={`${uid}-since`} label={t.since}>
        <input
          id={`${uid}-since`}
          type="datetime-local"
          data-testid="filter-since"
          className={CONTROL}
          value={filters.since}
          max={filters.until || undefined}
          onChange={(e) => set("since", e.target.value)}
        />
      </Control>
      <Control id={`${uid}-until`} label={t.until}>
        <input
          id={`${uid}-until`}
          type="datetime-local"
          data-testid="filter-until"
          className={CONTROL}
          value={filters.until}
          min={filters.since || undefined}
          onChange={(e) => set("until", e.target.value)}
        />
      </Control>
      <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2 lg:col-span-5">
        <p className="font-mono text-[11px] leading-relaxed text-muted">{t.timeHint}</p>
        <button
          type="button"
          data-testid="filter-reset"
          disabled={!hasActiveFilters(filters)}
          onClick={() => onChange(EMPTY_FILTERS)}
          className="rounded-md border border-line px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-line disabled:hover:text-fg"
        >
          {t.reset}
        </button>
      </div>
    </form>
  );
}
