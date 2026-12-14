import type { Metadata } from "next";

import { TabletView } from "@/components/admin/tablet-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getLocale } from "@/i18n/server";
import { tabletLabels } from "@/i18n/tablet";

export async function generateMetadata(): Promise<Metadata> {
  const t = tabletLabels[await getLocale()];
  return { title: `${t.metaTitle} — AğNöbet`, description: t.lead };
}

export default async function TabletPage() {
  const t = tabletLabels[await getLocale()];
  return (
    <ProtectedFrame path="/admin/tablet" role="admin">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <TabletView labels={t} />
      </div>
    </ProtectedFrame>
  );
}
