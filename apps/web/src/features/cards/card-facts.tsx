"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useNow, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Panel } from "@/components/ui/panel";
import { rarityLabel } from "@/features/games/checklist-rules";
import { useGame } from "@/features/games/game";
import { cardWorth } from "@/features/graded-sales/queries";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { purchaseOf } from "@/features/purchases/queries";
import { setLabel, useCopyState, useLanguageName, useMoney } from "./describe";
import { cardPrice } from "./queries";

type Fact = [name: string, value: ReactNode];

/** Without what nobody filled in. */
const known = (facts: Fact[]) => facts.filter(([, value]) => Boolean(value));

function useDay() {
  const format = useFormatter();
  return (date: string | null | undefined) =>
    date && format.dateTime(new Date(date), { dateStyle: "medium", timeZone: "UTC" });
}

/** What identifies the card and what it cost, beside its name. */
export function KeyFacts({ item, className }: { item: Card; className?: string }) {
  const t = useTranslations("cards");
  const format = useFormatter();
  const now = useNow();
  const day = useDay();
  const language = useLanguageName();
  const money = useMoney();
  const { card, copy_info: copy } = item;
  const game = useGame(card.game);
  const price = useQuery(cardPrice(item.id));
  const isRaw = card.kind === "card" && copy.grading_company === null && !item.sold_on;
  const worth = useQuery({ ...cardWorth(item.id), enabled: isRaw });
  const seen = price.data?.product?.seen_at;
  const facts = known([
    [t("game"), item.game_name],
    [t("setCode"), card.set_code],
    [t("rarity"), card.rarity && rarityLabel(game, card.rarity)],
    [t("language"), language(card.language)],
    [t("finish"), card.finish !== "Normal" && card.finish],
    // The rows are there from the start, with a dash until the number arrives.
    [t("owned"), isRaw && (worth.data ? format.number(worth.data.price.copies) : "–")],
    [t("price"), money(copy.price, copy.currency) ?? t("unknown")],
    [t("acquiredOn"), day(copy.acquired_on)],
    [t("collection"), item.collection_name],
    [
      t("priceChecked"),
      price.isPending
        ? "–"
        : seen && (
            <time dateTime={seen} title={day(seen) || undefined}>
              {format.relativeTime(new Date(seen), now)}
            </time>
          ),
    ],
  ]);
  return (
    <dl
      className={cn(
        "grid grid-cols-2 gap-x-5 gap-y-2.5 border-t border-line pt-3 min-[26rem]:grid-cols-3 3xl:grid-cols-5",
        className,
      )}
    >
      {facts.map(([name, value]) => (
        <div key={name} className="min-w-0">
          <dt className="caption">{name}</dt>
          <dd className="text-sm font-medium wrap-anywhere">
            <bdi>{value}</bdi>
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Everything that is recorded about this printing and this copy. */
export function CopyFacts({ item }: { item: Card }) {
  const t = useTranslations("cards");
  const day = useDay();
  const copyState = useCopyState();
  const money = useMoney();
  const { card, copy_info: copy } = item;
  const game = useGame(card.game);
  const traitName = useTranslations("traits");
  // The price source also tells what the card is in its game.
  const found = useQuery(cardPrice(item.id)).data?.product?.traits;
  const tPurchases = useTranslations("purchases");
  const purchase = useQuery({ ...purchaseOf(item.id), enabled: copy.price !== null }).data;
  const facts = known([
    [t("set"), setLabel(card)],
    [t("artwork"), card.artwork !== "Standard" && card.artwork],
    ...(game?.traits ?? []).map((name): Fact => [traitName(name), found?.[name]?.join(", ")]),
    [t("edition"), card.edition],
    [t("detail"), card.detail],
    [
      t("printing"),
      [card.is_promo && t("promo"), card.is_reprint && t("reprint")].filter(Boolean).join(", "),
    ],
    [copy.grading_company ? t("grade") : t("condition"), card.kind === "card" && copyState(item)],
    [t("certification"), copy.certification_number],
    [t("price"), money(copy.price, copy.currency) ?? t("unknown")],
    [
      t("costOrigin"),
      purchase &&
        tPurchases.rich("partOf", {
          count: purchase.copies,
          amount: () => <bdi>{money(purchase.total, purchase.currency)}</bdi>,
        }),
    ],
    [t("expenses"), money(copy.expenses, copy.currency)],
    [t("acquiredOn"), day(copy.acquired_on)],
    [t("source"), copy.source],
  ]);
  return (
    <Panel title={t("copy")}>
      <dl className="grid text-sm">
        {facts.map(([name, value]) => (
          <div
            key={name}
            className="flex justify-between gap-4 border-b border-line py-1.5 last:border-0"
          >
            <dt className="shrink-0 text-muted">{name}</dt>
            <dd className="min-w-0 text-end font-medium wrap-anywhere">
              <bdi>{value}</bdi>
            </dd>
          </div>
        ))}
      </dl>
      {copy.notes && (
        <div className="mt-2 border-t border-line pt-2 text-sm">
          <p className="caption">{t("notes")}</p>
          <p className="mt-0.5 wrap-anywhere whitespace-pre-line">
            <bdi>{copy.notes}</bdi>
          </p>
        </div>
      )}
    </Panel>
  );
}
