"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "./button";

/** Previous and next. Shows nothing when everything fits on one page. */
export function Pager({
  page,
  pages,
  onChange,
}: {
  page: number;
  pages: number;
  onChange: (page: number) => void;
}) {
  const t = useTranslations("cards");
  if (pages <= 1) return null;
  return (
    <nav
      aria-label={t("page", { page, pages })}
      className="mt-4 flex items-center justify-center gap-3"
    >
      <Button variant="secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <ChevronLeft size={16} className="rtl:-scale-x-100" aria-hidden="true" />
        {t("previous")}
      </Button>
      <span className="text-sm text-muted">{t("page", { page, pages })}</span>
      <Button variant="secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        {t("next")}
        <ChevronRight size={16} className="rtl:-scale-x-100" aria-hidden="true" />
      </Button>
    </nav>
  );
}
