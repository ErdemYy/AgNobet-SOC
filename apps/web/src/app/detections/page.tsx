import type { Metadata } from "next";

import { DetectionsView } from "@/components/detections/detections-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";
import { isUuid } from "@/lib/incidents";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).detections;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function DetectionsPage({searchParams}: {searchParams: Promise<{signal?: string; event?: string; origin?: string}>}) {
  const locale = await getLocale();
  const t = getDictionary(locale).detections;
  const params = await searchParams;
  const initialSignal = isUuid(params.signal) ? params.signal : null;
  const event = isUuid(params.event) ? params.event : null;
  const origin = params.origin === "lab_simulation" || params.origin === "derived" ? params.origin : "";
  const query = new URLSearchParams();
  if (initialSignal) query.set("signal", initialSignal);
  if (event) query.set("event", event);
  if (origin) query.set("origin", origin);
  const path = query.size ? `/detections?${query}` : "/detections";
  return (
    <ProtectedFrame path={path}>
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <DetectionsView key={path} labels={t} locale={locale} initialSignal={initialSignal} initialEvent={event} initialOrigin={origin} />
      </div>
    </ProtectedFrame>
  );
}
