import type { Card } from "@/lib/api/client";
import { useTranslations } from "next-intl";
import { CardPicture } from "./picture";
import { printing, setLabel, useLanguageName } from "./describe";

/** Enough to tell two copies or two printings apart. */
export function CardLine({ card, copies = 1 }: { card: Card; copies?: number }) {
  const t = useTranslations("cards");
  const language = useLanguageName();
  return (
    <span className="flex items-center gap-3">
      <CardPicture item={card} />
      <span className="block min-w-0">
        <span className="block font-medium wrap-anywhere">
          <bdi>{card.card.name}</bdi>{" "}
          <bdi className="text-sm font-normal inline-block max-w-full text-muted">
            {card.card.number}
          </bdi>
          {copies > 1 && (
            <span className="ms-1.5 rounded-sm bg-raised px-1.5 py-0.5 text-xs font-medium">
              <span aria-hidden="true">× {copies}</span>
              <span className="sr-only">{t("copiesCount", { count: copies })}</span>
            </span>
          )}
        </span>
        <span className="block text-xs text-muted">
          {[
            setLabel(card.card),
            language(card.card.language),
            printing(card.card),
            card.collection_name,
          ]
            .filter(Boolean)
            .map((part, index) => (
              <span key={index}>
                {index > 0 && " · "}
                <bdi>{part}</bdi>
              </span>
            ))}
        </span>
      </span>
    </span>
  );
}
