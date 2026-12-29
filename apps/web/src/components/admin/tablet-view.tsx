"use client";

import { useEffect, useRef, useState } from "react";

import { useSession } from "@/components/auth/session-provider";
import type { Locale } from "@/i18n/config";
import { tabletLabels } from "@/i18n/tablet";
import { apiFailureCode } from "@/lib/api";
import { plainError } from "@/lib/error-messages";
import { format, formatDateTime } from "@/lib/format";
import { getTabletStatus, tabletAction, type TabletAction, type TabletStatus } from "@/lib/tablet";
import { useTabletDevice } from "@/lib/tablet-device";

import { Button, Chip, Notice } from "../ui/primitives";

type State = { status: "loading" } | { status: "ready"; data: TabletStatus } | { status: "error" };
type Code = { digits: string; until: number; tablets: string };
const POLL = 3000;
const known = (s: TabletStatus) => s.tablets.map(t => t.id).join();

/** Adds the owner's tablet with one code. The link itself opens and closes without anybody pressing anything. */
export function TabletView({ locale }: { locale: Locale }) {
  const t = tabletLabels[locale];
  const { request } = useSession();
  const onTablet = useTabletDevice();
  const [state, setState] = useState<State>({ status: "loading" });
  const [busy, setBusy] = useState<TabletAction | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [code, setCode] = useState<Code | null>(null);
  const [now, setNow] = useState(() => Date.now());
  // An answer that was asked for before a button was pressed must not undo what the button showed.
  const turn = useRef(0);

  useEffect(() => {
    const ctrl = new AbortController();
    const load = async () => {
      const asked = turn.current;
      const result = await getTabletStatus(request, ctrl.signal);
      if (ctrl.signal.aborted || asked !== turn.current) return;
      setState(result.ok ? { status: "ready", data: result.data } : { status: "error" });
      if (!result.ok || result.data.code) return;
      setCode(shown => {
        // The code is gone: used by a tablet, or its time is over.
        if (shown && known(result.data) !== shown.tablets) setNotice(t.added);
        return null;
      });
    };
    void load();
    const poll = setInterval(() => { if (!document.hidden) void load(); }, POLL);
    return () => { ctrl.abort(); clearInterval(poll); };
  }, [request, t]);

  useEffect(() => {
    if (!code) return;
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(tick);
  }, [code]);

  const act = async (action: TabletAction) => {
    turn.current += 1;
    setBusy(action); setProblem(null); setNotice(null);
    const result = await tabletAction(request, action);
    turn.current += 1;
    setBusy(null);
    if (!result.ok) { setProblem(plainError(locale, apiFailureCode(result.failure), t.problems)); return; }
    const { data } = result;
    setState({ status: "ready", data });
    setNow(Date.now());
    setCode(data.code?.digits ? { digits: data.code.digits, until: Date.now() + data.code.expiresInSeconds * 1000, tablets: known(data) } : null);
    if (action === "remove") setNotice(t.removed);
  };

  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") return <Notice tone="info" testId="tablet-windows-only">{t.windowsOnly}</Notice>;
  if (onTablet) return <Notice tone="info" testId="tablet-on-pc">{t.onTablet}</Notice>;
  if (state.status === "loading") return <p className="text-muted" data-testid="tablet-loading">…</p>;
  if (state.status === "error") return <Notice tone="danger" testId="tablet-load-error">{t.loadError}</Notice>;

  const { data } = state, count = data.tablets.length;
  const left = code ? Math.max(0, Math.round((code.until - now) / 1000)) : 0;
  const shown = code && left > 0 ? code : null;
  const tone = data.state === "open" ? "success" : data.state === "none" || data.state === "opening" ? "muted" : "warning";

  return <div className="max-w-3xl space-y-6" data-testid="tablet-link" data-state={data.state}>
    <div aria-live="polite" className="space-y-3 empty:hidden">
      {problem && <Notice tone="danger" testId="tablet-problem">{problem}</Notice>}
      {notice && <Notice tone="success" testId="tablet-done">{notice}</Notice>}
    </div>

    {shown ? <section className="rounded-lg border border-line bg-surface p-6" aria-labelledby="tablet-code-title" data-testid="tablet-adding">
      <h2 id="tablet-code-title" className="font-display text-xl font-semibold text-fg">{t.codeTitle}</h2>
      <p className="ak-code mt-5" data-testid="tablet-code">{shown.digits.match(/\d{1,4}/g)!.map((part, i) => <span key={i}>{part}</span>)}</p>
      <p className="mt-3 text-sm text-muted"><span data-testid="tablet-code-left">{format(t.timeLeft, { m: Math.floor(left / 60), s: String(left % 60).padStart(2, "0") })}</span> · {t.codeOnce}</p>
      <ol className="mt-5 list-decimal space-y-1.5 pl-5 text-fg">{t.codeSteps.map(step => <li key={step}>{step}</li>)}</ol>
      <div className="mt-6"><Button data-testid="tablet-cancel" loading={busy === "cancel"} onClick={() => void act("cancel")}>{t.cancel}</Button></div>
    </section> : <section className="rounded-lg border border-line bg-surface p-6">
      <Chip tone={tone} testId="tablet-state">{t.states[data.state]}</Chip>
      <p className="mt-3 text-fg">{t.help[data.state]}</p>
      {data.code && <p className="mt-3 text-sm text-muted" data-testid="tablet-code-waiting">{t.codeWaiting}</p>}
      <div className="mt-5"><Button variant={count ? "secondary" : "primary"} data-testid="tablet-add" loading={busy === "add"} onClick={() => void act("add")}>
        {data.code ? t.newCode : count ? t.addAnother : t.add}</Button></div>
    </section>}

    {count > 0 && <section className="rounded-lg border border-line bg-surface p-6" aria-labelledby="tablet-list-title">
      <h2 id="tablet-list-title" className="font-display text-xl font-semibold text-fg">{t.tablets}</h2>
      <ul className="mt-3 divide-y divide-line" data-testid="tablet-list">{data.tablets.map((tablet, i) =>
        <li key={tablet.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
          <span className="text-fg">{format(t.tabletName, { n: i + 1 })}</span>
          <span className="text-sm text-muted" data-online={tablet.online}>{tablet.online ? t.online : format(t.seen, { when: formatDateTime(new Date(tablet.lastSeen * 1000).toISOString()) })}</span>
        </li>)}</ul>
      <div className="mt-4"><Button variant="danger" data-testid="tablet-remove" loading={busy === "remove"} onClick={() => void act("remove")}>{count > 1 ? t.removeAll : t.remove}</Button></div>
    </section>}

    <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted" data-testid="tablet-facts">{t.facts.map(fact => <li key={fact}>{fact}</li>)}</ul>
  </div>;
}
