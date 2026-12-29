"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { stateOf } from "@/features/graded-sales/gain";
import { GradingState, PriceTrio } from "@/features/graded-sales/grade-price";
import type { Card, CardPrices } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { printing, setLabel, useCopyState, useMoney } from "./describe";
import { Movement } from "./movement";
import { CardPicture } from "./picture";

/** The cards as pictures, each with its value and what a top grade would sell for. */
export function CardGrid({
  cards,
  prices,
  selected,
  onToggle,
}: {
  cards: readonly Card[];
  prices: ReadonlyMap<string, CardPrices> | undefined;
  selected: ReadonlySet<string>;
  onToggle: (id: string) => void;
}) {
  const t = useTranslations("cards");
  const hasPictures = cards.some((item) => item.photo_id || item.picture);
  return (
    <>
      {!hasPictures && (
        <p className="mb-3 text-sm text-muted">
          {t.rich("noPictures", {
            scan: (text) => (
              <Link href="/scan" className="font-medium text-action hover:underline">
                {text}
              </Link>
            ),
          })}
        </p>
      )}
      <ul className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 sm:gap-3 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6 3xl:grid-cols-8">
        {cards.map((item) => (
          <Tile
            key={item.id}
            item={item}
            prices={prices?.get(item.id)}
            isSelected={selected.has(item.id)}
            onToggle={() => onToggle(item.id)}
          />
        ))}
      </ul>
    </>
  );
}

function Tile({
  item,
  prices,
  isSelected,
  onToggle,
}: {
  item: Card;
  prices: CardPrices | undefined;
  isSelected: boolean;
  onToggle: () => void;
}) {
  const t = useTranslations("cards");
  const copyState = useCopyState();
  const money = useMoney();
  const { card, estimate } = item;
  const hasGrades = prices?.prices.some(({ value }) => value);
  return (
    <li
      className={cn(
        "relative flex min-w-0 flex-col panel p-2.5 transition-colors hover:border-control",
        isSelected && "border-action bg-action-soft",
      )}
    >
      <label className="absolute start-1 top-1 z-1 grid size-control cursor-pointer place-items-center">
        <span className="sr-only">{t("select", { name: card.name })}</span>
        <input
          type="checkbox"
          className="size-4 accent-action"
          checked={isSelected}
          onChange={onToggle}
        />
      </label>
      <span className="mx-auto mb-2.5 block w-full max-w-36">
        <CardPicture item={item} size="tile" />
      </span>
      <Link
        href={`/cards/${item.id}`}
        className="line-clamp-2 text-sm leading-snug font-medium wrap-anywhere after:absolute after:inset-0"
      >
        <bdi>{card.name}</bdi>
      </Link>
      <span className="cut-end mt-0.5 truncate text-xs text-muted">
        <bdi>{[card.number, printing(card)].filter(Boolean).join(" · ") || setLabel(card)}</bdi>
      </span>
      <span className="mt-auto flex flex-wrap items-baseline gap-x-2 pt-2">
        <span className="sr-only">{t("estimate")}: </span>
        <bdi className="text-lg font-semibold">
          {money(estimate?.amount, estimate?.currency) ?? "–"}
        </bdi>
        <Movement item={item} className="text-xs" />
      </span>
      {prices ? (
        <>
          {hasGrades && (
            <PriceTrio
              prices={prices}
              className="mt-2 grid-cols-2 border-t border-line pt-2 [&>:first-child]:hidden"
            />
          )}
          <span className={cn("mt-2 block", !hasGrades && "border-t border-line pt-2")}>
            <GradingState state={stateOf(prices)} company={prices.company} />
          </span>
        </>
      ) : (
        <span className="mt-2 border-t border-line pt-2 text-xs text-muted">
          <bdi>{copyState(item)}</bdi>
        </span>
      )}
    </li>
  );
}
