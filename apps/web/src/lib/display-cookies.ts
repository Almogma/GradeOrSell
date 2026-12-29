import {
  LOCALE_COOKIE,
  SIDEBAR_COOKIE,
  THEME_COOKIE,
  type Locale,
  type Sidebar,
  type Theme,
} from "@/i18n/config";

/**
 * Language, theme and the width of the sidebar are kept in cookies, so the server can render
 * the right page at once, even before sign-in.
 */
export function rememberDisplay(display: {
  locale?: Locale;
  theme?: Theme;
  sidebar?: Sidebar;
}): void {
  const set = (name: string, value: string) => {
    document.cookie = `${name}=${value}; path=/; max-age=31536000; samesite=lax`;
  };
  if (display.locale) set(LOCALE_COOKIE, display.locale);
  if (display.theme) set(THEME_COOKIE, display.theme);
  if (display.sidebar) set(SIDEBAR_COOKIE, display.sidebar);
}
