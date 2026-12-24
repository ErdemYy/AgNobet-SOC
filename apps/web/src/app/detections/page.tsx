import type { Metadata } from "next";

import { DetectionsView } from "@/components/detections/detections-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";
import { SEVERITIES, SIGNAL_ORIGINS, sinceParam, type Severity, type SignalOrigin } from "@/lib/detections";
import { isUuid } from "@/lib/incidents";

const WINDOWS = process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).detections;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function DetectionsPage({searchParams}: {searchParams: Promise<{signal?: string; event?: string; origin?: string; severity?: string; since?: string}>}) {
  const locale = await getLocale();
  const t = getDictionary(locale).detections;
  const params = await searchParams;
  const initialSignal = isUuid(params.signal) ? params.signal : null;
  const event = isUuid(params.event) ? params.event : null;
  const origin = (SIGNAL_ORIGINS as readonly string[]).includes(params.origin ?? "") ? params.origin as SignalOrigin : "";
  // Command Center deep links: a severity and a range start (`datetime-local`, UTC). Anything else is ignored.
  const severity = (SEVERITIES as readonly string[]).includes(params.severity ?? "") ? params.severity as Severity : "";
  const since = sinceParam(params.since);
  const query = new URLSearchParams();
  if (initialSignal) query.set("signal", initialSignal);
  if (event) query.set("event", event);
  if (origin) query.set("origin", origin);
  if (severity) query.set("severity", severity);
  if (since) query.set("since", since);
  const path = query.size ? `/detections?${query}` : "/detections";
  return (
    <ProtectedFrame path={path}>
      <PageHeading title={t.title} lead={WINDOWS ? t.leadWindows : t.lead} />
      <div className="mt-10">
        <DetectionsView key={path} labels={t} locale={locale} initialSignal={initialSignal} initialEvent={event} initialOrigin={origin}
          initialSeverity={severity} initialSince={since}
          windows={WINDOWS} />
      </div>
    </ProtectedFrame>
  );
}
