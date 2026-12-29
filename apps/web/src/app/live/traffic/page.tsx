import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LiveNetworkStudio } from "@/components/live-network/live-network-studio";
import { SessionBar } from "@/components/live-network/session-bar";
import { CaptureSpoolPanel } from "@/components/sensors/capture-spool-panel";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { Fold } from "@/components/ui/fold";
import { AlertNotifier } from "@/components/windows-live/live-alerts";
import { LiveNetwork } from "@/components/windows-live/live-network";
import { MeasurementPanel } from "@/components/windows-live/measurement-panel";
import { akisLabels } from "@/i18n/akis";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${akisLabels[await getLocale()].traffic.title} — AğNöbet` };
}

export default async function TrafficPage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const t = akisLabels[locale].traffic, sensors = getDictionary(locale).sensors;
  return <ProtectedFrame path="/live/traffic">
    <PageHeading title={t.title} lead={t.lead} />
    <LiveNetworkStudio locale={locale} />
    <Fold title={t.research} testId="research-details" className="ak-block">
      <LiveNetwork locale={locale} research />
      <CaptureSpoolPanel labels={sensors} never={sensors.never} locale={locale} />
      <MeasurementPanel locale={locale} />
    </Fold>
    <SessionBar locale={locale} />
    <AlertNotifier locale={locale} />
  </ProtectedFrame>;
}
