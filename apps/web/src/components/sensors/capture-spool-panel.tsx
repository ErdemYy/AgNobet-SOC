"use client";

import { useEffect, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import { getSpoolStatus, type SpoolStatus } from "@/lib/capture-spool";
import { format, formatDateTime } from "@/lib/format";
import { getEnginesStatus, type EnginesStatus } from "@/lib/ids-engines";

import { EndReason } from "../ui/end-reason";
import { Chip, Notice } from "../ui/primitives";
import { MetricCard } from "../ui/soc";
import type { SensorLabels } from "./sensor-status";

type State = { status: "loading" } | { status: "ready"; spool: SpoolStatus; engines: EnginesStatus } | { status: "error" };
const ENGINE_TONE = { ready: "success", unavailable: "muted", blocked: "warning", unknown: "warning" } as const;

/** Read-only status of the consented capture pipeline. It has no controls: nothing here starts a capture. */
export function CaptureSpoolPanel({ labels, never, locale }: { labels: SensorLabels; never: string; locale: string }) {
  const t = labels.spool;
  const { request } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    const ctrl = new AbortController();
    void Promise.all([getSpoolStatus(request, ctrl.signal), getEnginesStatus(request, ctrl.signal)]).then(([s, e]) => {
      if (ctrl.signal.aborted) return;
      setState(s.ok && e.ok ? { status: "ready", spool: s.data, engines: e.data } : { status: "error" });
    });
    return () => ctrl.abort();
  }, [request]);

  if (state.status === "loading") return <section aria-busy="true" data-testid="capture-spool" data-state="loading"><h2 className="font-medium text-fg">{t.title}</h2></section>;
  if (state.status === "error") return <section data-testid="capture-spool" data-state="error"><Notice tone="danger">{t.loadError}</Notice></section>;

  const { spool, engines } = state;
  const producer = (t.producerStates as Record<string, string>)[spool.producerState] ?? spool.producerState;
  const last = spool.lastChunk;
  return (
    <section className="space-y-4" data-testid="capture-spool" data-state="ready">
      <div className="space-y-1">
        <h2 className="font-medium text-fg">{t.title}</h2>
        <p className="max-w-3xl text-xs leading-relaxed text-muted" data-testid="capture-spool-lead">{process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1" ? t.leadWindows : t.lead}</p>
      </div>
      <dl className="card-surface grid gap-x-6 gap-y-2 p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
        <div><dt className="text-muted">{t.consent}</dt>
          <dd data-testid="spool-consent"><Chip tone={spool.consentGranted ? "warning" : "muted"}>{spool.consentGranted ? format(t.consentActive, { n: spool.activeConsents }) : t.consentNone}</Chip></dd></div>
        <div><dt className="text-muted">{t.producer}</dt>
          <dd data-testid="spool-producer">{producer}{spool.stopReason && <> · <EndReason code={spool.stopReason} locale={locale} /></>}</dd></div>
        <div><dt className="text-muted">{t.suricata}</dt>
          <dd data-testid="spool-suricata"><Chip tone={ENGINE_TONE[engines.engines.suricata.state]}>{labels.engines.states[engines.engines.suricata.state]}</Chip></dd></div>
        <div><dt className="text-muted">{t.zeek}</dt>
          <dd data-testid="spool-zeek"><Chip tone={ENGINE_TONE[engines.engines.zeek.state]}>{labels.engines.states[engines.engines.zeek.state]}</Chip></dd></div>
      </dl>
      <div className="grid min-w-0 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <MetricCard label={t.queue} value={spool.ledger.pending} testId="spool-pending" note="" />
        <MetricCard label={t.failed} value={spool.ledger.failed} testId="spool-failed" note="" />
        <MetricCard label={t.partial} value={spool.ledger.partial} testId="spool-partial" note="" />
        <MetricCard label={t.quarantined} value={spool.ledger.quarantined} testId="spool-quarantined" note="" />
        <MetricCard label={t.deleted} value={spool.ledger.deleted} testId="spool-deleted" note="" />
      </div>
      <p className="text-xs" data-testid="spool-last-chunk">
        <span className="text-muted">{t.lastChunk}: </span>
        {last ? <span className="font-mono">#{last.seq} · {(t.chunkStatus as Record<string, string>)[last.status]} · {last.sha256.slice(0, 16)}… · {formatDateTime(last.at, never)}{last.errorCode ? ` · ${last.errorCode}` : ""}</span> : t.noChunk}
      </p>
      <div className="space-y-1 text-xs text-muted" data-testid="spool-privacy">
        <p><span className="text-fg">{t.privacy}: </span>{format(t.privacyLines, { hours: spool.limits.maxRetentionHours, quota: spool.limits.maxQuotaMib, chunk: spool.limits.chunkSeconds, chunkMib: spool.limits.chunkMaxMib })}</p>
        <p data-testid="spool-source">{t.source}</p>
      </div>
    </section>
  );
}
