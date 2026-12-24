import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { AttackLab } from "@/components/live-network/attack-lab";
import { SectionNav } from "@/components/live-network/section-nav";
import { SessionBar } from "@/components/live-network/session-bar";
import { LiveNetworkStudio } from "@/components/live-network/live-network-studio";
import { LiveAlerts } from "@/components/windows-live/live-alerts";
import { LiveNetwork } from "@/components/windows-live/live-network";
import { MeasurementPanel } from "@/components/windows-live/measurement-panel";
import { profileLiveLabels } from "@/i18n/demo-profile";
import { liveNetworkLabels } from "@/i18n/live-network";
import { getDictionary, getLocale } from "@/i18n/server";
import { CaptureSpoolPanel } from "@/components/sensors/capture-spool-panel";

export async function generateMetadata(): Promise<Metadata> {
  const locale = await getLocale();
  return { title: `${profileLiveLabels(liveNetworkLabels[locale], locale).studio} — AğNöbet` };
}

export default async function LivePage() {
  if (process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE !== "1") notFound();
  const locale = await getLocale();
  const t = profileLiveLabels(liveNetworkLabels[locale], locale);
  return <ProtectedFrame path="/live">
    <PageHeading title={t.studio} lead={t.lead} />
    <SectionNav label={t.nav.label} items={(["traffic", "quality", "capture", "detectors", "alerts", "lab"] as const).map((id) => ({ id, text: t.nav[id] }))} />
    <LiveNetworkStudio locale={locale} />
    <div className="mt-5 space-y-5">
      <LiveAlerts locale={locale} />
      <div id="lab"><AttackLab locale={locale} /></div>
      {/* Research and measurement tools stay available, folded away so the screen stays calm. */}
      <details className="soc-panel card-surface" data-testid="research-details">
        <summary className="cursor-pointer font-medium">{t.advanced}</summary>
        <div className="mt-4 space-y-6">
          <LiveNetwork locale={locale} research />
          <CaptureSpoolPanel labels={getDictionary(locale).sensors} never={getDictionary(locale).sensors.never} locale={locale} />
          <MeasurementPanel locale={locale} />
        </div>
      </details>
    </div>
    <SessionBar locale={locale} />
  </ProtectedFrame>;
}
