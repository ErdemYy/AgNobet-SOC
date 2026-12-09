import { notFound } from "next/navigation";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { LiveAlerts } from "@/components/windows-live/live-alerts";
import { LiveNetwork } from "@/components/windows-live/live-network";
import { MeasurementPanel } from "@/components/windows-live/measurement-panel";
import { windowsLiveLabels } from "@/i18n/windows-live";
import { getLocale } from "@/i18n/server";

export default async function LivePage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const { local, live } = windowsLiveLabels[locale];
  return <ProtectedFrame path="/live">
    <PageHeading eyebrowIndex="T.02" eyebrow={local} title={live.title} lead={live.lead} />
    <LiveNetwork locale={locale} />
    <LiveAlerts locale={locale} />
    <MeasurementPanel locale={locale} />
  </ProtectedFrame>;
}
