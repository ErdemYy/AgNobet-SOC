import type { Metadata } from "next";

import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { SensorsView } from "@/components/sensors/sensors-view";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).sensors;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function SensorsPage() {
  const t = getDictionary(await getLocale()).sensors;
  return (
    <ProtectedFrame path="/sensors">
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <SensorsView labels={t} />
      </div>
    </ProtectedFrame>
  );
}
