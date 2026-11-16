import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { OverviewView } from "@/components/overview/overview-view";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata() {
  const t = getDictionary(await getLocale()).soc;
  return {title: `${t.title} · AğNöbet`, description: t.lead};
}

export default async function OverviewPage() {
  const locale = await getLocale(); const t = getDictionary(locale);
  return <ProtectedFrame path="/overview"><PageHeading eyebrowIndex="SOC.01" eyebrow={t.soc.eyebrow} title={t.soc.title} lead={t.soc.lead} />
    <div className="mt-6"><OverviewView labels={t} locale={locale} /></div></ProtectedFrame>;
}
