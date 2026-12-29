"use client";

import Link from "next/link";

import type { ConnectionState } from "@/lib/health";

import { useHealth } from "./health-provider";

export interface StatusLabels {
  indicatorLabel: string;
  states: Record<ConnectionState, string>;
}

export const STATE_TONE: Record<ConnectionState, string> = {
  checking: "bg-muted",
  connected: "bg-success",
  restricted: "bg-warning",
  degraded: "bg-warning",
  disconnected: "bg-danger",
};

/** Compact connection indicator for the header. */
export function StatusPill({ labels }: { labels: StatusLabels }) {
  const { health } = useHealth();
  const text = labels.states[health.state];
  return (
    <Link
      href="/#durum"
      className="touch-target group inline-flex items-center gap-2 rounded-full border border-line bg-surface/70 px-3 py-1.5 font-mono text-[11px] tracking-wide text-fg uppercase transition-colors hover:border-line-strong"
      aria-label={`${labels.indicatorLabel}: ${text}`}
      data-testid="status-pill"
      data-state={health.state}
    >
      <span className="relative flex size-2">
        {health.state === "connected" && (
          <span className="absolute inline-flex size-full animate-ping rounded-full bg-success opacity-60 motion-reduce:hidden" />
        )}
        <span className={`relative inline-flex size-2 rounded-full ${STATE_TONE[health.state]}`} />
      </span>
      <span>{text}</span>
    </Link>
  );
}
