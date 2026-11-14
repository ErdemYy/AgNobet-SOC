export const LOCALES = ["tr", "en"] as const;
export type Locale = (typeof LOCALES)[number];

/** Turkish is the product default. */
export const DEFAULT_LOCALE: Locale = "tr";
export const LOCALE_COOKIE = "agnobet-locale";

export function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && (LOCALES as readonly string[]).includes(value);
}
