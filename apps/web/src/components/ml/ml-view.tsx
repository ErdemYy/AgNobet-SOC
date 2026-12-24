"use client";

import { useCallback, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";

import { useSession } from "@/components/auth/session-provider";
import { listModels } from "@/lib/ml";

import { isDemoProfile } from "@/lib/data-profile";
import { ResearchPanel } from "../live-network/runtime-panels";
import { Notice } from "../ui/primitives";
import { AnomaliesPanel } from "./anomalies-panel";
import { DriftPanel } from "./drift-panel";
import { InferencesPanel } from "./inferences-panel";
import { ModelDecision } from "./model-decision";
import { ModelsPanel } from "./models-panel";
import { OverviewPanel } from "./overview-panel";
import { useLoad, type MlLabels } from "./shared";
import { ShadowPanel } from "./shadow-panel";

export const TABS = ["overview", "models", "inferences", "anomalies", "drift"] as const;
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

export function MlView({ labels, locale, initialModel = "" }: { labels: MlLabels; locale: string; initialModel?: string }) {
  const windows = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";
  const { request } = useSession();
  // The hash is only readable on the client (the server snapshot is empty); an explicit choice wins over it.
  const hash = useSyncExternalStore(subscribeHash, readHash, () => "");
  const [chosen, setChosen] = useState<TabId | null>(null);
  const tab: TabId = chosen ?? (isTab(hash) ? hash : initialModel ? "inferences" : "overview");
  const [reloadModels, setReloadModels] = useState(0);
  const refs = useRef<Partial<Record<TabId, HTMLButtonElement | null>>>({});

  // The registry feeds the models tab and the inference model filter.
  const models = useLoad((s) => listModels(request, s), [request, reloadModels]);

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
    <div className="space-y-4" data-testid="ml-root" data-tab={tab}>
      <Notice tone="warning" testId="ml-research-banner" live={false}>
        {labels.researchBanner}
      </Notice>

      {!isDemoProfile() && <ShadowPanel locale={locale} />}
      {windows && !isDemoProfile() && <ModelDecision locale={locale} />}
      {windows && !isDemoProfile() && <ResearchPanel locale={locale} />}
      <div className="flex flex-wrap gap-2" role="tablist" aria-label={labels.tabs.label} onKeyDown={onKeyDown} data-testid="ml-tabs">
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
              id={`ml-tab-${id}`}
              aria-selected={selected}
              aria-controls={`ml-panel-${id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(id)}
              data-testid={`ml-tab-${id}`}
              className={`rounded-full border px-4 py-2 font-mono text-xs tracking-wide uppercase transition-colors motion-reduce:transition-none ${
                selected ? "border-primary bg-primary/10 text-fg" : "border-line-strong text-muted hover:border-fg hover:text-fg"
              }`}
            >
              {labels.tabs[id]}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" id={`ml-panel-${tab}`} aria-labelledby={`ml-tab-${tab}`} tabIndex={0} data-testid="ml-panel" data-panel={tab} className="min-w-0 rounded-md focus-visible:outline-offset-4">
        {tab === "overview" && <OverviewPanel labels={labels} locale={locale} models={models.status === "ready" ? models.data : undefined} onShowModels={() => select("models", true)} />}
        {tab === "models" && <ModelsPanel labels={labels} models={models} onReload={() => setReloadModels((n) => n + 1)} />}
        {windows && !["overview","models"].includes(tab) && <Notice tone="info">{locale === "tr" ? "Windows profilinde desteklenmiyor" : "Unsupported in the Windows profile"}</Notice>}
        {!windows && tab === "inferences" && <InferencesPanel labels={labels} models={models} initialModel={initialModel} />}
        {!windows && tab === "anomalies" && <AnomaliesPanel labels={labels} />}
        {!windows && tab === "drift" && <DriftPanel labels={labels} />}
      </div>
    </div>
  );
}
