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
  const locale = await getLocale(), t = tabletLabels[locale];
  return (
    <ProtectedFrame path="/admin/tablet" role="admin">
      <PageHeading title={t.title} lead={t.lead} />
      <div className="mt-10">
        <TabletView locale={locale} />
      </div>
    </ProtectedFrame>
  );
}
