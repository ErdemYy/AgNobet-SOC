import { formatEndpoint, formatTimestamp, type EventItem } from "@/lib/telemetry";

import { labelOf, ProvenanceBadge, type TelemetryLabels } from "./shared";

/**
 * Responsive event list. One DOM structure: a real table layout from 768px up
 * and stacked, labelled cards below it. ARIA roles keep table semantics even
 * when the cards override `display`.
 */
const ROW =
  "block border-b border-line px-4 py-3 md:table-row md:border-b md:px-0 md:py-0 md:hover:bg-surface/60 max-md:mb-3 max-md:rounded-card max-md:border max-md:bg-surface/40";
const CELL =
  "flex items-start justify-between gap-4 py-1 break-words before:shrink-0 before:font-mono before:text-[10px] before:tracking-widest before:text-muted before:uppercase before:content-[attr(data-label)] md:table-cell md:px-3 md:py-3 md:align-top md:before:content-none";

export function EventsTable({
  items,
  labels,
  onOpen,
  selectedId,
}: {
  items: EventItem[];
  labels: TelemetryLabels;
  onOpen: (id: string) => void;
  selectedId: string | null;
}) {
  const t = labels.events;
  return (
    <div role="table" aria-label={t.tableLabel} className="block w-full md:table md:border-collapse" data-testid="events-table">
      <div role="rowgroup" className="hidden md:table-header-group">
        <div role="row" className="md:table-row">
          {[t.columns.time, t.columns.engine, t.columns.protocol, t.columns.flow, t.columns.origin, t.columns.action].map((name) => (
            <div
              key={name}
              role="columnheader"
              className="border-b border-line-strong px-3 py-2.5 text-left font-mono text-[10px] font-normal tracking-widest text-muted uppercase md:table-cell"
            >
              {name}
            </div>
          ))}
        </div>
      </div>
      <div role="rowgroup" className="block md:table-row-group">
        {items.map((event) => (
          <div
            key={event.id}
            role="row"
            data-testid="event-row"
            data-event-id={event.id}
            data-kind={event.kind}
            data-engine={event.engine}
            aria-selected={selectedId === event.id || undefined}
            className={`${ROW} ${selectedId === event.id ? "bg-surface" : ""}`}
          >
            <div role="cell" data-label={t.columns.time} className={`${CELL} font-mono text-xs`}>
              <span className="lg:whitespace-nowrap">{formatTimestamp(event.observed_at)}</span>
            </div>
            <div role="cell" data-label={t.columns.engine} className={CELL}>
              <span className="min-w-0 text-right text-sm md:text-left">
                <span className="text-fg">{labelOf(labels.engines, event.engine, labels.unknownValue)}</span>
                <span className="text-muted"> · </span>
                <span className={event.kind === "ids_alert" ? "text-warning" : "text-fg"}>{labelOf(labels.kinds, event.kind, labels.unknownValue)}</span>
                {event.alert_signature && (
                  <span className="mt-1 block text-xs text-muted" data-testid="event-alert-signature">
                    {event.alert_signature}
                  </span>
                )}
              </span>
            </div>
            <div role="cell" data-label={t.columns.protocol} className={`${CELL} text-sm`}>
              <span className="text-right md:text-left">
                {event.app_protocol ? event.app_protocol.toUpperCase() : "—"}
                <span className="font-mono text-[11px] text-muted"> / {event.transport}</span>
              </span>
            </div>
            <div role="cell" data-label={t.columns.flow} className={`${CELL} font-mono text-xs md:min-w-[13rem]`}>
              <span className="min-w-0 text-right break-all md:text-left">
                {formatEndpoint(event.src_ip, event.src_port)}
                <span className="text-muted"> → </span>
                {formatEndpoint(event.dst_ip, event.dst_port)}
              </span>
            </div>
            <div role="cell" data-label={t.columns.origin} className={CELL}>
              <ProvenanceBadge origin={event.origin} labels={labels.provenance} testId="event-provenance" compact />
            </div>
            <div role="cell" className={`${CELL} max-md:pt-2`}>
              <button
                type="button"
                data-testid="event-open"
                onClick={() => onOpen(event.id)}
                aria-haspopup="dialog"
                aria-label={`${t.open}: ${labelOf(labels.engines, event.engine, labels.unknownValue)} ${labelOf(labels.kinds, event.kind, labels.unknownValue)}, ${formatTimestamp(event.observed_at)}`}
                className="w-full rounded-md border border-line px-3 py-1.5 font-mono text-xs tracking-wide text-fg uppercase transition-colors hover:border-primary hover:text-primary md:w-auto"
              >
                {t.open}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
