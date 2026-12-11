"use client";

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button, Chip } from "@/components/ui/primitives";
import type { DemoLabels } from "@/i18n/demo-studio";
import type { Catalog, Health } from "@/lib/demo-studio";
import type { Section } from "./demo-studio";

/** Each step names what it opens in the real UI; nothing here is a canned result. */
const ACTIONS: { scenario?: string; section?: Section; evidence?: string }[] = [
  { section: "health" }, { section: "health" }, { scenario: "08", section: "normal" }, { scenario: "01", section: "pcap" },
  { scenario: "03" }, { scenario: "09", evidence: "/incidents" }, { section: "soc", evidence: "/admin/audit" },
  { scenario: "10", section: "live" }, { section: "library" },
];
const LIVE_STEP = 7;

export function Presentation({ t, catalog, health, onExit, onOpenScenario, onOpenSection }: {
  t: DemoLabels; catalog: Catalog; health: Health | null; onExit: () => void;
  onOpenScenario: (id: string) => void; onOpenSection: (s: Section) => void;
}) {
  const steps = t.presentation.steps;
  const [index, setIndex] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const liveAccepted = health?.liveLab.startEnabled === true;
  const step = steps[index]!;
  const action = ACTIONS[index] ?? {};
  const scenario = action.scenario ? catalog.scenarios.find(s => s.id === action.scenario) : undefined;
  const skipped = index === LIVE_STEP && !liveAccepted;

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    root.current?.focus();
    return () => previous?.focus();
  }, []);
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") onExit();
      if (e.key === "ArrowRight" || e.key === "PageDown") setIndex(i => Math.min(i + 1, steps.length - 1));
      if (e.key === "ArrowLeft" || e.key === "PageUp") setIndex(i => Math.max(i - 1, 0));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onExit, steps.length]);

  const fullscreen = () => { if (document.fullscreenElement) void document.exitFullscreen?.(); else void root.current?.requestFullscreen?.(); };

  // Portalled to <body> so the shell header and sidebar (own stacking contexts) cannot sit above it.
  return createPortal(<div ref={root} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby="demo-step-title" data-testid="presentation"
    className="fixed inset-0 z-[80] flex flex-col bg-bg p-6 outline-none sm:p-12">
    <div className="flex items-center justify-between gap-3 font-mono text-xs text-muted">
      <span aria-live="polite" data-testid="presentation-progress">{t.presentation.step} {index + 1} / {steps.length}</span>
      <div className="flex gap-2"><Button onClick={fullscreen}>{t.presentation.fullscreen}</Button><Button onClick={onExit} data-testid="presentation-exit">{t.presentation.exit}</Button></div>
    </div>
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center gap-6 motion-safe:animate-[rise_.5s_var(--ease-out-expo)_both]" key={index}>
      <p className="font-mono text-xs tracking-[.2em] text-primary uppercase">{String(index + 1).padStart(2, "0")}</p>
      <h2 id="demo-step-title" className="font-display text-3xl sm:text-5xl">{step.title}</h2>
      <p className="text-lg leading-relaxed text-muted">{step.body}</p>
      {scenario && <p className="flex items-center gap-2 text-sm" data-testid="presentation-scenario">
        {t.scenarios[scenario.key as keyof typeof t.scenarios]?.title}
        <span data-status={scenario.status}><Chip tone={scenario.status === "ready" ? "success" : scenario.status === "limited" ? "warning" : "danger"}>{t.status[scenario.status]}</Chip></span>
      </p>}
      {skipped ? <p className="text-sm text-warning" data-testid="presentation-skipped">{t.presentation.skipped}</p>
        : <div className="flex flex-wrap gap-2">
          {action.scenario && <Button onClick={() => onOpenScenario(action.scenario!)} data-testid="presentation-open-scenario">{t.presentation.openScenario}</Button>}
          {action.section && <Button onClick={() => onOpenSection(action.section!)}>{action.section === "pcap" ? t.presentation.openResult : t.sections[action.section]}</Button>}
          {action.evidence && <a href={action.evidence} className="rounded-md border border-line-strong px-3 py-1.5 text-sm hover:border-primary">{t.presentation.openEvidence}</a>}
        </div>}
    </div>
    <div className="flex justify-between">
      <Button onClick={() => setIndex(i => Math.max(i - 1, 0))} disabled={index === 0} data-testid="presentation-prev">{t.presentation.previous}</Button>
      <Button variant="primary" onClick={() => setIndex(i => Math.min(i + 1, steps.length - 1))} disabled={index === steps.length - 1} data-testid="presentation-next">{t.presentation.next}</Button>
    </div>
  </div>, document.body);
}
