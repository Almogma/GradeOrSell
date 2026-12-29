import { cookies } from "next/headers";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { Shell } from "@/features/shell/shell";
import { SIDEBAR_COOKIE } from "@/i18n/config";
import { requireUser } from "@/lib/api/server";

export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await requireUser();
  const t = await getTranslations("nav");
  const sidebar = (await cookies()).get(SIDEBAR_COOKIE)?.value === "narrow" ? "narrow" : "open";
  return (
    <NextIntlClientProvider timeZone={user.preferences.time_zone}>
      <a
        href="#content"
        className="sr-only z-30 rounded-md bg-fill px-4 py-2.5 text-white focus:not-sr-only focus:fixed focus:start-4 focus:top-2"
      >
        {t("skip")}
      </a>
      <Shell
        name={user.display_name}
        preferences={user.preferences}
        isAdmin={user.role === "admin"}
        sidebar={sidebar}
      >
        {children}
      </Shell>
    </NextIntlClientProvider>
  );
}
