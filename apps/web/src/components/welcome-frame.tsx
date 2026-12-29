import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { LanguageToggle } from "@/components/language-toggle";
import { Logo } from "@/components/logo";
import { SlabArt } from "@/components/slab-art";

/** Around the pages that work without signing in. */
export function WelcomeFrame({ children }: { children: ReactNode }) {
  const t = useTranslations("brand");
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(26rem,1fr)_1.2fr]">
      <main className="flex flex-col bg-surface p-6 sm:p-10">
        <div className="flex items-center justify-between">
          <Logo />
          <LanguageToggle />
        </div>
        <div className="mx-auto my-auto w-full max-w-sm py-12">{children}</div>
      </main>
      <aside className="hidden place-content-center justify-items-center gap-10 bg-[#101a5c] p-10 text-white lg:grid">
        <SlabArt />
        <p className="font-semibold max-w-md text-center text-3xl leading-tight text-balance">
          {t("slogan")}
        </p>
      </aside>
    </div>
  );
}
