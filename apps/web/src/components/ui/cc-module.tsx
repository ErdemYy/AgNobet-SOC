import type { FormEvent, ReactNode } from "react";

import { Icon, type AnyIcon } from "@/components/shell/icons";

/**
 * V2-01C building blocks for module pages (Threats, Incidents) on the V2-01B design system (`cc-*` in v2.css).
 * They only lay out values the caller already has: a missing summary is never drawn as a zero here.
 */

/** One status-strip cell. `children` is the value (a number, a short list or a state). */
export function StripCell({ icon, label, children, note }: { icon: AnyIcon; label: string; children: ReactNode; note?: ReactNode }) {
  return <div className="cc-cell">
    <Icon name={icon} size={22} className="cc-cell-icon" />
    <div className="cc-cell-main">
      <span className="cc-cell-label">{label}</span>
      {children}
      {note}
    </div>
  </div>;
}

/** Placeholder strip while the summary loads: cell outlines only, no numbers. */
export function StripSkeleton({ cells, label }: { cells: number; label: string }) {
  return <div className="cc-strip" role="status" aria-label={label}>
    {Array.from({ length: cells }, (_, i) => <div key={i} className="cc-cell"><div className="cc-cell-main">
      <span className="cc-skeleton cc-strip-skeleton-label" /><span className="cc-skeleton cc-cell-skeleton" /></div></div>)}
  </div>;
}

/**
 * Counts per severity as a proportional bar plus a labelled legend. The legend is the accessible part (every count is
 * written out next to its name); the bar is decoration and stays empty when every count is zero.
 */
export function SeverityDistribution<K extends string>({ order, counts, labels, testId, itemProps }: {
  order: readonly K[]; counts: Record<K, number>; labels: Record<K, string>; testId: string;
  itemProps?: (k: K) => Record<string, string | number | undefined>;
}) {
  return <>
    <span className="cc-dist" aria-hidden>
      {order.filter((k) => counts[k] > 0).map((k) => <span key={k} data-severity={k} style={{ flexGrow: counts[k] }} />)}
    </span>
    <ul className="cc-legend-inline" data-testid={testId}>
      {order.map((k) => <li key={k} data-severity={k} data-count={counts[k]} {...itemProps?.(k)}>
        <span className="cc-sev" data-severity={k} aria-hidden />{labels[k]} <b>{counts[k]}</b>
      </li>)}
    </ul>
  </>;
}

/** Severity as a V2 pill (dot + translated name; colour is never the only signal). */
export function SeverityPill({ severity, label, testId }: { severity: string; label: string; testId: string }) {
  return <span className="cc-pill" data-severity={severity} data-testid={testId} data-value={severity}>
    <span className="cc-sev" data-severity={severity} aria-hidden />{label}
  </span>;
}

/** Empty, no-match and failure states of a list, in a panel. */
export function StatePanel({ tone, icon, title, body, testId, children, action }: {
  tone: "empty" | "error"; icon: AnyIcon; title: string; body: ReactNode; testId: string; children?: ReactNode; action?: ReactNode;
}) {
  return <div role={tone === "error" ? "alert" : "status"} className="cc-panel cc-state" data-tone={tone} data-testid={testId}>
    <Icon name={icon} size={20} />
    <div><strong>{title}</strong><p>{body}</p>{children}</div>
    {action}
  </div>;
}

/** List loading state: a status line and row placeholders. */
export function ListSkeleton({ label, testId }: { label: string; testId: string }) {
  return <div role="status" data-testid={testId} className="cc-panel cc-loading">
    <p className="cc-muted">{label}</p>
    <span className="cc-skeleton h-11" />
    <span className="cc-skeleton h-11" />
    <span className="cc-skeleton h-11" />
  </div>;
}

/**
 * Filter bar: the everyday fields stay visible, the rest sits behind one disclosure. The disclosure says how many of its
 * fields are applied and starts open when a deep link set one of them, so no active filter is ever hidden.
 */
export function FilterBar({ label, testId, onSubmit, actions, children, more, moreLabel, moreActive }: {
  label: string; testId: string; onSubmit: (e: FormEvent) => void; actions: ReactNode; children: ReactNode;
  more: ReactNode; moreLabel: string; moreActive: number;
}) {
  return <form role="search" aria-label={label} onSubmit={onSubmit} className="cc-panel cc-filterform" data-testid={testId}>
    <div className="cc-filterbar">{children}<div className="cc-filterbar-actions">{actions}</div></div>
    <details className="cc-filter-more" data-testid="filter-more" open={moreActive > 0 || undefined}>
      <summary><Icon name="down" size={14} className="cc-disclosure-chevron" />{moreLabel}
        {moreActive > 0 && <span className="cc-chip" data-testid="filter-more-count">{moreActive}</span>}</summary>
      <div className="cc-filterbar">{more}</div>
    </details>
  </form>;
}
