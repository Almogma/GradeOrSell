"use client";

import { useFormatter, useTranslations } from "next-intl";
import type { Advice } from "@/lib/api/client";
import { cn } from "@/lib/cn";

const tones: Record<Advice["category"], string> = {
  strong_grade: "text-good",
  grade: "text-good",
  conditional_grade: "text-ink",
  inspect: "text-action",
  sell_raw: "text-ink",
  hold: "text-ink",
  monitor: "text-ink",
  insufficient_data: "text-muted",
};

export function Verdict({ category }: { category: Advice["category"] }) {
  const t = useTranslations("advice");
  return <span className={cn("font-semibold", tones[category])}>{t(category)}</span>;
}

/** Each reason as a sentence, with its numbers. */
export function useReasons(currency: string) {
  const t = useTranslations("advice");
  const format = useFormatter();
  return ({ reasons }: Pick<Advice, "reasons">) =>
    reasons.map(({ code, amount, fraction, days }) =>
      t(`why_${code}`, {
        amount: format.number(Math.abs(Number(amount ?? 0)), { style: "currency", currency }),
        // The sentence says the direction.
        change: format.number(Math.abs(Number(fraction ?? 0)), {
          style: "percent",
          maximumFractionDigits: 0,
        }),
        days: days ?? 0,
      }),
    );
}
