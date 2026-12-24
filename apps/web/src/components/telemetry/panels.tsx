import { formatTimestamp, truncateHash, type Counts, type RunItem, type TelemetryHealth, type TelemetrySummary } from "@/lib/telemetry";

import {
  Field,
  formatNumber,
  labelOf,
  ProvenanceBadge,
  provenanceKind,
  provenanceNote,
  type TelemetryLabels,
} from "./shared";

const STATE_DOT: Record<string, string> = {
  connected: "bg-success",
  degraded: "bg-warning",
  disconnected: "bg-danger",
  no_data: "bg-muted",
};

const ENGINE_STATUS_TONE: Record<string, string> = {
  succeeded: "text-success",
  failed: "text-danger",
  timed_out: "text-warning",
  unavailable: "text-muted",
};

/** Provenance banner: what kind of data this is and how it was produced. */
export function ProvenanceBanner({ run, labels }: { run: RunItem; labels: TelemetryLabels["provenance"] }) {
  const kind = provenanceKind(run.origin, run.classification);
  return (
    <div className="card-surface flex flex-col gap-3 p-5 sm:flex-row sm:items-start sm:gap-5 sm:p-6">
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        <ProvenanceBadge origin={run.origin} classification={run.classification} labels={labels} />
      </div>
      <p className="text-sm leading-relaxed text-muted" data-testid="provenance-note">
        {provenanceNote(kind, labels)}
      </p>
    </div>
  );
}

export function SourceStatus({ health, labels, locale }: { health: TelemetryHealth; labels: TelemetryLabels; locale: string }) {
  const t = labels.source;
  const { stream } = health;
  const last = formatTimestamp(health.last_persisted_at);
  return (
    <section className="card-surface p-5 sm:p-6" data-testid="source-status" data-state={health.state} aria-labelledby="source-title">
      <h2 id="source-title" className="section-index">
        {t.title}
      </h2>
      <div className="mt-4 flex items-center gap-3">
        <span className={`size-2.5 shrink-0 rounded-full ${STATE_DOT[health.state] ?? "bg-muted"}`} aria-hidden />
        <p className="font-display text-lg font-semibold text-fg">{labelOf(t.states, health.state, labels.unknownValue)}</p>
      </div>
      <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-4">
        <Field label={t.database}>
          <span className={health.database === "up" ? "text-success" : "text-danger"} data-testid="source-database">
            {labelOf(t.databaseStates, health.database, labels.unknownValue)}
          </span>
        </Field>
        <Field label={t.stream}>
          <span className={stream.reachable ? "text-success" : "text-danger"} data-testid="source-stream">
            {stream.reachable ? t.reachable : t.unreachable}
          </span>
        </Field>
        <Field label={t.length}>{formatNumber(stream.length, locale, t.unknown)}</Field>
        <Field label={t.pending}>{formatNumber(stream.pending, locale, t.unknown)}</Field>
        <Field label={t.deadLetter}>{formatNumber(stream.dead_letter_length, locale, t.unknown)}</Field>
        <Field label={t.mode}>
          <span data-testid="source-mode">{labelOf(t.modes, health.mode, labels.unknownValue)}</span>
        </Field>
        <Field label={t.lastPersisted} mono>
          {last ?? t.unknown}
        </Field>
      </dl>
    </section>
  );
}

export function LastRunCard({ run, labels, locale }: { run: RunItem; labels: TelemetryLabels; locale: string }) {
  const t = labels.run;
  const dash = labels.source.unknown;
  const hash = run.pcap_sha256;
  const issue = run.error_code;
  const missingEngine = issue === "docker_missing" || issue === "version_unavailable" || issue === "version_timeout";
  const safeIssue = missingEngine || issue === "redis_unavailable" || issue === "backpressure_timeout"
    || issue === "engine_failed" || issue === "suricata_no_eve_output"
    || (issue !== null && /^(suricata|zeek)_(timeout|exit_\d{1,3})$/.test(issue));
  const engineStatus = (status: string | null) => (
    <span className={status ? (ENGINE_STATUS_TONE[status] ?? "text-fg") : "text-muted"}>
      {status ? labelOf(t.engineStatuses, status, labels.unknownValue) : dash}
    </span>
  );
  return (
    <section className="card-surface p-5 sm:p-6" data-testid="last-run" data-status={run.status} aria-labelledby="run-title">
      <h2 id="run-title" className="section-index">
        {t.title}
      </h2>
      <dl className="mt-5 grid gap-x-6 gap-y-4 sm:grid-cols-2">
        <Field label={t.pcap} mono>
          <span data-testid="run-pcap-name">{run.pcap_name}</span>
        </Field>
        <Field label={t.sha256} mono title={hash ?? undefined}>
          <span data-testid="run-pcap-sha256">{hash ? truncateHash(hash) : dash}</span>
        </Field>
        <Field label={t.format}>{run.pcap_format ? run.pcap_format.toUpperCase() : dash}</Field>
        <Field label={t.packets}>
          {formatNumber(run.packet_count, locale, dash)}
          {run.pcap_size_bytes !== null && (
            <span className="text-muted">
              {" "}
              · {formatNumber(run.pcap_size_bytes, locale)} {t.bytes}
            </span>
          )}
        </Field>
        <Field label={t.classification}>{labelOf(t.classifications, run.classification, labels.unknownValue)}</Field>
        <Field label={t.status}>
          <span className={run.status === "failed" ? "text-danger" : "text-fg"}>{labelOf(t.statuses, run.status, labels.unknownValue)}</span>
          {issue && (
            <div className="mt-1 space-y-1 text-xs text-danger" data-testid="run-error">
              <p>{missingEngine ? labels.states.engineHint : issue === "redis_unavailable" ? labels.states.queueHint : labels.states.runFailed}</p>
              {safeIssue && <code>{t.error}: {issue}</code>}
            </div>
          )}
        </Field>
        <Field label={`${t.suricata}${run.suricata_version ? ` ${run.suricata_version}` : ""}`}>{engineStatus(run.suricata_status)}</Field>
        <Field label={`${t.zeek}${run.zeek_version ? ` ${run.zeek_version}` : ""}`}>{engineStatus(run.zeek_status)}</Field>
        <Field label={t.expected}>{formatNumber(run.expected_events, locale, dash)}</Field>
        <Field label={t.published}>{formatNumber(run.published_events, locale, dash)}</Field>
        <Field label={t.persisted}>{formatNumber(run.persisted_events, locale, dash)}</Field>
        <Field label={t.ruleset} mono>
          {run.ruleset ?? dash}
        </Field>
        <Field label={t.started} mono>
          {formatTimestamp(run.started_at) ?? dash}
        </Field>
        <Field label={t.analyzed} mono>
          {formatTimestamp(run.analyzed_at) ?? dash}
        </Field>
        <Field label={t.publishedAt} mono>
          {formatTimestamp(run.published_at) ?? dash}
        </Field>
        <Field label={t.persistedAt} mono>
          {formatTimestamp(run.persisted_at) ?? dash}
        </Field>
      </dl>
    </section>
  );
}

function CountBars({ title, counts, labelMap, other, total, locale }: { title: string; counts: Counts; labelMap: object; other: string | null; total: number; locale: string }) {
  const rows = Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  return (
    <div className="min-w-0">
      <h3 className="section-index">{title}</h3>
      <ul className="mt-3 space-y-2.5">
        {rows.map(([key, count]) => (
          <li key={key} data-testid={`count-${key}`}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="min-w-0 break-words text-fg">{labelOf(labelMap, key, other ?? key)}</span>
              <span className="font-mono text-xs text-muted">{count.toLocaleString(locale)}</span>
            </div>
            <div className="mt-1 h-px bg-line" aria-hidden>
              <div className="h-px bg-primary" style={{ width: `${total > 0 ? Math.min(100, (count / total) * 100) : 0}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function SummaryPanel({ summary, labels, locale }: { summary: TelemetrySummary; labels: TelemetryLabels; locale: string }) {
  const t = labels.summary;
  return (
    <section className="card-surface p-5 sm:p-6" data-testid="total-observations" aria-labelledby="summary-title">
      <h2 id="summary-title" className="section-index">
        {t.title}
      </h2>
      <div className="mt-4 flex flex-wrap items-end gap-x-4 gap-y-1">
        <p className="font-display text-5xl leading-none font-semibold tracking-tight text-fg" data-testid="total-observations-value">
          {summary.total_events.toLocaleString(locale)}
        </p>
        <p className="pb-1 text-sm text-muted">
          {t.total} · {t.totalNote}
        </p>
      </div>
      <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-4">
        <Field label={t.synthetic}>{summary.synthetic_events.toLocaleString(locale)}</Field>
        <Field label={t.runs}>{summary.runs_total.toLocaleString(locale)}</Field>
        <Field label={t.firstObserved} mono>
          {formatTimestamp(summary.first_observed_at) ?? t.none}
        </Field>
        <Field label={t.lastObserved} mono>
          {formatTimestamp(summary.last_observed_at) ?? t.none}
        </Field>
      </dl>
      <div className="mt-6 grid gap-6 border-t border-line pt-6 sm:grid-cols-3">
        <CountBars title={t.byEngine} counts={summary.by_engine} labelMap={labels.engines} other={labels.unknownValue} total={summary.total_events} locale={locale} />
        <CountBars title={t.byKind} counts={summary.by_kind} labelMap={labels.kinds} other={labels.unknownValue} total={summary.total_events} locale={locale} />
        <CountBars title={t.byProtocol} counts={summary.by_app_protocol} labelMap={{}} other={null} total={summary.total_events} locale={locale} />
      </div>
    </section>
  );
}
