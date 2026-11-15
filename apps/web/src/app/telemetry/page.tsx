import type { Metadata } from "next";

import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { TelemetryView } from "@/components/telemetry/telemetry-view";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).telemetry;
  return { title: t.metaTitle, description: t.metaDescription };
}

export default async function TelemetryPage() {
  const locale = await getLocale();
  const t = getDictionary(locale);

  return (
    <ProtectedFrame path="/telemetry">
      <PageHeading eyebrowIndex="T.01" eyebrow={t.telemetry.eyebrow} title={t.telemetry.title} lead={t.telemetry.lead} />
      <div className="mt-10">
        <TelemetryView labels={t.telemetry} locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
