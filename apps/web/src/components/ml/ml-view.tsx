"use client";

import { useCallback, useRef, useState, useSyncExternalStore, type KeyboardEvent, type ReactNode } from "react";

import { useSession } from "@/components/auth/session-provider";
import { listModels } from "@/lib/ml";

import { isDemoProfile } from "@/lib/data-profile";
import { useTabletDevice } from "@/lib/tablet-device";
import { ResearchPanel } from "../live-network/runtime-panels";
import { Notice } from "../ui/primitives";
import { AnomaliesPanel } from "./anomalies-panel";
import { DriftPanel } from "./drift-panel";
import { InferencesPanel } from "./inferences-panel";
import { ModelDecision } from "./model-decision";
import { ModelsPanel } from "./models-panel";
import { OverviewPanel } from "./overview-panel";
import { useLoad, type MlLabels } from "./shared";
import { analysisTexts } from "@/i18n/ai-analysis";
import { aiNow } from "@/i18n/ai-now";
import { lessonTexts } from "@/i18n/lesson";
import type { Locale } from "@/i18n/config";
import { Fold } from "../ui/fold";
import { Tabs } from "../ui/tabs";
import { AiNow, DeviationTrial } from "./ai-now";
import { Lesson } from "./lesson";
import { LiveLine } from "./live-line";
import { AtOnce, Replay } from "./replay";
import { ResearchBand, ResearchCard, researchOpen } from "./research-permit";
import { ShadowPanel, ShadowView, useShadow, type ShadowSource } from "./shadow-panel";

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

  const records = (
    <div className="space-y-4" data-testid="ml-root" data-tab={tab}>
      <Notice tone="warning" testId="ml-research-banner" live={false}>
        {labels.researchBanner}
      </Notice>

      {!windows && !isDemoProfile() && <ShadowPanel locale={locale} />}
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
  return windows && !isDemoProfile() ? <WindowsAi locale={locale} records={records} first={isTab(hash) || initialModel ? "records" : undefined} /> : records;
}

/** Which traffic a result belongs to, in the same place on both views. */
const Origin = ({ of, locale }: { of: "live" | "recorded"; locale: Locale }) => {
  const [what, note] = analysisTexts[locale].source[of];
  return <p className="ai-origin" data-testid="ai-origin" data-origin={of}><b>{what}</b> {note}</p>;
};

function LiveAnalysis({ source, locale }: { source: ShadowSource; locale: Locale }) {
  const a = analysisTexts[locale], line = source.data?.run?.series?.some(l => l.points.length > 0) ?? false;
  return <><Origin of="live" locale={locale} />
    <ResearchBand source={source} locale={locale} />
    {line && <LiveLine data={source.data!} locale={locale} />}
    <AiNow source={source} locale={locale} quiet={line || researchOpen(source)} />
    {!line && source.data && <p className="ak-note ai-noline" data-testid="ai-no-line">{a.noLine} {a.noLineNote} <a className="cc-link" href="#recorded" onClick={() => window.dispatchEvent(new Event("hashchange")) /* also when the address already ends with it */}>{a.tryIt}</a></p>}
    <ResearchCard source={source} locale={locale} />
    <Fold title={a.settings} testId="ai-settings" open={!line}><ShadowView locale={locale} source={source} /></Fold></>;
}

function RecordedAnalysis({ locale }: { locale: Locale }) {
  return <><Origin of="recorded" locale={locale} /><Replay locale={locale} /><AtOnce locale={locale} /></>;
}

/** Three things never mixed: the lesson demonstration of the live traffic, the analysis of a recording, and where the validation
 * stands. The first is only for an administrator at the computer; for everybody else the page begins with the last of them. */
export function WindowsAi({ locale, records, first }: { locale: string; records: ReactNode; first: string | undefined }) {
  const t = aiNow[locale === "en" ? "en" : "tr"].tabs, shadow = useShadow();
  const lang = locale === "en" ? "en" : "tr", a = analysisTexts[lang];
  const { isAdmin } = useSession(), tablet = useTabletDevice(), lesson = isAdmin && !tablet;
  const begin = lesson && !shadow.data?.enabled && !researchOpen(shadow) ? "lesson" : "shadow";   // what is switched on is seen first
  return <div className="ak-ai">
    <Tabs label={t.label} testId="ai-tabs" first={first ?? begin} tabs={[
      ...(lesson ? [{ id: "lesson", label: lessonTexts[lang].tab, content: <Lesson locale={lang} /> }] : []),
      { id: "recorded", label: a.tabs.recorded, content: <RecordedAnalysis locale={lang} /> },
      { id: "shadow", label: a.tabs.live, content: <LiveAnalysis source={shadow} locale={lang} /> },
      { id: "tried", label: t.tried, content: <><DeviationTrial locale={locale} /><ModelDecision locale={locale} /></> },
      { id: "research", label: t.research, content: <ResearchPanel locale={locale} /> },
      { id: "records", label: t.records, content: records }]} /></div>;
}
