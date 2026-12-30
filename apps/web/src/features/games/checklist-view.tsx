"use client";

import { useQuery } from "@tanstack/react-query";
import { Check, ExternalLink, Plus } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { FilterBar } from "@/components/ui/filter-bar";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Select } from "@/components/ui/select";
import { Stat, StatStrip } from "@/components/ui/stat";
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
  if (!found.data)
    return (
      <>
        <PageHeader
          crumbs={crumbs(which.game, game, t("collection"))}
          title={<bdi>{which.name || t("checklist")}</bdi>}
        />
        {found.isError ? <LoadError error={found.error} /> : <Skeleton className="h-96" />}
      </>
    );
  const shown = choose(found.data.cards, choice);
  return (
    <GameColor game={game}>
      <Header set={found.data} game={game} slug={which.game} />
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
        <ul className="divide-y divide-line panel">
          {shown.map((card) => (
            <Row key={`${card.number} ${card.name}`} card={card} which={which} profile={game} />
          ))}
        </ul>
      )}
      <p className="mt-4 text-xs text-muted">{t("source")}</p>
    </GameColor>
  );
}

const crumbs = (slug: string, game: Game | undefined, collection: string) => [
  { href: "/cards", label: collection },
  // The address says which game it is before its name is known.
  { href: gameAddress(slug), label: game?.name ?? slug },
];

function Header({ set, game, slug }: { set: Checklist; game: Game | undefined; slug: string }) {
  const t = useTranslations("games");
  const format = useFormatter();
  const language = useLanguageName();
  const { missing, unpriced, currency, amount } = costToComplete(set.cards);
  const have = set.cards.length - missing;
  return (
    <>
      <PageHeader
        crumbs={crumbs(slug, game, t("collection"))}
        title={
          <span className="flex items-center gap-3">
            <GameMark game={game} />
            <bdi className="min-w-0 wrap-anywhere">{set.name}</bdi>
          </span>
        }
        intro={[
          language(set.language),
          set.released_on &&
            format.dateTime(new Date(set.released_on), { dateStyle: "long", timeZone: "UTC" }),
        ]
          .filter(Boolean)
          .join(" · ")}
      />
      <StatStrip className="mb-4 sm:grid-cols-2">
        <Stat
          label={t("completion")}
          value={
            <span className="block max-w-md text-sm">
              <Progress have={have} cards={set.cards.length} />
            </span>
          }
        />
        <Stat
          label={t("costTitle")}
          value={
            missing === 0
              ? t("complete")
              : currency
                ? format.number(amount, { style: "currency", currency })
                : t("costUnknown")
          }
          note={[
            missing > unpriced && t("costNote", { count: missing - unpriced }),
            unpriced > 0 && t("unpriced", { count: unpriced }),
          ]
            .filter(Boolean)
            .join(" ")}
        />
      </StatStrip>
    </>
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
  const active =
    Number(choice.show !== everything.show) +
    Number(choice.rarity !== "") +
    Object.values(choice.traits).filter(Boolean).length;
  const valuesOf = (trait: string) =>
    [...new Set(cards.flatMap(({ traits }) => traits[trait] ?? []))].sort();
  return (
    <FilterBar
      q={choice.text}
      placeholder={t("games.search")}
      onSearch={(text) => onChange({ text })}
      active={active}
      onClear={() => onChange(everything)}
    >
      <Select
        label={t("games.show")}
        value={choice.show}
        isActive={choice.show !== everything.show}
        onChange={(event) => onChange({ show: event.target.value as Show })}
      >
        {shows.map((show) => (
          <option key={show} value={show}>
            {t(`games.show_${show}`)}
          </option>
        ))}
      </Select>
      {rarities.length > 1 && (
        <Select
          label={t("cards.rarity")}
          value={choice.rarity}
          isActive={choice.rarity !== ""}
          onChange={(event) => onChange({ rarity: event.target.value })}
        >
          <option value="">{t("games.anyOf", { name: t("cards.rarity") })}</option>
          {rarities.map((rarity) => (
            <option key={rarity} value={rarity}>
              {rarityLabel(game, rarity)}
            </option>
          ))}
        </Select>
      )}
      {game?.traits
        .map((trait) => ({ trait, values: valuesOf(trait) }))
        .filter(({ values }) => values.length > 1)
        .map(({ trait, values }) => (
          <Select
            key={trait}
            label={t(`traits.${trait}`)}
            value={choice.traits[trait] ?? ""}
            isActive={Boolean(choice.traits[trait])}
            onChange={(event) =>
              onChange({ traits: { ...choice.traits, [trait]: event.target.value } })
            }
          >
            <option value="">{t("games.anyOf", { name: t(`traits.${trait}`) })}</option>
            {values.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </Select>
        ))}
    </FilterBar>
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
    <li className="flex items-start gap-3 px-4 py-2">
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
        <p className="text-sm wrap-anywhere">
          {card.card_id ? (
            <Link
              href={`/cards/${card.card_id}`}
              className="font-medium text-action hover:underline"
            >
              <bdi>{card.name}</bdi>
            </Link>
          ) : (
            <bdi className="font-medium">{card.name}</bdi>
          )}{" "}
          <bdi>{card.number}</bdi>
          {card.copies > 1 && <span className="text-muted"> × {card.copies}</span>}
        </p>
        <p className="text-xs text-muted">
          <bdi>{[card.rarity, ...(traits ?? [])].filter(Boolean).join(" · ")}</bdi>
        </p>
        {card.printings.length > 1 && (
          <details className="text-sm">
            <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
              {t("printings", { count: card.printings.length })}
            </summary>
            <ul className="grid gap-2 pb-2">
              {card.printings.map((printing) => (
                <li key={printing.url + printing.finish} className="flex justify-between gap-4">
                  <a
                    href={printing.url}
                    target="_blank"
                    rel="noreferrer"
                    className="min-w-0 wrap-anywhere text-action hover:underline"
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
        {price && <bdi className="block text-sm font-medium">{price}</bdi>}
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
            className="inline-flex min-h-control items-center gap-1 text-sm font-medium text-action hover:underline"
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
