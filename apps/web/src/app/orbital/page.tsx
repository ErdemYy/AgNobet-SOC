import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { OrbitalView } from "@/components/orbital/orbital-view";
import { getDictionary, getLocale } from "@/i18n/server";
import { readOrbitalFilters } from "@/lib/orbital";

export async function generateMetadata() {
  const t=getDictionary(await getLocale()).orbital;
  return {title:`${t.title} · AğNöbet`,description:t.lead};
}
export default async function OrbitalPage({searchParams}:{searchParams:Promise<Record<string,string|string[]|undefined>>}) {
  const locale=await getLocale(),t=getDictionary(locale),params=await searchParams;
  const filters=readOrbitalFilters(params);
  return <ProtectedFrame path="/orbital"><PageHeading eyebrowIndex="V.01" eyebrow={t.orbital.eyebrow} title={t.orbital.title} lead={t.orbital.lead}/><div className="mt-6"><OrbitalView key={JSON.stringify(filters)} labels={t} locale={locale} initial={filters}/></div></ProtectedFrame>;
}
