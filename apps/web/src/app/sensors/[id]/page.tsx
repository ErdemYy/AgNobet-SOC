import type { Metadata } from "next";

import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { SensorDetail } from "@/components/sensors/sensor-detail";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).sensors;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function SensorDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const t = getDictionary(await getLocale()).sensors;
  return (
    <ProtectedFrame path={`/sensors/${encodeURIComponent(id)}`}>
      <PageHeading eyebrowIndex={t.eyebrow} eyebrow={t.eyebrowLabel} title={t.title} lead={t.lead} />
      <div className="mt-10">
        <SensorDetail id={id} labels={t} />
      </div>
    </ProtectedFrame>
  );
}
