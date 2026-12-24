"use client";

import { useEffect, useState } from "react";

import { codeText } from "@/lib/code-text";
import { useSession } from "@/components/auth/session-provider";
import type { TabletLabels } from "@/i18n/tablet";
import { apiFailureCode } from "@/lib/api";
import { format } from "@/lib/format";
import { getTabletStatus, tabletAction, type TabletAction, type TabletStatus } from "@/lib/tablet";

import { Button, Chip, Notice } from "../ui/primitives";

type State = { status: "loading" } | { status: "ready"; data: TabletStatus } | { status: "error" };

/** Admin control of the read-only tablet bridge: on/off, address, certificate code, one-time pairing, unpairing. */
export function TabletView({ labels: t }: { labels: TabletLabels }) {
  const { request } = useSession();
  const [state, setState] = useState<State>({ status: "loading" });
  const [busy, setBusy] = useState<TabletAction | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [code, setCode] = useState<{ value: string; until: number } | null>(null);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const ctrl = new AbortController();
    const load = () =>
      getTabletStatus(request, ctrl.signal).then((result) => {
        if (ctrl.signal.aborted) return;
        setState(result.ok ? { status: "ready", data: result.data } : { status: "error" });
      });
    void load();
    const poll = setInterval(() => void load(), 5000); // the bridge can stop itself on a network change
    return () => {
      ctrl.abort();
      clearInterval(poll);
    };
  }, [request]);

  useEffect(() => {
    if (!code) return;
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(tick);
  }, [code]);

  const act = async (action: TabletAction) => {
    setBusy(action);
    setProblem(null);
    setNotice(null);
    const result = await tabletAction(request, action);
    setBusy(null);
    if (!result.ok) {
      const reason = apiFailureCode(result.failure);
      setProblem(codeText(t.reasons, reason, t.otherReason));
      return;
    }
    setState({ status: "ready", data: result.data });
    if (action === "pair" && result.data.pairing?.code) {
      setCode({ value: result.data.pairing.code, until: Date.now() + result.data.pairing.expiresInSeconds * 1000 });
    }
    if (action === "stop") setCode(null);
    if (action === "revoke") setNotice(t.revoked);
  };

  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") {
    return <Notice tone="info" testId="tablet-windows-only">{t.windowsOnly}</Notice>;
  }
  if (state.status === "loading") return <p className="text-muted" data-testid="tablet-loading">…</p>;
  if (state.status === "error") return <Notice tone="danger" testId="tablet-load-error">{t.loadError}</Notice>;

  const data = state.data;
  const left = code ? Math.max(0, Math.round((code.until - now) / 1000)) : 0;
  const showCode = code && left > 0 && data.running;
  const reason = !data.running && data.stoppedReason ? t.reasons[data.stoppedReason] ?? data.stoppedReason : null;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      <section className="rounded-lg border border-line bg-surface p-6" data-testid="tablet-bridge">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-lg font-semibold text-fg">{t.status}</h2>
          <Chip tone={data.running ? "success" : "muted"} testId="tablet-state">{data.running ? t.running : t.stopped}</Chip>
        </div>
        {reason && <p className="mt-3 text-sm text-muted" data-testid="tablet-reason">{reason}</p>}
        {problem && <div className="mt-4"><Notice tone="danger" testId="tablet-problem">{problem}</Notice></div>}
        {notice && <div className="mt-4"><Notice tone="success" testId="tablet-notice">{notice}</Notice></div>}

        {data.running && (
          <dl className="mt-6 grid gap-5 sm:grid-cols-2">
            <div>
              <dt className="font-mono text-[11px] tracking-wider text-muted uppercase">{t.address}</dt>
              <dd className="mt-1 font-mono text-2xl text-fg" data-testid="tablet-address">{data.address}</dd>
            </div>
            <div>
              <dt className="font-mono text-[11px] tracking-wider text-muted uppercase">{t.certificate}</dt>
              <dd className="mt-1 font-mono text-2xl text-fg" data-testid="tablet-certificate">{data.certificate}</dd>
              <p className="mt-1 text-xs text-muted">{t.certificateHint}</p>
            </div>
          </dl>
        )}

        <div className="mt-6 flex flex-wrap gap-3">
          {data.running ? (
            <Button data-testid="tablet-stop" loading={busy === "stop"} onClick={() => void act("stop")}>{t.stop}</Button>
          ) : (
            <Button variant="primary" data-testid="tablet-start" loading={busy === "start"} onClick={() => void act("start")}>{t.start}</Button>
          )}
        </div>

        <ul className="mt-6 list-disc space-y-1 pl-5 text-sm text-muted" data-testid="tablet-rules">
          {t.rules.map((rule) => <li key={rule}>{rule}</li>)}
        </ul>
      </section>

      <section className="rounded-lg border border-line bg-surface p-6" data-testid="tablet-pairing">
        <h2 className="font-display text-lg font-semibold text-fg">{t.pairTitle}</h2>
        <p className="mt-2 text-sm text-muted">{t.pairHint}</p>
        {showCode ? (
          <div className="mt-5">
            <p className="font-mono text-[11px] tracking-wider text-muted uppercase">{t.pairCode}</p>
            <p className="mt-1 font-mono text-4xl tracking-[0.3em] text-fg" data-testid="tablet-code">{code.value}</p>
            <p className="mt-1 text-xs text-muted" data-testid="tablet-code-left">{format(t.secondsLeft, { n: left })}</p>
          </div>
        ) : data.pairing ? (
          <p className="mt-5 text-sm text-muted" data-testid="tablet-code-pending">{t.pairPending}</p>
        ) : null}
        <div className="mt-5 flex flex-col gap-3">
          <Button variant="primary" data-testid="tablet-pair" disabled={!data.running} loading={busy === "pair"} onClick={() => void act("pair")}>{t.pair}</Button>
          <p className="text-sm text-muted">{t.devices}: <span className="font-mono text-fg" data-testid="tablet-devices">{data.pairedDevices}</span></p>
          <Button data-testid="tablet-revoke" disabled={data.pairedDevices === 0} loading={busy === "revoke"} onClick={() => void act("revoke")}>{t.revoke}</Button>
        </div>
      </section>
    </div>
  );
}
