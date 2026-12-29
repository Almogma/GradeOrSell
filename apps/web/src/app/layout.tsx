import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { preload } from "react-dom";
import "@fontsource-variable/inter";
import "@fontsource-variable/heebo";
import "./globals.css";
import { direction, THEME_COOKIE, themes } from "@/i18n/config";
import { Providers } from "./providers";

/** The letters of every page, asked for at once so that text does not change its width later. */
const letters = new URL(
  "../../node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
  import.meta.url,
).pathname;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("brand");
  return {
    title: { default: "GradeOrSell", template: "%s · GradeOrSell" },
    description: t("description"),
    robots: { index: false },
  };
}

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f5f6f9" },
    { media: "(prefers-color-scheme: dark)", color: "#0b0f17" },
  ],
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();
  const saved = (await cookies()).get(THEME_COOKIE)?.value;
  preload(letters, { as: "font", type: "font/woff2", crossOrigin: "anonymous" });
  const theme = themes.find((item) => item === saved) ?? "system";
  return (
    // Extensions of a browser add marks of their own to this one element.
    <html lang={locale} dir={direction(locale)} data-theme={theme} suppressHydrationWarning>
      <body className="min-h-dvh">
        <NextIntlClientProvider>
          <Providers dir={direction(locale)}>{children}</Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
