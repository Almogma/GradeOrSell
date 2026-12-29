"use client";

import { useTranslations } from "next-intl";
import { Delta } from "@/components/ui/delta";
import type { Card } from "@/lib/api/client";

/** How the estimate moved in the last weeks. Nothing when the past is not known. */
export function Movement({ item: { movement }, className }: { item: Card; className?: string }) {
  const t = useTranslations("cards");
  if (!movement) return null;
  return (
    <span className={className} title={t("inDays", { days: movement.days })}>
      <Delta fraction={Number(movement.fraction)} digits={1} />
      <span className="sr-only"> {t("inDays", { days: movement.days })}</span>
    </span>
  );
}
