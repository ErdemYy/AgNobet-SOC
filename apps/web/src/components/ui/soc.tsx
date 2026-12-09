"use client";

import Link from "next/link";
import { useId, useState, type CSSProperties, type ReactNode } from "react";

/** `text` renders a word or date value at the smaller text size so it never breaks mid-word in a narrow card. */
export function MetricCard({ label, value, note, testId, href, text }: { label: string; value: ReactNode; note: ReactNode; testId?: string; href?: string; text?: boolean }) {
  return <div className="soc-metric card-surface"><p className="soc-metric-label">{label}</p><p className={`soc-metric-value ${text || (typeof value === "string" && value.length > 12) ? "is-text" : ""}`} data-testid={testId}>{href ? <Link href={href} className="rounded-sm hover:underline" aria-label={`${label}: ${value}`} data-testid={testId && `${testId}-link`}>{value}</Link> : value}</p><div className="soc-metric-note">{note}</div></div>;
}

/** Native meters expose real values to assistive technology without a chart runtime. */
export function Distribution({ rows, empty, locale = "tr" }: { rows: {label: string; value: number; color?: string; href?: string}[]; empty: string; locale?: string }) {
  const total = rows.reduce((n, r) => n + r.value, 0);
  if (!total) return <p className="text-sm text-muted">{empty}</p>;
  return <div className="soc-distribution">{rows.map((r) => <div key={r.label} className="soc-distribution-row" style={{"--bar-color": r.color} as CSSProperties}>
    {r.href ? <Link href={r.href} className="text-primary underline">{r.label}</Link> : <span>{r.label}</span>}<meter min={0} max={total} value={r.value} aria-label={r.label} /><output>{r.value.toLocaleString(locale)}</output>
  </div>)}</div>;
}

export function CopyValue({ value, labels, preview }: { value: string; labels: {copy: string; copied: string; copyFailed: string}; preview?: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  return <span className="soc-copy"><code>{state === "failed" ? value : preview ?? value}</code><button type="button" aria-label={`${labels.copy}: ${value}`} title={labels.copy}
    onClick={() => { if (!navigator.clipboard) { setState("failed"); return; } void navigator.clipboard.writeText(value).then(() => setState("copied"), () => setState("failed")); }}><span aria-hidden>⧉</span></button>
    <span role="status" className={state === "failed" ? "text-xs text-warning" : "sr-only"}>{state === "copied" ? labels.copied : state === "failed" ? labels.copyFailed : ""}</span></span>;
}

export function HelpTip({ label, children }: {label: string; children: ReactNode}) {
  const id = useId(); const [open, setOpen] = useState(false);
  return <span className="soc-inline-help" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
    <button type="button" aria-label={label} aria-describedby={open ? id : undefined} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onClick={() => setOpen(true)} onKeyDown={e => {if(e.key === "Escape") setOpen(false);}} className="size-9 rounded-md border border-line text-xs text-muted">?</button>
    {open && <span id={id} role="tooltip">{children}</span>}
  </span>;
}
