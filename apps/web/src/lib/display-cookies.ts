import { LOCALE_COOKIE, THEME_COOKIE, type Locale, type Theme } from "@/i18n/config";

/**
 * Language and theme are also kept in cookies, so the server can render the right
 * page at once, even before sign-in.
 */
export function rememberDisplay(display: { locale?: Locale; theme?: Theme }): void {
  const set = (name: string, value: string) => {
    document.cookie = `${name}=${value}; path=/; max-age=31536000; samesite=lax`;
  };
  if (display.locale) set(LOCALE_COOKIE, display.locale);
  if (display.theme) set(THEME_COOKIE, display.theme);
}
