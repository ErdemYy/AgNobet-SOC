"use client";

import "./fonts.css";
import "./globals.css";

import { useState } from "react";

import { ErrorScreen } from "@/components/shell/error-screen";
import { isLocale, type Locale } from "@/i18n/config";

/** The language cookie is not readable by scripts; the document that failed still carries the language. */
const documentLocale = (): Locale => {
  const lang = typeof document === "undefined" ? null : document.documentElement.lang;
  return isLocale(lang) ? lang : "tr";
};

/** Replaces the root layout itself. */
export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  const [locale] = useState<Locale>(documentLocale);
  return <html lang={locale}><body><title>AğNöbet</title><ErrorScreen error={error} retry={retry} locale={locale} /></body></html>;
}
