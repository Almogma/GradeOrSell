export const locales = ["en", "he"] as const;
export type Locale = (typeof locales)[number];

export const themes = ["system", "light", "dark"] as const;
export type Theme = (typeof themes)[number];

export const LOCALE_COOKIE = "gos_locale";
export const THEME_COOKIE = "gos_theme";

export function direction(locale: Locale): "ltr" | "rtl" {
  return locale === "he" ? "rtl" : "ltr";
}

/** The saved choice, else the browser's first supported language, else English. */
export function chooseLocale(saved: string | undefined, acceptLanguage: string | null): Locale {
  const isLocale = (value: string | undefined): value is Locale =>
    locales.some((locale) => locale === value);
  if (isLocale(saved)) return saved;
  const preferred = (acceptLanguage ?? "")
    .split(",")
    .map((entry) => entry.split(";")[0]?.trim().split("-")[0]?.toLowerCase())
    // Browsers and Java still send the old code for Hebrew.
    .map((code) => (code === "iw" ? "he" : code));
  return preferred.find(isLocale) ?? "en";
}
