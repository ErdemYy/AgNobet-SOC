import type { Metadata } from "next";

import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { TelemetryView } from "@/components/telemetry/telemetry-view";
import { getDictionary, getLocale } from "@/i18n/server";
import { isUuid } from "@/lib/incidents";
import { eventFiltersFromQuery, eventViewQuery } from "@/lib/telemetry";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).telemetry;
  return { title: t.metaTitle, description: t.metaDescription };
}

export default async function TelemetryPage({ searchParams }: {searchParams: Promise<Record<string, string | string[] | undefined>>}) {
  const locale = await getLocale();
  const t = getDictionary(locale);
  const params = await searchParams;
  const initialEvent = isUuid(params.event) ? params.event : null;
  const initialFilters = eventFiltersFromQuery({get: key => typeof params[key] === "string" ? params[key] : null});
  const query = eventViewQuery(initialFilters, initialEvent);

  return (
    <ProtectedFrame path={`/telemetry${query}`}>
      <PageHeading eyebrowIndex="T.01" eyebrow={t.telemetry.eyebrow} title={t.telemetry.title} lead={t.telemetry.lead} />
      <div className="mt-10">
        <TelemetryView key={query} labels={t.telemetry} locale={locale} initialFilters={initialFilters} initialEvent={initialEvent} />
      </div>
    </ProtectedFrame>
  );
}
