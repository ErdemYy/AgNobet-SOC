import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { SessionBar } from "@/components/live-network/session-bar";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { LiveAlerts } from "@/components/windows-live/live-alerts";
import { akisLabels } from "@/i18n/akis";
import { getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${akisLabels[await getLocale()].threats.title} — AğNöbet` };
}

export default async function ThreatsPage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const t = akisLabels[locale].threats;
  return <ProtectedFrame path="/threats"><PageHeading title={t.title} lead={t.lead} /><LiveAlerts locale={locale} /><SessionBar locale={locale} /></ProtectedFrame>;
}
