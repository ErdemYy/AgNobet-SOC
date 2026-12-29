import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { MonitorView } from "@/components/akis/monitor-view";
import { ProtectedFrame } from "@/components/shell/page-frame";
import { AlertNotifier } from "@/components/windows-live/live-alerts";
import { akisLabels } from "@/i18n/akis";
import { getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${akisLabels[await getLocale()].monitor.title} — AğNöbet` };
}

export default async function LivePage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  return <ProtectedFrame path="/live" footer={false}><MonitorView locale={locale} /><AlertNotifier locale={locale} /></ProtectedFrame>;
}
