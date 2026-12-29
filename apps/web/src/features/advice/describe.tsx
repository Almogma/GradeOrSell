"use client";

import { useFormatter, useTranslations } from "next-intl";
import { Badge, type Tone } from "@/components/ui/badge";
import type { Advice } from "@/lib/api/client";

const tones: Record<Advice["category"], Tone> = {
  strong_grade: "good",
  grade: "accent",
  conditional_grade: "accent",
  inspect: "warn",
  sell_raw: "warn",
  hold: "neutral",
  monitor: "neutral",
  insufficient_data: "neutral",
};

export function Verdict({ category }: { category: Advice["category"] }) {
  const t = useTranslations("advice");
  return <Badge tone={tones[category]}>{t(category)}</Badge>;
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
