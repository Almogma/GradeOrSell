"use client";

import { useFormatter, useTranslations } from "next-intl";
import { cheapest, type ListedCard } from "./checklist-rules";

/** What the cheapest printing of a card costs, with "from" where there are more. */
export function usePriceText() {
  const t = useTranslations("games");
  const format = useFormatter();
  return (card: ListedCard): string | undefined => {
    const price = cheapest(card);
    if (!price) return undefined;
    const amount = format.number(price.amount, { style: "currency", currency: price.currency });
    return card.printings.length > 1 ? t("from", { amount }) : amount;
  };
}
