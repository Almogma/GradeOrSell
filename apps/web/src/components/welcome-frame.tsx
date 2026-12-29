import { ChartNoAxesColumnIncreasing, Scale, ScanLine } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { LanguageToggle } from "@/components/language-toggle";
import { Logo } from "@/components/logo";

const points = [
  ["decide", Scale],
  ["track", ChartNoAxesColumnIncreasing],
  ["scan", ScanLine],
] as const;

/** Around the pages that work without signing in. */
export function WelcomeFrame({ children }: { children: ReactNode }) {
  const t = useTranslations("brand");
  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      <main className="flex flex-col px-5 py-5 sm:px-10 sm:py-8">
        <div className="flex items-center justify-between">
          <Logo />
          <LanguageToggle />
        </div>
        <div className="mx-auto my-auto w-full max-w-sm py-10">{children}</div>
      </main>
      <aside className="hidden place-content-center border-s border-line bg-surface p-12 lg:grid">
        <div className="max-w-md">
          <p className="text-4xl leading-tight font-semibold tracking-tight text-balance">
            {t("slogan")}
          </p>
          <ul className="mt-8 grid gap-5">
            {points.map(([key, Icon]) => (
              <li key={key} className="flex gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-action-soft text-action">
                  <Icon size={18} aria-hidden="true" />
                </span>
                <span>
                  <span className="block text-sm font-medium">{t(`${key}Title`)}</span>
                  <span className="block text-sm text-muted">{t(`${key}Body`)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>
    </div>
  );
}
