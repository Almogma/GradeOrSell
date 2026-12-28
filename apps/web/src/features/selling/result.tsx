"use client";

import { useTranslations } from "next-intl";
import { useSignedMoney } from "@/features/grading/result";
import type { SoldCard } from "@/lib/api/client";
import { cn } from "@/lib/cn";

/** The profit, or what has to be filled in to know it. */
export function SoldResult({ result, currency }: { result: SoldCard["result"]; currency: string }) {
  const t = useTranslations("selling");
  const signed = useSignedMoney(currency);
  if (result.profit === null) {
    return (
      <span className="text-sm text-muted">
        {result.missing.map((reason) => t(`missing_${reason}`)).join(" ")}
      </span>
    );
  }
  return (
    <bdi className={cn("font-semibold", Number(result.profit) < 0 ? "text-danger" : "text-good")}>
      {signed(result.profit)}
    </bdi>
  );
}
