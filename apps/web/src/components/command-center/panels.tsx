"use client";

import { DETECTOR_NAMES } from "@/components/live-network/attack-lab";
import Link from "next/link";
import { useId, type ReactNode } from "react";

import { Icon, type AnyIcon } from "@/components/shell/icons";
import { isDemoProfile } from "@/lib/data-profile";
import type { CommandLabels } from "@/i18n/command-center";
import type { TimelineEntry } from "@/lib/command-center";
import type { ApiState } from "./use-api";

type L = CommandLabels["cc"];

export function Panel({ title, tools, href, linkLabel, children, testId, className, demoLabel }: {
  title: string; tools?: ReactNode; href?: string | undefined; linkLabel?: string; children: ReactNode; testId?: string; className?: string;
  /** Shown only in the fixture build (DEMO label on every panel). */
  demoLabel?: string;
}) {
  const id = useId();
  const demo = isDemoProfile();
  return <section className={`cc-panel ${className ?? ""}`} aria-labelledby={id} data-testid={testId}>
    <div className="cc-panel-head">
      <h2 id={id}>{title}</h2>
      <div className="cc-panel-tools">
        {tools}
        {demo && demoLabel && <span className="cc-demo" data-size="sm">{demoLabel}</span>}
        {href && <Link className="cc-panel-link" href={href}>{linkLabel}<Icon name="chevron" size={14} /></Link>}
      </div>
    </div>
    {children}
  </section>;
}

/** Renders the right state for a resource; `children` only ever sees real data. */
export function Resource<T>({ state, t, onRetry, children, skeleton = "h-24", quiet = false }: {
  state: ApiState<T>; t: L; onRetry: () => void; children: (data: T) => ReactNode; skeleton?: string;
  /** The page already shows one central connection alert: say only that this value is unknown. */
  quiet?: boolean;
}) {
  if (quiet && state.status === "error") return <p className="cc-empty" data-state="unknown">{t.unknown}</p>;
  if (state.status === "loading") return <div className="cc-panel-body" role="status" data-cc-loading>
    <span className="sr-only">{t.loading}</span><div className={`cc-skeleton ${skeleton}`} /></div>;
  if (state.status === "restricted") return <p className="cc-empty" data-state="restricted"><Icon name="lock" size={16} />{t.restrictedLong}</p>;
  if (state.status === "absent") return <p className="cc-empty" data-state="unsupported"><Icon name="info" size={16} />{t.unsupported}</p>;
  if (state.status === "error") return <div className="cc-error" role="alert" data-state="error">
    <span>{t.errorLong}</span><button type="button" className="cc-button" onClick={onRetry}><Icon name="refresh" size={14} />{t.retry}</button></div>;
  return <>{children(state.data)}</>;
}

/** A status-strip value: a real number, or the reason there is none (never a substituted zero). */
export type Metric =
  | { kind: "value"; value: ReactNode; unit?: string | undefined; tone?: "critical" | "warning" | undefined }
  | { kind: "loading" }
  | { kind: "state"; state: "running" | "idle" | "unavailable" | "unsupported" | "error" | "restricted"; text: ReactNode };

export function StatusCell({ icon, label, metric, note, href, testId, loadingLabel, weight = "primary" }: {
  weight?: "primary" | "secondary"; icon: AnyIcon; label: string; metric: Metric; note?: ReactNode; href?: string | undefined; testId: string; loadingLabel: string;
}) {
  const body = <>
    <Icon name={icon} size={22} className="cc-cell-icon" />
    <span className="cc-cell-main">
      <span className="cc-cell-label">{label}</span>
      {metric.kind === "value"
        ? <span className="cc-cell-value" data-testid={testId} data-state="value" data-tone={metric.tone}>{metric.value}{metric.unit && <small>{metric.unit}</small>}</span>
        : metric.kind === "loading"
          ? <span className="cc-cell-value" data-testid={testId} data-state="loading" role="status"><span className="cc-skeleton cc-cell-skeleton" /><span className="sr-only">{loadingLabel}</span></span>
          : <span className="cc-cell-state" data-testid={testId} data-state={metric.state}>{metric.text}</span>}
      {note && <span className="cc-cell-note">{note}</span>}
    </span>
  </>;
  return href ? <Link href={href} className="cc-cell" data-weight={weight}>{body}</Link> : <div className="cc-cell" data-weight={weight}>{body}</div>;
}

export function Bars({ rows, locale, empty }: { rows: { label: string; value: number; share?: number }[]; locale: string; empty: string }) {
  const total = rows.reduce((a, r) => a + r.value, 0);
  if (!rows.length || total === 0) return <p className="cc-empty">{empty}</p>;
  return <ul className="cc-bars">{rows.map(r => {
    const share = r.share ?? r.value / total;
    return <li key={r.label} className="cc-bar">
      <span className="truncate" title={r.label}>{r.label}</span>
      <span className="cc-bar-track" aria-hidden><span className="cc-bar-fill" style={{ width: `${Math.max(1, share * 100)}%` }} /></span>
      <output>{r.value.toLocaleString(locale)} · {(share * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%</output>
    </li>;
  })}</ul>;
}

export function EventsTable({ entries, t, incidentHistory, locale, onSignal }: {
  entries: TimelineEntry[]; t: L; incidentHistory: Record<string, string>; locale: string; onSignal: (id: string, el: HTMLElement) => void;
}) {
  if (!entries.length) return <p className="cc-empty">{t.events.empty}</p>;
  const time = (iso: string) => {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? "—" : d.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  };
  return <table className="cc-table" data-testid="cc-timeline">
    <thead><tr><th scope="col">{t.events.time}</th><th scope="col">{t.events.event}</th><th scope="col">{t.events.source}</th></tr></thead>
    <tbody>{entries.map((e, i) => <tr key={`${e.kind}-${e.at}-${i}`} data-kind={e.kind}>
      <td><time dateTime={e.at} title={new Date(e.at).toLocaleString(locale)}>{time(e.at)}</time></td>
      {e.kind === "signal" ? <>
        <td><span className="cc-event"><span className="cc-sev" data-severity={e.severity} aria-hidden /><span>
          <button type="button" className="cc-link" onClick={ev => onSignal(e.signalId, ev.currentTarget)} aria-haspopup="dialog">{e.title}</button>
          <span className="sr-only"> ({t.severities[e.severity as keyof typeof t.severities] ?? e.severity})</span></span></span></td>
        <td className="font-mono">{e.source}</td>
      </> : e.kind === "incident" ? <>
        <td><span className="cc-event"><span className="cc-sev" data-severity="incident" aria-hidden /><span>
          <Link href={`/incidents/${encodeURIComponent(e.incidentId)}`} className="cc-link">{e.title}</Link>
          <span className="cc-cell-sub"> · {incidentHistory[e.action] ?? e.action}</span></span></span></td>
        <td>{e.actor === "user" ? t.events.analyst : t.events.system}</td>
      </> : <>
        <td><span className="cc-event"><span className="cc-sev" data-severity={e.event === "alert" ? (e.severity ?? "info") : "session"} aria-hidden /><span>
          {e.event === "alert" ? <>{t.events.alert}{e.detector && <span className="cc-cell-sub"> · {DETECTOR_NAMES[locale === "en" ? "en" : "tr"][e.detector] ?? e.detector}</span>}</> : e.event === "session_started" ? t.events.sessionStarted : t.events.sessionStopped}
          {e.event === "alert" && e.incidentId && <span className="whitespace-nowrap"> · <Link className="cc-link" href={`/incidents/${encodeURIComponent(e.incidentId)}`}>#{e.incidentId.slice(0, 8)}</Link></span>}</span></span></td>
        <td>{e.source && e.source in t.origins ? t.origins[e.source as keyof typeof t.origins] : t.events.liveSession}</td>
      </>}
    </tr>)}</tbody>
  </table>;
}
