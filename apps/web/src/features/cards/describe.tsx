"use client";

import { useFormatter, useLocale, useTranslations } from "next-intl";
import type { Card, CardInfo } from "@/lib/api/client";

/** Language names in the user's language. */
export function useLanguageName() {
  const names = new Intl.DisplayNames(useLocale(), { type: "language" });
  return (code: string) => names.of(code) ?? code;
}

/** The parts of a printing that differ from the ordinary one, such as "Manga, Foil". */
export function printing(card: CardInfo): string {
  return [
    card.artwork !== "Standard" && card.artwork,
    card.detail,
    card.edition,
    card.finish !== "Normal" && card.finish,
  ]
    .filter(Boolean)
    .join(", ");
}

export function setLabel(card: CardInfo): string {
  return [card.set_code, card.set_name].filter(Boolean).join(" · ");
}

export function useCopyState() {
  const t = useTranslations();
  return ({ card, copy_info: copy }: Card): string => {
    if (card.kind === "sealed") return t("cards.sealedItem");
    if (copy.grading_company) {
      return [copy.grading_company, copy.grade, copy.grade_label].filter(Boolean).join(" ");
    }
    return copy.condition ? t(`conditions.${copy.condition}`) : t("cards.notAssessed");
  };
}

export function useMoney() {
  const format = useFormatter();
  return (
    amount: string | null | undefined,
    currency: string | null | undefined,
    /** An estimate is not known to the cent. */
    isEstimate = false,
  ) =>
    amount && currency
      ? format.number(Number(amount), {
          style: "currency",
          currency,
          ...(isEstimate && { maximumFractionDigits: 0 }),
        })
      : undefined;
}
