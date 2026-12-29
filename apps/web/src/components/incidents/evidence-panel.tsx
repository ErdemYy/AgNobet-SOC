"use client";

import Link from "next/link";
import { Fragment } from "react";

import { useSession } from "@/components/auth/session-provider";
import { codeText } from "@/lib/code-text";
import { endpointName } from "@/lib/command-center";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getEvidence, titleOf, type EvidenceChain, type EvidenceSignal, type Observation } from "@/lib/incidents";

import { Skeleton } from "../telemetry/shared";
import { DataTable, type Column } from "../ui/data-table";
import { Chip } from "../ui/primitives";
import { CopyValue } from "../ui/soc";
import { CardSection, FailurePanel, shortHash, useLoad, useRetry, type IncidentLabels } from "./shared";

const endpoint = (ip: string, port: number | null) => (port !== null ? `${ip}:${port}` : ip);

function ObservationsTable({ signal, labels, copyLabels, locale }: {
  locale: string;
  signal: EvidenceSignal; labels: IncidentLabels; copyLabels: {copy: string; copied: string; copyFailed: string};
}) {
  const t = labels.evidence;
  const columns: Column<Observation>[] = [
    {
      key: "engine",
      header: t.columns.engine,
      className: "font-mono text-xs",
      cell: (o) => (
        <span className="text-right md:text-left">
          {o.engine} · {o.kind}/{o.engine_event_type}
        </span>
      ),
    },
    {
      key: "source",
      header: t.columns.source,
      className: "font-mono text-xs",
      cell: (o) => (
        <span className="min-w-0 text-right break-all md:text-left" data-testid="evidence-source">
          <Link className="text-primary underline [overflow-wrap:anywhere]" data-testid="incident-evidence-link" href={`/telemetry?event=${encodeURIComponent(o.id)}`} aria-label={`${t.openObservation}: ${o.log_file}:${o.line_number}`}>
            {o.log_file}:{o.line_number}
          </Link>
        </span>
      ),
    },
    {
      key: "hash",
      header: t.columns.hash,
      className: "font-mono text-xs",
      cell: (o) => (
        <span className="min-w-0 whitespace-nowrap" title={o.record_sha256} data-testid="evidence-hash">
          <CopyValue value={o.record_sha256} preview={shortHash(o.record_sha256)} labels={copyLabels} />
        </span>
      ),
    },
    {
      key: "time",
      header: t.columns.time,
      className: "font-mono text-xs",
      cell: (o) => <span className="text-right md:text-left">{formatDateTime(o.observed_at)}</span>,
    },
    {
      key: "flow",
      header: t.columns.flow,
      className: "font-mono text-xs",
      cell: (o) => (
        <span className="min-w-0 text-right break-all md:text-left">
          <span className="block">{endpoint(endpointName(o.src_ip, locale), o.src_port)}</span>{" "}
          <span className="block text-muted">→ {endpoint(endpointName(o.dst_ip, locale), o.dst_port)}</span>
        </span>
      ),
    },
  ];
  return (
    <div className="cc-datatable"><DataTable
      columns={columns}
      rows={signal.observations}
      rowKey={(o) => o.id}
      rowTestId="evidence-observation-row"
      label={`${t.observationsHeading}: ${codeText(labels.detectors, signal.detector, labels.unknownValue)}`}
      testId="evidence-observations"
    /></div>
  );
}

function EvidenceBody({ data, labels, locale }: { data: EvidenceChain; labels: IncidentLabels; locale: string }) {
  const t = labels.evidence;
  const chain = t.chain as Record<string, string>;
  const classes = t.classifications as Record<string, string>;
  const copyLabels = locale === "tr"
    ? {copy: "Kopyala", copied: "Panoya kopyalandı.", copyFailed: "Panoya kopyalanamadı. Tam değeri seçebilirsiniz."}
    : {copy: "Copy", copied: "Copied to clipboard.", copyFailed: "Clipboard unavailable. You can select the full value."};
  return (
    <div className="space-y-6">
      <ol aria-label={t.chainLabel} className="flex flex-wrap items-center gap-x-2 gap-y-2" data-testid="evidence-chain">
        {data.chain.map((step, i) => (
          <Fragment key={step}>
            <li data-step={step}>
              <Chip tone={i === data.chain.length - 1 ? "primary" : "muted"}>{chain[step] ?? step}</Chip>
            </li>
            {i < data.chain.length - 1 && (
              <li aria-hidden className="font-mono text-xs text-muted">
                →
              </li>
            )}
          </Fragment>
        ))}
      </ol>

      <div>
        <h3 className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.runs}</h3>
        <ul className="mt-3 space-y-3">
          {data.runs.map((r) => (
            <li key={r.id} className="rounded-md border border-line bg-surface/40 p-3" data-testid="evidence-run">
              <dl className="grid gap-x-4 gap-y-1 text-xs sm:grid-cols-[minmax(0,9rem)_1fr]">
                <dt className="text-muted">{t.pcap}</dt>
                <dd className="font-mono break-all text-fg" data-testid="evidence-pcap">
                  {r.pcap_name}
                </dd>
                <dt className="text-muted">{t.sha256}</dt>
                <dd className="font-mono break-all text-fg" title={r.pcap_sha256} data-testid="evidence-pcap-hash">
                  {r.pcap_sha256 ? <CopyValue value={r.pcap_sha256} preview={shortHash(r.pcap_sha256, 16)} labels={copyLabels} /> : "—"}
                </dd>
                <dt className="text-muted">{t.classification}</dt>
                <dd className="text-fg">
                  {classes[r.classification] ?? r.classification} · {(labels.origin as Record<string, string>)[r.origin] ?? r.origin}
                </dd>
                <dt className="text-muted">{t.engines}</dt>
                <dd className="font-mono text-fg">
                  Suricata {r.suricata_version ?? "—"}{r.suricata_platform ? ` (${r.suricata_platform})` : ""} · Zeek {r.zeek_version ?? "—"}{r.zeek_platform ? ` (${r.zeek_platform})` : ""}
                </dd>
                <dt className="text-muted">{t.analyzed}</dt>
                <dd className="font-mono text-fg">{formatDateTime(r.analyzed_at)}</dd>
                <dt className="text-muted">{t.persisted}</dt>
                <dd className="font-mono text-fg">{formatDateTime(r.persisted_at)}</dd>
              </dl>
            </li>
          ))}
        </ul>
        {data.cross_engine_flows.length > 0 && (
          <div className="mt-4" data-testid="evidence-cross-engine">
            <h3 className="font-mono text-[10px] tracking-widest text-muted uppercase">{t.crossEngine}</h3>
            <p className="mt-1 text-xs text-muted">{t.crossEngineNote}</p>
            <ul className="mt-2 space-y-1 text-xs">
              {data.cross_engine_flows.map((c) => (
                <li key={c.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono" data-testid="evidence-cross-row">
                  <Chip tone="muted">{c.engine} {c.engine_version ?? "—"}</Chip>
                  <span className="break-all text-fg">{c.log_file}:{c.line_number}</span>
                  <span className="text-muted">{formatDateTime(c.observed_at)}</span>
                  <CopyValue value={c.record_sha256} preview={shortHash(c.record_sha256)} labels={copyLabels} />
                </li>
              ))}
            </ul>
          </div>
        )}
        {data.sensors.length > 0 && (
          <p className="mt-3 text-xs text-muted" data-testid="evidence-sensors">
            {t.sensors}: <span className="font-mono text-fg">{data.sensors.map((s) => s.name).join(", ")}</span>
          </p>
        )}
      </div>

      <div className="space-y-6">
        {data.signals.map((s) => (
          <div key={s.id} className="min-w-0 space-y-3" data-testid="evidence-signal" data-signal-id={s.id}>
            <div>
              <h3 className="text-sm font-medium text-fg [overflow-wrap:anywhere]">{titleOf(s, locale)}</h3>
              <p className="mt-0.5 font-mono text-[11px] text-muted [overflow-wrap:anywhere]">
                {s.detector}.{s.rule} · {t.producer} {s.producer} {s.producer_version} · {t.config} {s.config_version}
              </p>
              <p className="mt-1 font-mono text-xs text-muted" data-testid="evidence-count">
                {format(t.listed, { shown: s.observations.length, listed: s.observations_listed })}
              </p>
              {s.observations_unavailable > 0 && (
                <p className="mt-1 text-xs text-warning" role="status" data-testid="evidence-unavailable">
                  {format(t.unavailable, { n: s.observations_unavailable })}
                </p>
              )}
            </div>
            {s.observations.length > 0 ? <ObservationsTable locale={locale} signal={s} labels={labels} copyLabels={copyLabels} /> : <p className="text-sm text-muted">{t.noObservations}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Evidence is fetched with its own request (it can be large) and has its own
 * loading and error states; the rest of the page never waits for it.
 */
export function EvidenceSection({ id, reloadKey, labels, locale }: { id: string; reloadKey: number; labels: IncidentLabels; locale: string }) {
  const { request } = useSession();
  const [retry, bump] = useRetry();
  const state = useLoad((s) => getEvidence(request, id, s), [request, id, reloadKey, retry]);
  const t = labels.evidence;
  return (
    <CardSection title={t.title} lead={t.lead} testId="incident-evidence" id="incident-evidence">
      <div data-testid="incident-evidence-state" data-state={state.status}>
        {state.status === "loading" && (
          <div role="status" className="space-y-2" data-testid="evidence-loading">
            <p className="sr-only">{t.loading}</p>
            <Skeleton className="h-8" />
            <Skeleton className="h-24" />
          </div>
        )}
        {state.status === "error" && (
          <FailurePanel
            testId="evidence-error"
            title={t.errorTitle}
            body={errorMessage(labels.errors, state.failure)}
            retryLabel={t.retry}
            retryTestId="evidence-retry"
            onRetry={bump}
          />
        )}
        {state.status === "ready" && <EvidenceBody data={state.data} labels={labels} locale={locale} />}
      </div>
    </CardSection>
  );
}
