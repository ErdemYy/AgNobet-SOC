"use client";

import { useCallback, useEffect, useState } from "react";

import { codeText } from "@/lib/code-text";
import { useSession } from "@/components/auth/session-provider";
import { apiFailureCode } from "@/lib/api";
import { format, formatDateTime } from "@/lib/format";
import {
  analyzeLabFixture, ENGINE_NAMES, getEnginesStatus, getUnifiedSummary, latestUnifiedRun,
  type EngineHealth, type EngineSensor, type EnginesStatus, type UnifiedSummary,
} from "@/lib/ids-engines";

import { Button, Chip, Notice } from "../ui/primitives";
import { MetricCard } from "../ui/soc";
import { SourceHealthNote, type SensorLabels } from "./sensor-status";

type Labels = SensorLabels["engines"];
type State =
  | { status: "loading" }
  | { status: "ready"; engines: EnginesStatus; unified: UnifiedSummary }
  | { status: "error" };

const TONE = { ready: "success", unavailable: "muted", blocked: "warning", unknown: "warning" } as const;

function reasonLabel(t: Labels, reason: string | null): string | null {
  if (reason === null) return null;
  const map = t.reasons as Record<string, string>;
  return Object.hasOwn(map, reason) ? map[reason]! : t.reasons.unknown;
}

function EngineCard({ t, source, health, sensor, never }: { t: Labels; source: SensorLabels["sourceHealth"]; health: EngineHealth; sensor: EngineSensor | undefined; never: string }) {
  const run = sensor?.lastRun ?? null;
  const runStatus = run ? codeText(t.runStatus, run.status, t.reasons.unknown) : null;
  return (
    <div className="card-surface min-w-0 space-y-3 p-4" data-testid={`engine-${health.engine}`} data-state={health.state}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-medium text-fg">{t.engine[health.engine]}</h3>
        <Chip tone={TONE[health.state]} testId={`engine-${health.engine}-state`}>{t.states[health.state]}</Chip>
      </div>
      {health.reason && <p className="text-xs leading-relaxed text-muted" data-testid={`engine-${health.engine}-reason`}>{reasonLabel(t, health.reason)}</p>}
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
        <dt className="text-muted">{t.expected}</dt><dd className="font-mono">{health.expectedVersion}</dd>
        <dt className="text-muted">{t.verifiedVersion}</dt>
        <dd className="font-mono" data-testid={`engine-${health.engine}-verified`}>{sensor?.engineVersion ?? t.notVerified}</dd>
        <dt className="text-muted">{t.limits}</dt><dd className="font-mono">{health.memoryMib} MiB · {health.timeoutS} s · {health.platform}</dd>
        <dt className="text-muted">{t.lastRun}</dt>
        <dd data-testid={`engine-${health.engine}-last-run`} data-code={run?.errorCode ?? undefined}>
          {run ? `${formatDateTime(run.analyzedAt, never)} · ${runStatus}` : t.noRun}
        </dd>
      </dl>
      {sensor?.sourceHealth && <SourceHealthNote health={sensor.sourceHealth} labels={source} never={never} />}
    </div>
  );
}

export function IdsEnginesPanel({ labels, source, never }: { labels: Labels; source: SensorLabels["sourceHealth"]; never: string }) {
  const t = labels;
  const { request, isAdmin } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "danger" | "info"; text: string } | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    void Promise.all([getEnginesStatus(request, ctrl.signal), getUnifiedSummary(request, ctrl.signal)]).then(([e, u]) => {
      if (ctrl.signal.aborted) return;
      setState(e.ok && u.ok ? { status: "ready", engines: e.data, unified: u.data } : { status: "error" });
    });
    return () => ctrl.abort();
  }, [request, reload]);

  const analyze = useCallback(async () => {
    setBusy(true);
    setNotice(null);
    const result = await analyzeLabFixture(request);
    setBusy(false);
    if (!result.ok) {
      const code = apiFailureCode(result.failure);
      const known = Object.hasOwn(t.reasons, code) ? (t.reasons as Record<string, string>)[code]! : code;
      setNotice({ tone: "danger", text: format(t.failed, { reason: known }) });
      return;
    }
    setNotice(result.data.duplicate ? { tone: "info", text: t.duplicate } : { tone: "success", text: format(t.analyzed, { events: result.data.addedEvents }) });
    setReload((n) => n + 1);
  }, [request, t]);

  if (state.status === "loading") return <section aria-busy="true" data-testid="ids-engines" data-state="loading" className="space-y-2"><h2 className="font-medium text-fg">{t.title}</h2></section>;
  if (state.status === "error") return <section data-testid="ids-engines" data-state="error"><Notice tone="danger">{t.loadError}</Notice></section>;

  const { engines, unified } = state;
  const sensorFor = (kind: "suricata" | "zeek") => kind === "zeek"
    ? engines.sensors.find((s) => s.name === "offline-zeek-9.0.2")
    : engines.sensors.find((s) => s.kind === "suricata");
  const latest = latestUnifiedRun(unified);
  const canAnalyze = engines.engines.suricata.state === "ready";

  return (
    <section className="space-y-4" data-testid="ids-engines" data-state="ready">
      <div className="space-y-1">
        <h2 className="font-medium text-fg">{t.title}</h2>
        <p className="max-w-3xl text-xs leading-relaxed text-muted">{t.lead}</p>
      </div>
      <div className="grid min-w-0 gap-3 md:grid-cols-2">
        {ENGINE_NAMES.map((name) => <EngineCard key={name} t={t} source={source} health={engines.engines[name]} sensor={sensorFor(name)} never={never} />)}
      </div>
      <div className="space-y-2" data-testid="ids-unified">
        <h3 className="text-sm font-medium text-fg">{t.counters}</h3>
        {latest ? (
          <>
            <div className="grid min-w-0 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <MetricCard label={t.records} value={latest.records.total} testId="unified-records" note={format(t.recordsNote, { suricata: latest.records.suricata, zeek: latest.records.zeek })} />
              <MetricCard label={t.sharedFlows} value={latest.sharedFlows} testId="unified-shared" note={t.sharedNote} />
              <MetricCard label={t.alertRecords} value={latest.suricataAlertRecords} testId="unified-alert-records" note={t.engine.suricata} />
              <MetricCard label={t.signals} value={latest.signals} testId="unified-signals" note="" />
              <MetricCard label={t.incidents} value={latest.incidents} testId="unified-incidents" note="" />
              <MetricCard label={t.chains} value={latest.evidenceChainsComplete} testId="unified-chains" note="" />
            </div>
            <p className="font-mono text-[11px] text-muted" data-testid="unified-origin">{t.origin} · {formatDateTime(latest.analyzedAt, never)}</p>
          </>
        ) : <p className="text-sm text-muted" data-testid="unified-empty">{t.noUnified}</p>}
      </div>
      {isAdmin && (
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={() => void analyze()} loading={busy} disabled={!canAnalyze} data-testid="engines-analyze">{t.analyze}</Button>
          <p className="text-xs text-muted">{t.analyzeNote}</p>
        </div>
      )}
      {notice && <Notice tone={notice.tone} testId="engines-notice">{notice.text}</Notice>}
    </section>
  );
}
