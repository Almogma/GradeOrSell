"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { rarityLabel } from "@/features/games/checklist-rules";
import { useGame } from "@/features/games/game";
import type { Card } from "@/lib/api/client";
import { setLabel, useCopyState, useLanguageName, useMoney } from "./describe";
import { cardPrice } from "./queries";

/** What is recorded about this copy. What nobody filled in is left out. */
export function CardFacts({ item, actions }: { item: Card; actions: ReactNode }) {
  const t = useTranslations("cards");
  const format = useFormatter();
  const language = useLanguageName();
  const copyState = useCopyState();
  const money = useMoney();
  const { card, copy_info: copy } = item;
  const game = useGame(card.game);
  const traitName = useTranslations("traits");
  // The price source also tells what the card is in its game.
  const known = useQuery(cardPrice(item.id)).data?.product?.traits;
  const traits = (game?.traits ?? []).map((name): [string, ReactNode] => [
    traitName(name),
    known?.[name]?.join(", "),
  ]);

  const facts: [string, ReactNode][] = [
    [t("set"), setLabel(card)],
    [t("language"), language(card.language)],
    [t("artwork"), card.artwork !== "Standard" && card.artwork],
    [t("rarity"), card.rarity && rarityLabel(game, card.rarity)],
    ...traits,
    [t("finish"), card.finish !== "Normal" && card.finish],
    [t("edition"), card.edition],
    [t("detail"), card.detail],
    [
      t("printing"),
      [card.is_promo && t("promo"), card.is_reprint && t("reprint")].filter(Boolean).join(", "),
    ],
    [t("collection"), item.collection_name],
    [copy.grading_company ? t("grade") : t("condition"), card.kind === "card" && copyState(item)],
    [t("certification"), copy.certification_number],
    [t("price"), money(copy.price, copy.currency) ?? t("unknown")],
    [t("expenses"), money(copy.expenses, copy.currency)],
    [
      t("acquiredOn"),
      copy.acquired_on &&
        format.dateTime(new Date(copy.acquired_on), { dateStyle: "medium", timeZone: "UTC" }),
    ],
    [t("source"), copy.source],
  ];

  return (
    <section
      aria-labelledby="card-facts"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="card-facts" className="label-type mb-4 text-lg">
        {t("copy")}
      </h2>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
        {facts
          .filter(([, value]) => Boolean(value))
          .map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="font-semibold break-words">
                <bdi>{value}</bdi>
              </dd>
            </div>
          ))}
        {copy.notes && (
          <div className="col-span-full min-w-0">
            <dt className="text-sm text-muted">{t("notes")}</dt>
            <dd className="break-words whitespace-pre-line">
              <bdi>{copy.notes}</bdi>
            </dd>
          </div>
        )}
      </dl>
      <div className="mt-6 flex flex-wrap items-center gap-3">{actions}</div>
    </section>
  );
}
