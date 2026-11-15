"use client";

import { useCallback, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { getProviders } from "@/lib/intelligence";

import { Notice } from "../ui/primitives";
import { IndicatorsPanel } from "./indicators-panel";
import { MatchesPanel } from "./matches-panel";
import { OverviewPanel } from "./overview-panel";
import { ProvidersPanel } from "./providers-panel";
import { useLoad, type IntelLabels } from "./shared";
import { VulnsPanel } from "./vulns-panel";

export const TABS = ["overview", "providers", "indicators", "matches", "vulnerabilities"] as const;
export type TabId = (typeof TABS)[number];

const isTab = (v: string): v is TabId => (TABS as readonly string[]).includes(v);

const subscribeHash = (notify: () => void) => {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
};
const readHash = () => window.location.hash.slice(1);

/** Keeps the selected section in the URL hash so detail pages can link back to it. */
function writeHash(tab: TabId) {
  try {
    window.history.replaceState(null, "", `#${tab}`);
  } catch {
    // history can be unavailable (sandboxed frames); the tab still works.
  }
}

export function IntelligenceView({ labels }: { labels: IntelLabels }) {
  const { request } = useSession();
  // The hash is only readable on the client (the server snapshot is empty); an explicit choice wins over it.
  const hash = useSyncExternalStore(subscribeHash, readHash, () => "");
  const [chosen, setChosen] = useState<TabId | null>(null);
  const tab: TabId = chosen ?? (isTab(hash) ? hash : "overview");
  const [reloadProviders, setReloadProviders] = useState(0);
  const refs = useRef<Partial<Record<TabId, HTMLButtonElement | null>>>({});

  // Providers feed the overview (lab note, names), the explorers' provider filters and the providers tab.
  const providers = useLoad((s) => getProviders(request, s), [request, reloadProviders]);

  const select = useCallback((next: TabId, focus = false) => {
    setChosen(next);
    writeHash(next);
    if (focus) refs.current[next]?.focus();
  }, []);

  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    const i = TABS.indexOf(tab);
    let next: TabId | null = null;
    if (e.key === "ArrowRight") next = TABS[(i + 1) % TABS.length]!;
    else if (e.key === "ArrowLeft") next = TABS[(i - 1 + TABS.length) % TABS.length]!;
    else if (e.key === "Home") next = TABS[0]!;
    else if (e.key === "End") next = TABS[TABS.length - 1]!;
    if (next === null) return;
    e.preventDefault();
    select(next, true);
  }

  return (
    <div className="space-y-8" data-testid="intel-root" data-tab={tab}>
      <Notice tone="info" testId="intel-not-proof" live={false}>
        {labels.notProof}
      </Notice>

      <div className="flex flex-wrap gap-2" role="tablist" aria-label={labels.tabs.label} onKeyDown={onKeyDown} data-testid="intel-tabs">
        {TABS.map((id) => {
          const selected = tab === id;
          return (
            <button
              key={id}
              ref={(el) => {
                refs.current[id] = el;
              }}
              type="button"
              role="tab"
              id={`intel-tab-${id}`}
              aria-selected={selected}
              aria-controls={`intel-panel-${id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(id)}
              data-testid={`intel-tab-${id}`}
              className={`rounded-full border px-4 py-2 font-mono text-xs tracking-wide uppercase transition-colors motion-reduce:transition-none ${
                selected ? "border-primary bg-primary/10 text-fg" : "border-line-strong text-muted hover:border-fg hover:text-fg"
              }`}
            >
              {labels.tabs[id]}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" id={`intel-panel-${tab}`} aria-labelledby={`intel-tab-${tab}`} tabIndex={0} data-testid="intel-panel" data-panel={tab} className="min-w-0 rounded-md focus-visible:outline-offset-4">
        {tab === "overview" && <OverviewPanel labels={labels} providers={providers} onShowMatches={() => select("matches", true)} />}
        {tab === "providers" && <ProvidersPanel labels={labels} providers={providers} onReload={() => setReloadProviders((n) => n + 1)} />}
        {tab === "indicators" && <IndicatorsPanel labels={labels} providers={providers} />}
        {tab === "matches" && <MatchesPanel labels={labels} providers={providers} />}
        {tab === "vulnerabilities" && <VulnsPanel labels={labels} />}
      </div>
    </div>
  );
}
