"use client";

import { useEffect, useRef, useState } from "react";
import { useCompact } from "@/components/ui/fold";

/** A section that has passed this height is the one being read: below the sticky bars, in the upper third. */
const line = () => Math.max(160, window.innerHeight * 0.3);

/** Keeps the marked link in the row, moving it sideways only. Without one the row starts at its first link. */
function centre(row: HTMLElement | null) {
  const link = row?.querySelector<HTMLElement>("a[aria-current]");
  if (row) row.scrollLeft = link ? link.offsetLeft - (row.clientWidth - link.offsetWidth) / 2 : 0;
}

/**
 * Links to the sections of the live page. On phones and tablets, where the sections are one column, the section being
 * read is marked for the eye and for screen readers, and its link is kept inside the scrolling row.
 */
export function SectionNav({ label, items }: { label: string; items: readonly { id: string; text: string }[] }) {
  const compact = useCompact();
  const nav = useRef<HTMLElement>(null);
  const [current, setCurrent] = useState<string | null>(null);
  useEffect(() => {
    if (!compact) return;
    let frame = 0;
    const read = () => {
      frame = 0;
      let found: string | null = null, best = -Infinity;
      for (const { id } of items) {
        const top = document.getElementById(id)?.getBoundingClientRect().top;
        if (top !== undefined && top <= line() && top > best) { best = top; found = id; }
      }
      setCurrent(found);
    };
    const resized = () => { centre(nav.current); queue(); };
    const queue = () => { frame ||= requestAnimationFrame(read); };
    queue();
    // Sections grow and shrink without a scroll: readings arrive, parts are folded.
    const grown = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(queue);
    grown?.observe(document.body);
    window.addEventListener("scroll", queue, { passive: true });
    window.addEventListener("resize", resized);
    return () => { cancelAnimationFrame(frame); grown?.disconnect(); window.removeEventListener("scroll", queue); window.removeEventListener("resize", resized); };
  }, [compact, items]);
  const shown = compact ? current : null;
  useEffect(() => centre(nav.current), [shown]);
  return <nav ref={nav} className="cc-section-nav lns-nav" aria-label={label} data-testid="live-sections">
    {items.map(({ id, text }) => <a key={id} href={`#${id}`} aria-current={shown === id ? "true" : undefined}>{text}</a>)}
  </nav>;
}
