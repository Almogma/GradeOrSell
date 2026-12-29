"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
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
      <ul className="grid grid-cols-2 gap-3 lg:gap-4 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
        {cards.map((item) => {
          const { card, estimate } = item;
          return (
            <li
              key={item.id}
              className="panel group relative isolate min-w-0 p-2 transition hover:border-control motion-safe:hover:-translate-y-0.5"
            >
              <label className="absolute start-2 top-2 z-10 grid size-11 cursor-pointer place-items-center rounded-md bg-surface/85">
                <span className="sr-only">{t("select", { name: card.name })}</span>
                <input
                  type="checkbox"
                  className="size-5 accent-action"
                  checked={selected.has(item.id)}
                  onChange={() => onToggle(item.id)}
                />
              </label>
              <Link href={`/cards/${item.id}`} className="grid gap-2">
                <CardPicture item={item} size="tile" />
                <span className="min-w-0 px-1 pb-1 text-sm">
                  <span dir="auto" className="block truncate font-semibold rtl:text-right">
                    {card.name}
                  </span>
                  <span dir="auto" className="block truncate text-muted rtl:text-right">
                    {[card.number, printing(card)].filter(Boolean).join(" · ")}
                  </span>
                  <span className="flex flex-wrap justify-between gap-x-2">
                    <bdi className="text-muted">{copyState(item)}</bdi>
                    {estimate && (
                      <bdi className="label-type text-base">
                        {money(estimate.amount, estimate.currency)}
                      </bdi>
                    )}
                  </span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </>
  );
}
