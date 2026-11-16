"use client";

import { useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { ApiFailure } from "@/lib/api";
import { getSignal, pick, titleOf, type SignalDetail } from "@/lib/detections";
import { errorMessage } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";

import { Dialog, Notice } from "../ui/primitives";
import { Skeleton } from "../telemetry/shared";
import { LabBadge, SeverityChip } from "./shared";

export type DetectionLabels = Dictionary["detections"];

type State = { status: "loading" } | { status: "ready"; signal: SignalDetail } | { status: "error"; failure: ApiFailure };

const MAX_EVIDENCE_ROWS = 50;

function Section({ title, children, testId }: { title: string; children: React.ReactNode; testId?: string }) {
  return (
    <section className="border-t border-line pt-4" data-testid={testId}>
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

  useEffect(() => {
    const ctrl = new AbortController();
    void getSignal(request, id, ctrl.signal).then((r) => {
      if (!ctrl.signal.aborted) setState(r.ok ? { status: "ready", signal: r.data } : { status: "error", failure: r.failure });
    });
    return () => ctrl.abort();
  }, [request, id]);

  const s = state.status === "ready" ? state.signal : null;
  return (
    <Dialog title={s ? titleOf(s, locale) : t.title} onClose={onClose} testId="signal-detail" size="wide">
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
                {s.confidence.toFixed(2)} · {labels.confidenceHeuristic}
              </span>
              {s.is_synthetic && <LabBadge labels={labels} />}
            </div>
            {s.is_synthetic && <Notice tone="warning">{labels.labNote}</Notice>}

            <Section title={t.explanation} testId="detail-explanation">
              <p className="leading-relaxed text-fg">{pick(s.context.explanation, locale)}</p>
              <p className="mt-2 text-xs text-muted">{t.heuristicNote}</p>
            </Section>

            <Section title={t.conditions} testId="detail-conditions">
              <ul className="space-y-1.5">
                {s.context.conditions.map((c) => (
                  <li key={c.id} className="flex flex-wrap items-baseline gap-x-2 font-mono text-xs" data-testid="detail-condition" data-met={c.met ? "true" : "false"}>
                    <span className={c.met ? "text-success" : "text-muted"}>{c.met ? "✓" : "–"}</span>
                    <span className="text-fg">{c.metric}</span>
                    <span className="text-muted">
                      {c.observed} {c.operator} {c.threshold}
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
                  <Pair key={k} k={k} v={String(v)} />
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
                <Pair k="[start, end)" v={`${formatDateTime(s.context.window.start)} → ${formatDateTime(s.context.window.end)}`} />
                <Pair k={t.firstSeen} v={formatDateTime(s.context.window.first_observed_at)} />
                <Pair k={t.lastSeen} v={formatDateTime(s.context.window.last_observed_at)} />
              </dl>
            </Section>

            <Section title={t.provenance} testId="detail-provenance">
              <dl className="grid grid-cols-[minmax(0,auto)_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                <Pair k={t.engine} v={`${s.producer} ${s.producer_version} · ${s.detector} ${s.detector_version}`} />
                <Pair k={t.config} v={s.config_version} />
                <Pair k={t.detected} v={formatDateTime(s.detected_at)} />
                <Pair k={labels.filters.origin} v={labels.origin[s.origin]} />
                <Pair k={t.runs} v={s.run_ids.join(", ") || "—"} />
              </dl>
            </Section>

            <Section title={t.evidence} testId="detail-evidence">
              <p className="font-mono text-xs text-muted" data-testid="detail-evidence-count">
                {format(t.evidenceCount, { shown: Math.min(s.evidence.length, MAX_EVIDENCE_ROWS), total: s.evidence_count })}
              </p>
              {s.evidence_unavailable > 0 && (
                <p className="mt-1 text-xs text-warning">{format(t.evidenceUnavailable, { n: s.evidence_unavailable })}</p>
              )}
              <ul className="mt-2 space-y-1">
                {s.evidence.slice(0, MAX_EVIDENCE_ROWS).map((e) => (
                  <li key={e.id} className="font-mono text-[11px] break-all text-muted" data-testid="detail-evidence-row">
                    <span className="text-fg">{formatDateTime(e.observed_at)}</span> {e.engine}/{e.kind} {e.src_ip}
                    {e.src_port !== null ? `:${e.src_port}` : ""} → {e.dst_ip}
                    {e.dst_port !== null ? `:${e.dst_port}` : ""} · {t.evidenceFile} {e.log_file}:{e.line_number}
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
