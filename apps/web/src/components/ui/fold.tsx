"use client";

import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";

const NARROW = "(max-width: 767px)", COMPACT = "(max-width: 1023px)";
const canMatch = () => typeof window !== "undefined" && typeof window.matchMedia === "function";
const watch = (media: string) => (notify: () => void) => {
  if (!canMatch()) return () => {};
  const query = window.matchMedia(media);
  query.addEventListener("change", notify);
  return () => query.removeEventListener("change", notify);
};
const watchNarrow = watch(NARROW), watchCompact = watch(COMPACT);
/** True on a phone-sized window; false on the server and before the first paint. */
export const useNarrow = () => useSyncExternalStore(watchNarrow, () => canMatch() && window.matchMedia(NARROW).matches, () => false);
/** The same for phones and tablets, where the session bar is shown. */
export const useCompact = () => useSyncExternalStore(watchCompact, () => canMatch() && window.matchMedia(COMPACT).matches, () => false);

/**
 * A section whose secondary content can be folded away. What the user chooses wins; until then `open` decides. A link to
 * `#anchor` opens it. `aside` stays readable while it is closed: put a count of problems there, never only inside.
 */
export function Fold({ title, aside, open = false, anchor, testId, className = "", plain = false, children }: {
  title: ReactNode; aside?: ReactNode; open?: boolean; anchor?: string; testId?: string; className?: string; plain?: boolean; children: ReactNode;
}) {
  const [choice, setChoice] = useState<boolean | null>(null);
  useEffect(() => {
    if (!anchor) return;
    const follow = () => { if (window.location.hash === `#${anchor}`) setChoice(true); };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, [anchor]);
  if (plain) return <>{children}</>;   // nothing to fold here at this size
  const shown = choice ?? open;
  return <details className={`fold ${className}`} open={shown} data-testid={testId}
    onToggle={(e) => { if (e.target === e.currentTarget && e.currentTarget.open !== shown) setChoice(e.currentTarget.open); }}>
    <summary><span className="fold-title">{title}</span>{aside && <span className="fold-aside">{aside}</span>}</summary>
    <div className="fold-body">{children}</div>
  </details>;
}
