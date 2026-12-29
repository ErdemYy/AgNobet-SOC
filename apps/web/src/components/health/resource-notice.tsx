"use client";

import type { Locale } from "@/i18n/config";
import { resourceText } from "@/i18n/resources";
import { useResources } from "@/lib/resource-state";

import { Notice } from "../ui/primitives";

/** Says why the pages have become calmer, or why experimental analysis has ended. Nothing in the normal step. */
export function ResourceNotice({ locale }: { locale: Locale }) {
  const { state, reason } = useResources(), t = resourceText[locale];
  if (state === "normal") return null;
  const why = reason !== null && Object.hasOwn(t.reasons, reason) ? t.reasons[reason] : t.other;
  return <div className="mb-6" data-testid="resource-notice" data-state={state} data-reason={reason ?? undefined}>
    <Notice tone={state === "critical" ? "warning" : "info"}>{t[state]} {why}</Notice>
  </div>;
}
