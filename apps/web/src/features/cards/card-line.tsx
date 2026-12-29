import type { Card } from "@/lib/api/client";
import { CardPicture } from "./picture";
import { printing, setLabel, useLanguageName } from "./describe";

/** Enough to tell two copies or two printings apart. */
export function CardLine({ card }: { card: Card }) {
  const language = useLanguageName();
  return (
    <span className="flex items-center gap-3">
      <CardPicture item={card} />
      <span className="block min-w-0">
        <span className="block font-semibold break-words">
          <bdi>{card.card.name}</bdi> <bdi className="font-normal">{card.card.number}</bdi>
        </span>
        <span className="block text-sm text-muted">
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
