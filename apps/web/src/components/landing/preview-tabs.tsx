"use client";

import Image from "next/image";
import { type KeyboardEvent, useId, useRef, useState } from "react";

import type { Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/dictionaries/tr";

type T = Dictionary["landing"]["preview"];

const src = (locale: Locale, id: string) => `/landing/previews/${locale}/${id}.webp`;

/**
 * Real screenshots of the locally running app (synthetic laboratory data,
 * isolated test database, a neutrally named analyst account), one per module
 * and per interface language.
 */
export function PreviewTabs({ t, locale }: { t: T; locale: Locale }) {
  const [current, setCurrent] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const base = useId();
  const tab = t.tabs[current] ?? t.tabs[0];

  function onKey(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const n = t.tabs.length;
    const next = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : null;
    if (next === null) return;
    e.preventDefault();
    setCurrent(next);
    tabs.current[next]?.focus();
  }

  if (!tab) return null;

  return (
    <div className="lp-reveal relative mt-14 lg:mt-20" data-testid="preview">
      <div className="lp-preview-glow pointer-events-none absolute -inset-x-[10%] -top-24 -bottom-10 -z-10" aria-hidden />

      <div id={`${base}-panel`} role="tabpanel" aria-labelledby={`${base}-tab-${tab.id}`}>
        <figure className="overflow-hidden rounded-lg border border-line-strong bg-ink shadow-[0_50px_140px_-50px_rgb(55_198_223/0.45)]">
          <div className="flex items-center gap-2 border-b border-line px-4 py-3" aria-hidden>
            <span className="size-2.5 rounded-full bg-line-strong" />
            <span className="size-2.5 rounded-full bg-line-strong" />
            <span className="size-2.5 rounded-full bg-line-strong" />
            <span className="ml-4 truncate font-mono text-[11px] text-muted">127.0.0.1:3000/{tab.id}</span>
          </div>
          <div className="relative aspect-[16/10] bg-black">
            {/* Every module image is in the DOM so switching never waits on the network; only the current one is visible. */}
            {t.tabs.map((x, i) => (
              <Image
                key={x.id}
                src={src(locale, x.id)}
                alt={i === current ? x.alt : ""}
                aria-hidden={i === current ? undefined : true}
                fill
                sizes="(min-width: 1440px) 1312px, 100vw"
                className={`object-cover object-top transition-opacity duration-500 ${i === current ? "opacity-100" : "opacity-0"}`}
              />
            ))}
          </div>
          <figcaption className="flex flex-col gap-1 border-t border-line px-4 py-3 font-mono text-[11px] sm:flex-row sm:items-center sm:justify-between sm:gap-6">
            <span className="text-fg/80">{t.caption}</span>
            <span className="text-muted" data-testid="preview-source">
              {t.source}
            </span>
          </figcaption>
        </figure>
      </div>

      <div
        role="tablist"
        aria-label={t.tabsLabel}
        className="lp-scroll-x lp-strip-fade -mx-5 mt-5 flex gap-2 overflow-x-auto px-5 pb-1 md:mx-0 md:grid md:grid-cols-5 md:gap-3 md:overflow-visible md:px-0 md:[mask-image:none]"
      >
        {t.tabs.map((x, i) => {
          const selected = i === current;
          return (
            <button
              key={x.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              id={`${base}-tab-${x.id}`}
              role="tab"
              type="button"
              aria-selected={selected}
              aria-controls={`${base}-panel`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setCurrent(i)}
              onKeyDown={(e) => onKey(e, i)}
              data-testid={`preview-tab-${x.id}`}
              className={`lp-focus group min-h-11 shrink-0 rounded-full px-4 font-mono text-[11px] tracking-[0.12em] uppercase transition-colors md:rounded-md md:border md:p-2 md:text-left ${
                selected
                  ? "bg-fg-strong text-black md:border-cyan/60 md:bg-ink md:text-fg-strong"
                  : "text-fg/70 hover:text-fg-strong md:border-line md:bg-black/40"
              }`}
            >
              <span aria-hidden className="relative hidden aspect-[16/10] overflow-hidden rounded-sm md:block">
                <Image src={src(locale, x.id)} alt="" fill sizes="240px" className={`object-cover object-top transition-opacity ${selected ? "opacity-100" : "opacity-55 group-hover:opacity-85"}`} />
              </span>
              <span className="md:mt-2 md:block md:px-1 md:pb-0.5">{x.name}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
