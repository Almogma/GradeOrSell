"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { GameColor, useGame } from "@/features/games/game";
import type { Card } from "@/lib/api/client";
import { printing, useCopyState, useMoney } from "./describe";

/** Until there is a photo: the number, in the colour of the game. */
function Placeholder({ card }: { card: Card["card"] }) {
  const game = useGame(card.game);
  return (
    <GameColor
      game={game}
      className="label-type grid size-full place-items-center bg-game-soft px-2 text-center text-game"
    >
      <bdi aria-hidden="true" className="break-words">
        {card.number || card.set_code}
      </bdi>
    </GameColor>
  );
}

/** The cards as pictures. Only the owner's own photos are shown. */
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
  const hasPhotos = cards.some((item) => item.photo_id);
  return (
    <>
      {!hasPhotos && (
        <p className="mb-4 text-muted">
          {t.rich("noPhotos", {
            scan: (text) => (
              <Link href="/scan" className="font-semibold text-action hover:underline">
                {text}
              </Link>
            ),
          })}
        </p>
      )}
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
        {cards.map((item) => {
          const { card, estimate } = item;
          return (
            <li
              key={item.id}
              className="relative isolate min-w-0 rounded-xl border border-line bg-surface p-2 hover:border-control"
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
                <span className="grid aspect-[63/88] place-items-center overflow-hidden rounded-lg bg-raised">
                  {item.photo_id ? (
                    // Private, and already small. The optimizer could not read it.
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={`/api/v1/card-images/${item.photo_id}?small=true`}
                      alt=""
                      loading="lazy"
                      className="size-full object-cover"
                    />
                  ) : (
                    <Placeholder card={card} />
                  )}
                </span>
                <span className="min-w-0 px-1 pb-1 text-sm">
                  <span className="block truncate font-semibold">
                    <bdi>{card.name}</bdi>
                  </span>
                  <span className="block truncate text-muted">
                    <bdi>{[card.number, printing(card)].filter(Boolean).join(" · ")}</bdi>
                  </span>
                  <span className="flex flex-wrap justify-between gap-x-2">
                    <bdi className="text-muted">{copyState(item)}</bdi>
                    {estimate && (
                      <bdi className="font-semibold">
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
