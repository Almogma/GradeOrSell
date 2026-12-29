export const locales = ["en", "he"] as const;
export type Locale = (typeof locales)[number];

export const themes = ["system", "light", "dark"] as const;
export type Theme = (typeof themes)[number];

/** The sidebar with names, or only with icons. */
export type Sidebar = "open" | "narrow";

export const LOCALE_COOKIE = "gos_locale";
export const THEME_COOKIE = "gos_theme";
export const SIDEBAR_COOKIE = "gos_sidebar";

export function direction(locale: Locale): "ltr" | "rtl" {
  return locale === "he" ? "rtl" : "ltr";
}

/**
 * The saved choice, else English. The language of the browser is not followed: the application
 * is written in English, and another language is a choice in the settings.
 */
export function chooseLocale(saved: string | undefined): Locale {
  return locales.find((locale) => locale === saved) ?? "en";
}
