import { cookies } from "next/headers";

import { clockWords } from "@/lib/clock-zone";

import { DEFAULT_LOCALE, isLocale, LOCALE_COOKIE, type Locale } from "./config";
import { profileDictionary } from "./demo-profile";
import { en } from "./dictionaries/en";
import { tr, type Dictionary } from "./dictionaries/tr";

const dictionaries: Record<Locale, Dictionary> = { tr, en };

export async function getLocale(): Promise<Locale> {
  const value = (await cookies()).get(LOCALE_COOKIE)?.value;
  return isLocale(value) ? value : DEFAULT_LOCALE;
}

const shown: Partial<Record<Locale, Dictionary>> = {};
export function getDictionary(locale: Locale): Dictionary {
  return shown[locale] ??= clockWords(profileDictionary(dictionaries[locale], locale));
}
