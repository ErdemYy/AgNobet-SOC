"use client";

/* eslint-disable @next/next/no-html-link-for-pages -- plain links on purpose: a full page load drops the state that failed */

import { entryStates } from "@/i18n/entry-states";
import { isLocale, type Locale } from "@/i18n/config";
import { DEFAULT_AFTER_LOGIN } from "@/lib/safe-redirect";
import { StatePage } from "./entry-frame";
import { Logo } from "./logo";

/** Only the digest that the server also logs is shown: never the message, which may hold data. */
const digestOf = (error: unknown) => {
  const digest = typeof error === "object" && error !== null && "digest" in error ? (error as { digest: unknown }).digest : null;
  return typeof digest === "string" && /^[\w-]{1,40}$/.test(digest) ? digest : null;
};

export function ErrorScreen({ error, retry, locale }: { error: unknown; retry: () => void; locale?: Locale }) {
  // The error replaces the page in the browser, where the document already carries the language.
  const lang = locale ?? (typeof document === "undefined" ? undefined : document.documentElement.lang);
  const t = entryStates[isLocale(lang) ? lang : "tr"], digest = digestOf(error);
  return <div className="cc-app auth-screen">
    <header className="auth-bar"><a href="/" aria-label={`AğNöbet · ${t.home}`}><Logo /></a></header>
    <main id="icerik" className="auth-main" role="alert">
      <StatePage testId="error-screen" tone="danger" title={t.error.title} {...(digest ? { code: `${t.error.code}: ${digest}` } : {})} actions={<>
        <button type="button" className="auth-button" onClick={() => retry()}>{t.retry}</button>
        <a className="auth-button" data-kind="quiet" href={DEFAULT_AFTER_LOGIN}>{t.center}</a></>}>
        <p>{t.error.body}</p><p>{t.error.note}</p>
      </StatePage>
    </main>
  </div>;
}
