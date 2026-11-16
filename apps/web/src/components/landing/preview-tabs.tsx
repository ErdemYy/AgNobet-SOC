"use client";

import Image from "next/image";
import { type KeyboardEvent, useId, useRef, useState } from "react";

import type { Dictionary } from "@/i18n/dictionaries/tr";

type T = Dictionary["landing"]["preview"];

/** Real screenshots of the locally running app (laboratory data), one per module. */
export function PreviewTabs({ t }: { t: T }) {
  const [current, setCurrent] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const base = useId();
  const tab = t.tabs[current] ?? t.tabs[0];

  function onKey(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const n = t.tabs.length;
    const next =
      e.key === "ArrowRight"
        ? (i + 1) % n
        : e.key === "ArrowLeft"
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

  if (!tab) return null;

  return (
    <div className="lp-reveal mt-14 lg:mt-20" data-testid="preview">
      <div
        role="tablist"
        aria-label={t.label}
        className="lp-scroll-x -mx-5 flex gap-1 overflow-x-auto px-5 lg:mx-0 lg:px-0"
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
              className={`lp-focus min-h-11 shrink-0 rounded-full px-4 font-mono text-[11px] tracking-[0.12em] uppercase transition-colors ${
                selected
                  ? "bg-fg-strong text-black"
                  : "text-fg/70 hover:text-fg-strong"
              }`}
            >
              {x.name}
            </button>
          );
        })}
      </div>

      <div
        id={`${base}-panel`}
        role="tabpanel"
        aria-labelledby={`${base}-tab-${tab.id}`}
        className="mt-6"
      >
        <figure className="overflow-hidden rounded-lg border border-line-strong bg-ink shadow-[0_40px_120px_-40px_rgb(58_155_255/0.35)]">
          <div
            className="flex items-center gap-2 border-b border-line px-4 py-3"
            aria-hidden
          >
            <span className="size-2.5 rounded-full bg-line-strong" />
            <span className="size-2.5 rounded-full bg-line-strong" />
            <span className="size-2.5 rounded-full bg-line-strong" />
            <span className="ml-4 truncate font-mono text-[11px] text-muted">
              127.0.0.1:3000/{tab.id}
            </span>
          </div>
          <div className="relative aspect-[16/10] bg-black">
            {/* Every tab image is in the DOM so switching never waits on the network; only the current one is visible. */}
            {t.tabs.map((x, i) => (
              <Image
                key={x.id}
                src={`/landing/previews/${x.id}.webp`}
                alt={i === current ? x.alt : ""}
                aria-hidden={i === current ? undefined : true}
                fill
                sizes="(min-width: 1440px) 1312px, 100vw"
                className={`object-cover object-top transition-opacity duration-500 ${i === current ? "opacity-100" : "opacity-0"}`}
              />
            ))}
          </div>
          <figcaption className="border-t border-line px-4 py-3 font-mono text-[11px] text-muted">
            {t.caption}
          </figcaption>
        </figure>
      </div>
    </div>
  );
}
