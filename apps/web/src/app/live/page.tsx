import { notFound } from "next/navigation";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { AttackLab } from "@/components/live-network/attack-lab";
import { LiveNetworkStudio } from "@/components/live-network/live-network-studio";
import { LiveAlerts } from "@/components/windows-live/live-alerts";
import { LiveNetwork } from "@/components/windows-live/live-network";
import { MeasurementPanel } from "@/components/windows-live/measurement-panel";
import { liveNetworkLabels } from "@/i18n/live-network";
import { windowsLiveLabels } from "@/i18n/windows-live";
import { getDictionary, getLocale } from "@/i18n/server";
import { CaptureSpoolPanel } from "@/components/sensors/capture-spool-panel";

export default async function LivePage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const { local } = windowsLiveLabels[locale];
  const t = liveNetworkLabels[locale];
  return <ProtectedFrame path="/live">
    <PageHeading eyebrowIndex="T.02" eyebrow={local} title={t.studio} lead={t.lead} />
    <LiveNetworkStudio locale={locale} />
    <div className="mt-8 space-y-6">
      <AttackLab locale={locale} />
      <LiveAlerts locale={locale} />
      {/* Research and measurement tools stay available, folded away so the screen stays calm. */}
      <details className="soc-panel card-surface" data-testid="research-details">
        <summary className="cursor-pointer font-medium">{t.advanced}</summary>
        <div className="mt-4 space-y-6">
          <LiveNetwork locale={locale} research />
          <CaptureSpoolPanel labels={getDictionary(locale).sensors} never={getDictionary(locale).sensors.never} />
          <MeasurementPanel locale={locale} />
        </div>
      </details>
    </div>
  </ProtectedFrame>;
}
