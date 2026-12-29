"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

export interface Tab { id: string; label: string; aside?: ReactNode; content: ReactNode }

/** One view of several at a time (WAI-ARIA tabs: arrow keys, Home and End move and select). A link to `#id` opens that view. */
export function Tabs({ label, tabs, testId, first }: { label: string; tabs: Tab[]; testId?: string; first?: string | undefined }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const id = useId();
  const row = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const follow = () => { if (window.location.hash.length > 1) setChosen(old => (tabs.some(t => `#${t.id}` === window.location.hash) ? window.location.hash.slice(1) : old)); };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the ids of one row of tabs do not change
  }, []);
  const current = tabs.find(t => t.id === (chosen ?? first)) ?? tabs[0];
  if (!current) return null;
  function key(e: KeyboardEvent) {
    const i = tabs.findIndex(t => t.id === current!.id);
    const next = e.key === "ArrowRight" ? (i + 1) % tabs.length : e.key === "ArrowLeft" ? (i - 1 + tabs.length) % tabs.length
      : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : -1;
    if (next < 0) return;
    e.preventDefault();
    setChosen(tabs[next]!.id);
    row.current?.querySelectorAll<HTMLElement>("[role=tab]")[next]?.focus();
  }
  return <div className="ak-tabs" data-testid={testId}>
    <div ref={row} role="tablist" aria-label={label} onKeyDown={key}>{tabs.map(t => <button key={t.id} type="button" role="tab" id={`${id}-${t.id}`}
      aria-selected={t.id === current.id} aria-controls={`${id}-panel`} tabIndex={t.id === current.id ? 0 : -1} data-testid={`tab-${t.id}`}
      onClick={() => setChosen(t.id)}>{t.label}{t.aside !== undefined && <small>{t.aside}</small>}</button>)}</div>
    <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${current.id}`} tabIndex={0} key={current.id}>{current.content}</div>
  </div>;
}
