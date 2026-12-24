import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { requireUser } from "@/lib/api/server";
import { Navigation } from "./navigation";

export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await requireUser();
  const t = await getTranslations("nav");
  return (
    <NextIntlClientProvider timeZone={user.preferences.time_zone}>
      <a
        href="#content"
        className="sr-only z-10 rounded-md bg-action px-4 py-3 text-on-action focus:not-sr-only focus:fixed focus:start-4 focus:top-4"
      >
        {t("skip")}
      </a>
      <div className="min-h-dvh pb-20 md:grid md:grid-cols-[15rem_1fr] md:pb-0">
        <Navigation name={user.display_name} isAdmin={user.role === "admin"} />
        <main id="content" tabIndex={-1} className="w-full max-w-6xl p-5 outline-none sm:p-8">
          {children}
        </main>
      </div>
    </NextIntlClientProvider>
  );
}
