"use client";

import { useId, useSyncExternalStore } from "react";

import { ENGINES, EVENT_KINDS, hasActiveFilters, EMPTY_FILTERS, type EventFilters } from "@/lib/telemetry";
import { fromControl, LOCAL_CLOCK, toControl } from "@/lib/clock-zone";
import { utcInputToIso, validUtcRange } from "@/lib/utc-range";

import { labelOf, type TelemetryLabels } from "./shared";

const CONTROL =
  "w-full min-w-0 rounded-md border border-line bg-surface px-3 py-2 text-sm text-fg transition-colors hover:border-line-strong focus-visible:border-primary [color-scheme:dark]";

const subscribe = () => () => {};
const browserZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
const serverZone = () => "";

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
  locale,
  onChange,
}: {
  filters: EventFilters;
  protocols: string[];
  labels: TelemetryLabels;
  locale: string;
  onChange: (next: EventFilters) => void;
}) {
  const uid = useId();
  const t = labels.events;
  const zone = useSyncExternalStore(subscribe, browserZone, serverZone);
  const display = zone ? new Intl.DateTimeFormat(locale, {
    timeZone: zone, year: "numeric", month: "short", day: "numeric", hour: "2-digit",
    minute: "2-digit", second: "2-digit", timeZoneName: "longOffset",
  }) : null;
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
              {labelOf(labels.engines, engine, labels.unknownValue)}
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
              {labelOf(labels.kinds, kind, labels.unknownValue)}
            </option>
          ))}
        </select>
      </Control>
      {(["since", "until"] as const).map(key => {
        const id = `${uid}-${key}`;
        const bound = filters[key];
        const input = bound.endsWith("Z") && validUtcRange({ since: bound, until: "" }) ? toControl(bound.slice(0, -1)) : "";
        return <Control key={key} id={id} label={t[key]}>
          <input
            id={id}
            type="datetime-local"
            step="0.001"
            data-testid={`filter-${key}`}
            className={CONTROL}
            value={input}
            aria-describedby={`${uid}-time-hint`}
            onChange={(e) => { const v = fromControl(e.target.value); set(key, utcInputToIso(v) ?? v); }}
          />
          {display && input && !LOCAL_CLOCK && <p className="mt-1 text-xs text-muted">
            {t.localTime} · {display.format(new Date(bound))} ({zone})
          </p>}
        </Control>;
      })}
      <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2 lg:col-span-5">
        <p id={`${uid}-time-hint`} className="font-mono text-[11px] leading-relaxed text-muted">{t.timeHint}</p>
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
