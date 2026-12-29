import type { Metadata } from "next";
import Link from "next/link";

import { EntryFrame, StatePage } from "@/components/shell/entry-frame";
import { entryStates } from "@/i18n/entry-states";
import { getDictionary, getLocale } from "@/i18n/server";
import { DEFAULT_AFTER_LOGIN } from "@/lib/safe-redirect";

export async function generateMetadata(): Promise<Metadata> {
  return { title: `${entryStates[await getLocale()].notFound.title} — AğNöbet` };
}

/** 404 for every unknown address and for screens that this build does not have. It says nothing about the session. */
export default async function NotFound() {
  const locale = await getLocale();
  const { language, nav } = getDictionary(locale), t = entryStates[locale];
  return <EntryFrame locale={locale} language={language} home={t.home} skip={nav.skipToContent}>
    <StatePage testId="not-found" title={t.notFound.title} code="404" actions={<>
      <Link className="auth-button" href={DEFAULT_AFTER_LOGIN}>{t.center}</Link>
      <Link className="auth-button" data-kind="quiet" href="/">{t.home}</Link></>}>
      <p>{t.notFound.body}</p>
    </StatePage>
  </EntryFrame>;
}
