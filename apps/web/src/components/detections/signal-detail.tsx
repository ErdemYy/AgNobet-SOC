"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { ApiFailure } from "@/lib/api";
import { endpointName } from "@/lib/command-center";
import { detectionKind, getSignal, pick, signatureId, titleOf, type SignalDetail } from "@/lib/detections";
import { EMPTY_FILTERS as INCIDENT_FILTERS, listIncidents, titleOf as incidentTitle } from "@/lib/incidents";
import { useResource } from "../ui/use-resource";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";

import { Dialog, Notice } from "../ui/primitives";
import { Skeleton } from "../telemetry/shared";
import { KindBadge, OriginBadge, SeverityChip } from "./shared";

export type DetectionLabels = Dictionary["detections"];

type State = { status: "loading" } | { status: "ready"; signal: SignalDetail } | { status: "error"; failure: ApiFailure };


function Section({ title, children, testId }: { title: string; children: React.ReactNode; testId?: string }) {
  return (
    <section className="soc-signal-section" data-testid={testId}>
      <h3 className="font-mono text-[10px] tracking-widest text-muted uppercase">{title}</h3>
      <div className="mt-2">{children}</div>
    </section>
  );
}

function Pair({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="contents">
      <dt className="text-muted">{k}</dt>
      <dd className="min-w-0 break-all text-fg">{v}</dd>
    </div>
  );
}

export function SignalDetailDialog({
  id,
  labels,
  locale,
  onClose,
}: {
  id: string;
  labels: DetectionLabels;
  locale: string;
  onClose: () => void;
}) {
  const { request } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const t = labels.detail;
  const [relationRevision, retryRelations] = useState(0);
  const cases = useResource(useCallback((signal: AbortSignal) =>
    listIncidents(request, {...INCIDENT_FILTERS, signal_id: id}, 0, signal, 5), [request, id]), relationRevision);
  const numeric = (n: number) => n.toLocaleString(locale, {maximumFractionDigits: 20});

  useEffect(() => {
    const ctrl = new AbortController();
    void getSignal(request, id, ctrl.signal).then((r) => {
      if (!ctrl.signal.aborted) setState(r.ok ? { status: "ready", signal: r.data } : { status: "error", failure: r.failure });
    });
    return () => ctrl.abort();
  }, [request, id]);

  const s = state.status === "ready" ? state.signal : null;
  return (
    <Dialog title={s ? titleOf(s, locale) : t.title} onClose={onClose} testId="signal-detail" size="wide" closeLabel={t.close}>
      <div data-testid="signal-detail-state" data-state={state.status} className="space-y-4 text-sm">
        {state.status === "loading" && (
          <div role="status" className="space-y-2">
            <p className="sr-only">{t.loading}</p>
            <Skeleton className="h-6" />
            <Skeleton className="h-24" />
          </div>
        )}
        {state.status === "error" && (
          <Notice tone="danger" testId="signal-detail-error">
            {errorMessage(labels.errors, state.failure)}
          </Notice>
        )}
        {s && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <SeverityChip severity={s.severity} labels={labels} />
              <span className="font-mono text-xs text-muted" data-testid="detail-confidence">
                {s.confidence.toLocaleString(locale, {minimumFractionDigits: 2, maximumFractionDigits: 2})} · {labels.confidenceHeuristic}
              </span>
              <KindBadge detector={s.detector} labels={labels} />
              <OriginBadge origin={s.origin} labels={labels} />
            </div>
            {s.is_synthetic && <Notice tone="warning">{labels.labNote}</Notice>}
            {s.origin !== "derived" && s.origin !== "lab_simulation" && (
              <Notice tone={s.origin === "live" ? "info" : "warning"} testId="detail-origin-note">{labels.originNote[s.origin]}</Notice>
            )}

            {detectionKind(s.detector) === "signature" && (
              <Section title={t.signature} testId="detail-signature">
                <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                  <Pair k={t.signatureSid} v={<span data-testid="detail-signature-sid">{signatureId(s.rule) ?? "—"}</span>} />
                  <Pair k={t.signatureText} v={typeof s.context.metrics.signature === "string" ? s.context.metrics.signature : "—"} />
                  <Pair k={t.signatureSeverity} v={typeof s.context.metrics.suricata_severity === "number" ? numeric(s.context.metrics.suricata_severity) : "—"} />
                  <Pair k={t.signatureRuleset} v={typeof s.context.metrics.ruleset === "string" ? s.context.metrics.ruleset : "—"} />
                  <Pair k={t.signatureAction} v={typeof s.context.metrics.alert_action === "string" ? s.context.metrics.alert_action : "—"} />
                  <Pair k={t.signatureRecords} v={format(t.evidenceCount, { shown: s.evidence.length, total: s.evidence_count })} />
                </dl>
                <p className="mt-2 text-xs text-muted" data-testid="detail-signature-note">{t.signatureNote}</p>
              </Section>
            )}

            <Section title={t.explanation} testId="detail-explanation">
              <p className="leading-relaxed text-fg">{pick(s.context.explanation, locale)}</p>
              <p className="mt-2 text-xs text-muted">{t.heuristicNote}</p>
            </Section>

            <Section title={t.cases} testId="signal-cases">
              {cases.status === "loading" && <p role="status" className="text-muted">{t.loading}</p>}
              {cases.status === "error" && <p role="alert" className="text-muted">{t.casesUnavailable} <button type="button" className="text-primary underline" onClick={() => retryRelations(n => n + 1)}>{labels.states.retry}</button></p>}
              {cases.status === "ready" && (cases.data.items.length ? <>
                <ul className="space-y-2">{cases.data.items.map(item => <li key={item.id}>
                  <Link className="text-primary underline [overflow-wrap:anywhere]" data-testid="signal-case-link" href={`/incidents/${item.id}`}>{incidentTitle(item, locale)}</Link>
                </li>)}</ul>
                {cases.data.total > cases.data.items.length && <Link className="text-primary underline" href={`/incidents?signal=${encodeURIComponent(id)}`}>{t.allCases}</Link>}
              </> : <p className="text-muted">{t.noCases}</p>)}
            </Section>

            <Section title={t.conditions} testId="detail-conditions">
              <ul className="space-y-1.5">
                {s.context.conditions.map((c) => (
                  <li key={c.id} className="soc-condition flex flex-wrap items-baseline gap-x-2 font-mono text-xs" data-testid="detail-condition" data-met={c.met ? "true" : "false"}>
                    <span className={c.met ? "text-success" : "text-muted"}>{c.met ? "✓" : "–"}</span>
                    <span className="text-fg">{c.metric}</span>
                    <span className="text-muted">
                      {numeric(c.observed)} {c.operator} {numeric(c.threshold)}
                    </span>
                    <span className="text-muted">
                      ({c.required ? t.required : t.supporting}, {c.met ? t.met : t.notMet})
                    </span>
                  </li>
                ))}
              </ul>
            </Section>

            <Section title={t.metrics} testId="detail-metrics">
              <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                {Object.entries(s.context.metrics).map(([k, v]) => (
                  <Pair key={k} k={k} v={typeof v === "number" ? numeric(v) : String(v)} />
                ))}
              </dl>
            </Section>

            <Section title={t.mitre} testId="detail-mitre">
              {s.context.mitre.length > 0 ? (
                <ul className="space-y-2">
                  {s.context.mitre.map((m) => (
                    <li key={m.technique}>
                      <span className="font-mono text-xs text-primary">{m.technique}</span>
                      <p className="mt-0.5 text-muted">{pick(m.rationale, locale)}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-muted" data-testid="detail-mitre-none">
                  <span className="text-fg">{t.mitreNone}.</span> {s.context.mitre_note ? pick(s.context.mitre_note, locale) : ""}
                </p>
              )}
            </Section>

            <Section title={t.window} testId="detail-window">
              <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                <Pair k={t.bounds} v={`${formatDateTime(s.context.window.start)} → ${formatDateTime(s.context.window.end)}`} />
                <Pair k={t.firstSeen} v={formatDateTime(s.context.window.first_observed_at)} />
                <Pair k={t.lastSeen} v={formatDateTime(s.context.window.last_observed_at)} />
              </dl>
            </Section>

            <Section title={t.provenance} testId="detail-provenance">
              <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                <Pair k={t.engine} v={`${s.producer} ${s.producer_version} · ${s.detector} ${s.detector_version}`} />
                <Pair k={t.signalId} v={s.id} />
                <Pair k={t.rule} v={s.rule} />
                <Pair k={t.sensors} v={s.sensor_ids.join(", ") || "—"} />
                <Pair k={t.config} v={s.config_version} />
                <Pair k={t.detected} v={formatDateTime(s.detected_at)} />
                <Pair k={labels.filters.origin} v={labels.origin[s.origin]} />
                <Pair k={t.runs} v={s.run_ids.join(", ") || "—"} />
              </dl>
            </Section>

            <Section title={t.evidence} testId="detail-evidence">
              <p className="font-mono text-xs text-muted" data-testid="detail-evidence-count">
                {format(t.evidenceCount, { shown: s.evidence.length, total: s.evidence_count })}
              </p>
              {s.evidence_unavailable > 0 && (
                <p className="mt-1 text-xs text-warning">{format(t.evidenceUnavailable, { n: s.evidence_unavailable })}</p>
              )}
              <ul className="mt-2 space-y-1">
                {s.evidence.map((e) => (
                  <li key={e.id} data-testid="detail-evidence-row">
                    <details className="soc-evidence-record">
                      <summary className="font-mono text-[11px] text-muted">
                        <span className="text-fg">{formatDateTime(e.observed_at)}</span> · {e.engine}/{e.kind}<br />
                        {endpointName(e.src_ip, locale)}{e.src_port !== null ? `:${e.src_port}` : ""} → {endpointName(e.dst_ip, locale)}{e.dst_port !== null ? `:${e.dst_port}` : ""}<br />
                        {t.evidenceFile} {e.log_file}:{e.line_number} · {t.identifiers}
                      </summary>
                      <dl className="font-mono">
                        <Pair k={t.observationId} v={e.id} />
                        <Pair k={t.runId} v={e.run_id} />
                        <Pair k="SHA-256" v={e.record_sha256} />
                        <Pair k={t.eventType} v={e.engine_event_type} />
                        <Pair k={t.protocol} v={`${e.transport} / ${e.app_protocol ?? "—"}`} />
                      </dl>
                    </details>
                    <Link data-testid="signal-evidence-link" className="inline-block px-2 py-1 text-xs text-primary underline" href={`/telemetry?event=${encodeURIComponent(e.id)}`}>{t.openEvidence}</Link>
                  </li>
                ))}
              </ul>
            </Section>
          </>
        )}
      </div>
    </Dialog>
  );
}
