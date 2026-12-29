"use client";

import { Check, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Picture } from "@/features/cards/picture";
import { cn } from "@/lib/cn";
import { newCardAddress } from "./addresses";
import { pictures, type ListedCard } from "./checklist-rules";
import { usePriceText } from "./price-text";

/** The set as a binder: what is here in full, and a pale picture in every empty pocket. */
export function ChecklistTiles({
  cards,
  which,
}: {
  cards: ListedCard[];
  which: { game: string; language: string; name: string };
}) {
  return (
    <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4 sm:gap-3 md:grid-cols-5 xl:grid-cols-8">
      {cards.map((card) => (
        <Tile key={`${card.number} ${card.name}`} card={card} which={which} />
      ))}
    </ul>
  );
}

function Tile({
  card,
  which,
}: {
  card: ListedCard;
  which: { game: string; language: string; name: string };
}) {
  const t = useTranslations("games");
  const price = usePriceText()(card);
  const isHere = card.copies > 0;
  const href = card.card_id
    ? `/cards/${card.card_id}`
    : newCardAddress({
        game: which.game,
        set_name: which.name,
        language: which.language,
        number: card.number,
        name: card.name,
        rarity: card.rarity,
      });
  return (
    <li className="min-w-0">
      <Link
        href={href}
        className="group grid gap-1 rounded-lg p-1 text-xs hover:bg-surface sm:text-sm"
      >
        <span className="relative block aspect-[63/88]">
          <span
            className={cn(
              "font-semibold absolute inset-0 grid place-items-center overflow-hidden rounded-md bg-game-soft text-game",
              !isHere &&
                "opacity-45 grayscale transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100",
            )}
          >
            {/* Behind the picture, for when there is none. */}
            <span aria-hidden="true" className="absolute px-1 text-center break-words">
              <bdi>{card.number}</bdi>
            </span>
            <span className="absolute inset-0">
              <Picture addresses={pictures(card)} />
            </span>
          </span>
          <span
            className={cn(
              "absolute end-1 bottom-1 flex h-6 min-w-6 items-center justify-center gap-0.5 rounded-full px-1 text-xs font-semibold",
              isHere ? "bg-game text-surface" : "border border-control bg-surface text-ink",
            )}
          >
            {isHere ? (
              <Check size={14} strokeWidth={3} aria-hidden="true" />
            ) : (
              <Plus size={14} aria-hidden="true" />
            )}
            {card.copies > 1 && <span aria-hidden="true">{card.copies}</span>}
            <span className="sr-only">
              {isHere
                ? `${t("here")}, ${t("copies", { count: card.copies })}`
                : `${t("missing")}, ${t("addThis")}`}
            </span>
          </span>
        </span>
        <span className="min-w-0">
          <bdi className="block truncate font-semibold">{card.name}</bdi>
          <span className="flex flex-wrap justify-between gap-x-2 text-muted">
            <bdi>{card.number}</bdi>
            {price && <bdi className="text-ink">{price}</bdi>}
          </span>
        </span>
      </Link>
    </li>
  );
}
