import type { Metadata } from "next";
import Link from "next/link";

import { IntelligenceView } from "@/components/intelligence/intelligence-view";
import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = getDictionary(await getLocale()).intelligence;
  return { title: `${t.metaTitle} — AğNöbet`, description: t.metaDescription };
}

export default async function IntelligencePage() {
  const locale = await getLocale();
  const t = getDictionary(locale).intelligence;
  return (
    <ProtectedFrame path="/intelligence">
      <PageHeading title={t.title} lead={t.lead} />
      <div className="mt-10">
        {process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1"
          ? <div className="cc-banner" data-testid="intel-unsupported"><div>
              <strong>{locale === "tr" ? "Bu bölüm Windows sürümünde yok" : "This section is not in the Windows edition"}</strong>
              <p>{locale === "tr" ? "Tehdit göstergeleri sunucu kurulumundaki veritabanını kullanır. Canlı izleme ve alarmlar bundan etkilenmez."
                : "Threat indicators use the database of the server installation. Live monitoring and alerts are not affected."}</p>
              <Link href="/detections" className="cc-link touch-target">{locale === "tr" ? "Tehdit merkezini aç" : "Open the threat center"}</Link>
            </div></div>
          : <IntelligenceView labels={t} />}
      </div>
    </ProtectedFrame>
  );
}
