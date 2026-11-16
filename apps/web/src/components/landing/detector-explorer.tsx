"use client";

import { type KeyboardEvent, useId, useRef, useState } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";

import { Glyph, type GlyphName } from "./brand";

type T = Dictionary["landing"]["detection"];

const GLYPH: Record<string, GlyphName> = {
  port_scan: "scan",
  ssh: "key",
  beaconing: "pulse",
  dns_tunneling: "tunnel",
  dga: "dice",
  outbound: "upload",
};

/** Illustrative shape of each behaviour (decorative; not data). 32 bars, 0..1. */
const SKETCH: Record<string, number[]> = {
  port_scan: Array.from({ length: 32 }, (_, i) => (i % 2 ? 0.15 : 0.55 + ((i * 7) % 5) / 12)),
  ssh: Array.from({ length: 32 }, (_, i) => (i > 10 && i < 22 ? 0.75 + ((i * 3) % 4) / 16 : 0.08)),
  beaconing: Array.from({ length: 32 }, (_, i) => (i % 4 === 0 ? 0.8 : 0.05)),
  dns_tunneling: Array.from({ length: 32 }, (_, i) => 0.45 + ((i * 13) % 9) / 18),
  dga: Array.from({ length: 32 }, (_, i) => ((i * 29) % 11) / 11),
  outbound: Array.from({ length: 32 }, (_, i) => (i === 24 ? 1 : i > 20 && i < 28 ? 0.35 : 0.1)),
};

export function DetectorExplorer({ t }: { t: T }) {
  const [current, setCurrent] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const base = useId();
  const item = t.items[current] ?? t.items[0];

  function onKey(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const n = t.items.length;
    const next =
      e.key === "ArrowDown" || e.key === "ArrowRight"
        ? (i + 1) % n
        : e.key === "ArrowUp" || e.key === "ArrowLeft"
          ? (i - 1 + n) % n
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? n - 1
              : null;
    if (next === null) return;
    e.preventDefault();
    setCurrent(next);
    tabs.current[next]?.focus();
  }

  if (!item) return null;

  return (
    <div className="mt-16 grid gap-10 lg:mt-24 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.25fr)] lg:gap-16" data-testid="detector-explorer">
      <div
        role="tablist"
        aria-label={t.listLabel}
        aria-orientation="vertical"
        className="lp-scroll-x lp-strip-fade -mx-5 flex gap-2 overflow-x-auto px-5 pb-1 lg:mx-0 lg:block lg:overflow-visible lg:border-t lg:border-line lg:px-0 lg:pb-0"
      >
        {t.items.map((d, i) => {
          const selected = i === current;
          return (
            <button
              key={d.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              id={`${base}-tab-${d.id}`}
              role="tab"
              type="button"
              aria-selected={selected}
              aria-controls={`${base}-panel`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setCurrent(i)}
              onKeyDown={(e) => onKey(e, i)}
              data-testid={`detector-tab-${d.id}`}
              className={`lp-focus group flex min-h-11 shrink-0 items-center gap-2.5 rounded-full border px-4 py-2 lg:gap-4 text-left transition-colors lg:w-full lg:rounded-none lg:border-0 lg:border-b lg:border-line lg:px-0 lg:py-5 ${
                selected ? "border-fg-strong bg-fg-strong text-black lg:bg-transparent lg:text-fg-strong" : "border-line-strong text-fg/70 hover:text-fg-strong"
              }`}
            >
              <span className={`font-mono text-[10px] lg:text-[11px] ${selected ? "text-black/70 lg:text-cyan" : "text-muted"}`}>{String(i + 1).padStart(2, "0")}</span>
              <span className="flex-1 whitespace-nowrap text-sm lg:font-display lg:text-[clamp(1.25rem,1.8vw,1.75rem)] lg:whitespace-normal">
                {d.name}
              </span>
              <span
                aria-hidden
                className={`hidden h-px bg-cyan transition-all duration-500 lg:block ${selected ? "w-10 opacity-100" : "w-0 opacity-0"}`}
              />
            </button>
          );
        })}
      </div>

      <div
        id={`${base}-panel`}
        role="tabpanel"
        aria-labelledby={`${base}-tab-${item.id}`}
        tabIndex={0}
        className="lp-panel lp-focus relative overflow-hidden p-5 sm:p-10"
        data-testid="detector-panel"
      >
        <div key={item.id} className="lp-rise">
          <div className="flex items-start justify-between gap-6">
            <div>
              <p className="lp-mono text-[10px] text-cyan">{item.short}</p>
              <h3 className="mt-3 font-display text-[28px] leading-tight font-medium text-fg-strong sm:text-4xl">{item.name}</h3>
            </div>
            <Glyph name={GLYPH[item.id] ?? "node"} className="size-10 shrink-0 text-fg/80 sm:size-12" />
          </div>
          <dl className="mt-7 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-[0.8fr_0.8fr_1.4fr]">
            <div className="bg-ink px-4 py-3">
              <dt className="lp-mono text-[10px] text-muted">{t.metaWindow}</dt>
              <dd className="mt-1 font-mono text-[15px] text-fg-strong">{item.window}</dd>
            </div>
            <div className="bg-ink px-4 py-3">
              <dt className="lp-mono text-[10px] text-muted">{t.metaAttack}</dt>
              <dd className="mt-1 font-mono text-[15px] text-fg-strong">{item.attack}</dd>
            </div>
            <div className="col-span-2 bg-ink px-4 py-3 sm:col-span-1">
              <dt className="lp-mono text-[10px] text-muted">{t.metaSignals}</dt>
              <dd className="mt-1 font-mono text-[15px] text-fg-strong">{item.source}</dd>
            </div>
          </dl>

          <div className="mt-6">
            <p id={`${base}-th`} className="lp-mono text-[10px] text-muted">
              {t.metaThresholds}
            </p>
            <ul aria-labelledby={`${base}-th`} className="mt-2 border-t border-line">
              {item.thresholds.map((th) => (
                <li key={th} className="flex items-baseline gap-3 border-b border-line py-2.5 font-mono text-[13px] text-fg/90">
                  <span aria-hidden className="text-cyan">
                    ›
                  </span>
                  {th}
                </li>
              ))}
            </ul>
          </div>

          <p className="mt-6 max-w-xl text-[15px] leading-relaxed text-fg/80">{item.body}</p>

          <div aria-hidden className="mt-7 hidden h-14 items-end gap-[3px] sm:flex">
            {(SKETCH[item.id] ?? []).map((v, i) => (
              <span key={i} className="flex-1 rounded-[1px] bg-gradient-to-t from-primary/50 to-cyan/80" style={{ height: `${Math.max(4, v * 100)}%` }} />
            ))}
          </div>

          <p className="mt-6 inline-flex items-center gap-2 font-mono text-[11px] text-warning">
            <span className="inline-block size-1.5 rounded-full bg-warning" aria-hidden />
            {t.indicatorNote}
          </p>
        </div>
      </div>
    </div>
  );
}
