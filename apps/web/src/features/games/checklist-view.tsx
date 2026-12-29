"use client";

import { useQuery } from "@tanstack/react-query";
import { Check, ExternalLink, Plus } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useLanguageName } from "@/features/cards/describe";
import type { View } from "@/features/cards/filters";
import { ViewSwitch } from "@/features/cards/view-switch";
import { Picture } from "@/features/cards/picture";
import type { Checklist, Game } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { gameAddress, newCardAddress } from "./addresses";
import {
  byRarity,
  choose,
  costToComplete,
  everything,
  pictures,
  rarityLabel,
  shows,
  type Choice,
  type ListedCard,
  type Show,
} from "./checklist-rules";
import { ChecklistTiles } from "./checklist-tiles";
import { usePriceText } from "./price-text";
import { GameColor, GameMark, useGame } from "./game";
import { Progress } from "./progress";
import { checklist } from "./queries";

/** Every card of a set: which are here, and what the others cost. */
export function ChecklistView(which: { game: string; language: string; name: string }) {
  const t = useTranslations("games");
  const game = useGame(which.game);
  const found = useQuery(checklist(which));
  const [choice, setChoice] = useState(everything);
  const [view, setView] = useState<View>("grid");
  if (found.isError) return <ErrorNotice error={found.error} />;
  if (!found.data) return <Skeleton className="h-96" />;
  const shown = choose(found.data.cards, choice);
  return (
    <GameColor game={game}>
      <Link
        href={gameAddress(which.game)}
        className="text-sm font-semibold text-action hover:underline"
      >
        {t("back", { game: game?.name ?? "" })}
      </Link>
      <Header set={found.data} game={game} />
      <Choices
        cards={found.data.cards}
        game={game}
        choice={choice}
        onChange={(change) => setChoice({ ...choice, ...change })}
      />
      <div className="mb-3 flex items-center justify-between gap-3">
        <p role="status" className="text-sm text-muted">
          {t("shown", { count: shown.length })}
        </p>
        <ViewSwitch view={view} onChange={setView} />
      </div>
      {view === "grid" && <ChecklistTiles cards={shown} which={which} />}
      {view === "list" && shown.length > 0 && (
        <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
          {shown.map((card) => (
            <Row key={`${card.number} ${card.name}`} card={card} which={which} profile={game} />
          ))}
        </ul>
      )}
      <p className="mt-4 text-sm text-muted">{t("source")}</p>
    </GameColor>
  );
}

function Header({ set, game }: { set: Checklist; game: Game | undefined }) {
  const t = useTranslations("games");
  const format = useFormatter();
  const language = useLanguageName();
  const { missing, unpriced, currency, amount } = costToComplete(set.cards);
  return (
    <div className="mt-2 mb-6 grid gap-5 border-s-4 border-game ps-4">
      <div className="flex items-center gap-4">
        <GameMark game={game} />
        <div className="min-w-0">
          <h1 className="label-type text-3xl break-words">
            <bdi>{set.name}</bdi>
          </h1>
          <p className="text-muted">
            {[
              language(set.language),
              set.released_on &&
                format.dateTime(new Date(set.released_on), { dateStyle: "long", timeZone: "UTC" }),
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      </div>
      <div className="max-w-md">
        <Progress have={set.cards.length - missing} cards={set.cards.length} />
      </div>
      <p>
        {missing === 0
          ? t("complete")
          : currency &&
            t.rich("cost", {
              amount: () => (
                <bdi className="font-semibold">
                  {format.number(amount, { style: "currency", currency })}
                </bdi>
              ),
              count: missing - unpriced,
            })}{" "}
        {unpriced > 0 && <span className="text-muted">{t("unpriced", { count: unpriced })}</span>}
      </p>
    </div>
  );
}

function Choices({
  cards,
  game,
  choice,
  onChange,
}: {
  cards: ListedCard[];
  game: Game | undefined;
  choice: Choice;
  onChange: (change: Partial<Choice>) => void;
}) {
  const t = useTranslations();
  const rarities = byRarity(
    game,
    cards.map(({ rarity }) => rarity),
  );
  const valuesOf = (trait: string) =>
    [...new Set(cards.flatMap(({ traits }) => traits[trait] ?? []))].sort();
  return (
    <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-7">
      <div className="col-span-2">
        <TextField
          label={t("cards.search")}
          type="search"
          value={choice.text}
          maxLength={100}
          onChange={(event) => onChange({ text: event.target.value })}
        />
      </div>
      <SelectField
        label={t("games.show")}
        value={choice.show}
        onChange={(event) => onChange({ show: event.target.value as Show })}
      >
        {shows.map((show) => (
          <option key={show} value={show}>
            {t(`games.show_${show}`)}
          </option>
        ))}
      </SelectField>
      {rarities.length > 1 && (
        <SelectField
          label={t("cards.rarity")}
          value={choice.rarity}
          onChange={(event) => onChange({ rarity: event.target.value })}
        >
          <option value="">{t("games.any")}</option>
          {rarities.map((rarity) => (
            <option key={rarity} value={rarity}>
              {rarityLabel(game, rarity)}
            </option>
          ))}
        </SelectField>
      )}
      {game?.traits
        .map((trait) => ({ trait, values: valuesOf(trait) }))
        .filter(({ values }) => values.length > 1)
        .map(({ trait, values }) => (
          <SelectField
            key={trait}
            label={t(`traits.${trait}`)}
            value={choice.traits[trait] ?? ""}
            onChange={(event) =>
              onChange({ traits: { ...choice.traits, [trait]: event.target.value } })
            }
          >
            <option value="">{t("games.any")}</option>
            {values.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </SelectField>
        ))}
    </div>
  );
}

function Row({
  card,
  which,
  profile,
}: {
  card: ListedCard;
  which: { game: string; language: string; name: string };
  profile: Game | undefined;
}) {
  const t = useTranslations("games");
  const format = useFormatter();
  const isHere = card.copies > 0;
  const price = usePriceText()(card);
  const traits = profile?.traits.flatMap((trait) =>
    trait === "family" ? [] : (card.traits[trait]?.join("/") ?? []),
  );
  const money = (amount: number, currency: string) =>
    format.number(amount, { style: "currency", currency });
  return (
    <li className="flex items-start gap-3 px-4 py-3">
      <span
        className={cn(
          "mt-0.5 grid size-6 shrink-0 place-items-center rounded-full border",
          isHere ? "border-game bg-game text-surface" : "border-control",
        )}
      >
        {isHere && <Check size={15} strokeWidth={3} aria-hidden="true" />}
        <span className="sr-only">{t(isHere ? "here" : "missing")}</span>
      </span>
      <span className="aspect-[63/88] w-11 shrink-0 overflow-hidden rounded bg-raised">
        <Picture addresses={pictures(card)} />
      </span>
      <div className="min-w-0 flex-1">
        <p className="break-words">
          {card.card_id ? (
            <Link
              href={`/cards/${card.card_id}`}
              className="font-semibold text-action hover:underline"
            >
              <bdi>{card.name}</bdi>
            </Link>
          ) : (
            <bdi className="font-semibold">{card.name}</bdi>
          )}{" "}
          <bdi>{card.number}</bdi>
          {card.copies > 1 && <span className="text-muted"> × {card.copies}</span>}
        </p>
        <p className="text-sm text-muted">
          <bdi>{[card.rarity, ...(traits ?? [])].filter(Boolean).join(" · ")}</bdi>
        </p>
        {card.printings.length > 1 && (
          <details className="text-sm">
            <summary className="min-h-11 cursor-pointer content-center font-semibold">
              {t("printings", { count: card.printings.length })}
            </summary>
            <ul className="grid gap-2 pb-2">
              {card.printings.map((printing) => (
                <li key={printing.url + printing.finish} className="flex justify-between gap-4">
                  <a
                    href={printing.url}
                    target="_blank"
                    rel="noreferrer"
                    className="min-w-0 break-words text-action hover:underline"
                  >
                    <bdi>
                      {[printing.name, printing.finish].filter(Boolean).join(" · ") ||
                        t("ordinary")}
                    </bdi>{" "}
                    <ExternalLink size={13} className="inline" aria-label={t("opensSource")} />
                  </a>
                  <span className="shrink-0">
                    {printing.copies > 0 && (
                      <span className="text-muted">× {printing.copies} · </span>
                    )}
                    <bdi>
                      {printing.amount && printing.currency
                        ? money(Number(printing.amount), printing.currency)
                        : t("noPrice")}
                    </bdi>
                  </span>
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
      <span className="shrink-0 text-end">
        {price && <bdi className="block font-semibold">{price}</bdi>}
        {!isHere && (
          <Link
            href={newCardAddress({
              game: which.game,
              set_name: which.name,
              language: which.language,
              number: card.number,
              name: card.name,
              rarity: card.rarity,
            })}
            className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-action hover:underline"
          >
            <Plus size={15} aria-hidden="true" />
            {t("addThis")}
            <span className="sr-only">
              : <bdi>{card.name}</bdi>
            </span>
          </Link>
        )}
      </span>
    </li>
  );
}
