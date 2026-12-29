"use client";

import { Tabs } from "@/components/ui/tabs";
import { Fold } from "@/components/ui/fold";
import { ModelLab } from "@/components/windows-live/model-lab";
import type { Locale } from "@/i18n/config";
import { trialTexts } from "@/i18n/model-trials";
import { AiNow } from "./ai-now";
import { ModelTrial, TrialExperiment, useTrials } from "./model-trial";
import { useShadow } from "./shadow-panel";

/** Three separate things: the live path, a trial on a recording, and the details. The first two never mix. */
export function ModelTrials({ locale }: { locale: Locale }) {
  const t = trialTexts[locale], trials = useTrials(), shadow = useShadow();
  return <Tabs label={t.tabs.label} testId="model-trials" first="trial" tabs={[
    { id: "live", label: t.tabs.live, content: <AiNow source={shadow} locale={locale} /> },
    { id: "trial", label: t.tabs.trial, content: <ModelTrial source={trials} locale={locale} /> },
    { id: "technical", label: t.tabs.technical, content: <><TrialExperiment source={trials} locale={locale} />
      <Fold title={t.old} testId="old-models"><p className="ak-fine">{t.oldNote}</p><ModelLab locale={locale} /></Fold></> },
  ]} />;
}
