import { PageHeading, ProtectedFrame } from "@/components/shell/page-frame";
import { OrbitalView } from "@/components/orbital/orbital-view";
import { getDictionary, getLocale } from "@/i18n/server";

export async function generateMetadata() {
  const t=getDictionary(await getLocale()).orbital;
  return {title:`${t.title} · AğNöbet`,description:t.lead};
}
export default async function OrbitalPage({searchParams}:{searchParams:Promise<{incident?:string}>}) {
  const locale=await getLocale(),t=getDictionary(locale),params=await searchParams;
  return <ProtectedFrame path="/orbital"><PageHeading eyebrowIndex="V.01" eyebrow={t.orbital.eyebrow} title={t.orbital.title} lead={t.orbital.lead}/><div className="mt-6"><OrbitalView labels={t} locale={locale} initialIncident={params.incident ?? ""}/></div></ProtectedFrame>;
}
