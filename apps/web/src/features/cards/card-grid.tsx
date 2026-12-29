"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { pricesOfCards } from "@/features/graded-sales/queries";
import { Attribution } from "@/features/graded-sales/sources";
import { TilePrices } from "@/features/graded-sales/tile-prices";
import type { Card } from "@/lib/api/client";
import { printing, useCopyState, useMoney } from "./describe";
import { CardPicture } from "./picture";

/** The cards as pictures. */
export function CardGrid({
  cards,
  selected,
  onToggle,
}: {
  cards: Card[];
  selected: ReadonlySet<string>;
  onToggle: (id: string) => void;
}) {
  const t = useTranslations("cards");
  const copyState = useCopyState();
  const money = useMoney();
  const gradable = cards.filter(
    ({ card, copy_info: copy }) => card.kind !== "sealed" && !copy.grading_company,
  );
  const prices = useQuery(pricesOfCards(gradable.map((item) => item.id))).data;
  const hasPictures = cards.some((item) => item.photo_id || item.picture);
  return (
    <>
      {!hasPictures && (
        <p className="mb-4 text-muted">
          {t.rich("noPictures", {
            scan: (text) => (
              <Link href="/scan" className="font-semibold text-action hover:underline">
                {text}
              </Link>
            ),
          })}
        </p>
      )}
      <ul className="grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 xl:grid-cols-4">
        {cards.map((item) => {
          const { card, estimate } = item;
          return (
            <li
              key={item.id}
              className="vault relative grid min-w-0 transition-transform motion-safe:hover:-translate-y-1"
            >
              <label className="absolute start-2.5 top-2.5 z-10 grid size-control cursor-pointer place-items-center">
                <span className="sr-only">{t("select", { name: card.name })}</span>
                <input
                  type="checkbox"
                  className="size-5 accent-action drop-shadow-md"
                  checked={selected.has(item.id)}
                  onChange={() => onToggle(item.id)}
                />
              </label>
              <Link href={`/cards/${item.id}`} className="flex min-w-0 flex-col p-4 sm:p-5">
                <span className="relative isolate mx-auto mb-4 block w-full max-w-44">
                  <span
                    aria-hidden="true"
                    className="spotlight absolute -inset-x-6 -inset-y-8 -z-10"
                  />
                  <CardPicture item={item} size="tile" />
                </span>
                <span
                  dir="auto"
                  className="line-clamp-3 text-center text-xl leading-tight font-medium sm:text-2xl"
                >
                  {card.name}
                </span>
                <span dir="auto" className="block truncate text-center text-muted">
                  {[card.number, printing(card)].filter(Boolean).join(" · ")}
                </span>
                <span
                  aria-hidden="true"
                  className="my-3 block h-px bg-linear-to-r from-transparent via-(--gold) to-transparent"
                />
                <TilePrices
                  prices={prices?.get(item.id)}
                  label={copyState(item)}
                  value={estimate ? money(estimate.amount, estimate.currency) : undefined}
                />
              </Link>
            </li>
          );
        })}
      </ul>
      <Attribution
        keys={[...(prices?.values() ?? [])].flatMap((item) =>
          item.prices.map((price) => price.source),
        )}
      />
    </>
  );
}
