"use client";

import { useLocale } from "next-intl";
import { useRouter } from "next/navigation";
import { rememberDisplay } from "@/lib/display-cookies";

/** For signed-out pages. Each language is named in itself, for people who cannot read the other. */
export function LanguageToggle() {
  const router = useRouter();
  const other = useLocale() === "en" ? "he" : "en";
  return (
    <button
      type="button"
      lang={other}
      className="min-h-control rounded-md px-3 text-sm font-semibold text-muted hover:text-ink"
      onClick={() => {
        rememberDisplay({ locale: other });
        router.refresh();
      }}
    >
      {other === "he" ? "עברית" : "English"}
    </button>
  );
}
