"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useLanguageName } from "@/features/cards/describe";
import { noFilters, toAddress } from "@/features/cards/filters";
import { gameList, portfolio } from "@/features/cards/queries";
import { Composition } from "@/features/portfolio/composition";
import { PortfolioSummary } from "@/features/portfolio/summary";
import type { OwnedSet } from "@/lib/api/client";
import { setAddress } from "./addresses";
import { GameColor, GameMark } from "./game";
import { Progress } from "./progress";
import { ownedSets } from "./queries";
import { orderSets, setOrders, type SetOrder } from "./set-order";

const FEW = 12;

/** Everything about one game: what it is worth, and how far each set is. */
export function GameView({ slug }: { slug: string }) {
  const t = useTranslations("games");
  const games = useQuery(gameList);
  const found = useQuery(portfolio({ game: slug }));
  const sets = useQuery(ownedSets(slug));
  const error = games.error ?? found.error ?? sets.error;
  if (error) return <ErrorNotice error={error} />;
  if (!games.data || !found.data) return <Skeleton className="h-96" />;
  const game = games.data.find((item) => item.slug === slug);
  if (!game) return <p>{t("unknown")}</p>;
  const hasCards = found.data.copies > 0;
  return (
    <GameColor game={game}>
      <div className="mb-8 flex flex-wrap items-center gap-4 border-s-4 border-game ps-4">
        <GameMark game={game} />
        <h1 className="label-type min-w-0 grow basis-56 text-3xl break-words">
          <bdi>{game.name}</bdi>
        </h1>
        <div className="flex flex-wrap gap-3">
          {hasCards && (
            <ButtonLink href={toAddress({ ...noFilters, game: slug })} variant="secondary">
              {t("allCards")}
            </ButtonLink>
          )}
          <ButtonLink href={`/cards/new?game=${slug}`}>{t("add")}</ButtonLink>
        </div>
      </div>
      {hasCards ? (
        <>
          <PortfolioSummary portfolio={found.data} game={slug} />
          {sets.data ? <Sets game={slug} sets={sets.data} /> : <Skeleton className="h-64" />}
          <Composition portfolio={found.data} dimensions={["by_rarity", "by_set", "by_kind"]} />
        </>
      ) : (
        <p className="text-muted">{t("empty")}</p>
      )}
    </GameColor>
  );
}

function Sets({ game, sets }: { game: string; sets: OwnedSet[] }) {
  const t = useTranslations("games");
  const [order, setOrder] = useState<SetOrder>("newest");
  const [isOpen, setOpen] = useState(false);
  const ordered = orderSets(sets, order);
  if (sets.length === 0) return null;
  return (
    <section aria-labelledby="sets-title" className="mb-8">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <h2 id="sets-title" className="label-type text-2xl">
          {t("sets", { count: sets.length })}
        </h2>
        <SelectField
          label={t("order")}
          value={order}
          onChange={(event) => setOrder(event.target.value as SetOrder)}
        >
          {setOrders.map((name) => (
            <option key={name} value={name}>
              {t(`order_${name}`)}
            </option>
          ))}
        </SelectField>
      </div>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {(isOpen ? ordered : ordered.slice(0, FEW)).map((set) => (
          <SetTile key={`${set.language} ${set.code} ${set.name}`} game={game} set={set} />
        ))}
      </ul>
      {ordered.length > FEW && !isOpen && (
        <Button variant="secondary" className="mt-4" onClick={() => setOpen(true)}>
          {t("showSets", { count: ordered.length })}
        </Button>
      )}
      {sets.some(({ cards }) => cards === null) && (
        <p className="mt-4 text-sm text-muted">{t("noList")}</p>
      )}
    </section>
  );
}

function SetTile({ game, set }: { game: string; set: OwnedSet }) {
  const t = useTranslations("games");
  const format = useFormatter();
  const language = useLanguageName();
  // Without a list of its cards, the page of the set is the cards that are here.
  const href =
    set.cards === null
      ? toAddress({ ...noFilters, game, set: set.name })
      : setAddress(game, set.language, set.name);
  return (
    <li>
      <Link
        href={href}
        className="grid h-full content-between gap-3 rounded-xl border border-line bg-surface p-4 hover:border-control"
      >
        <span>
          <bdi className="block font-semibold break-words">{set.name}</bdi>
          <span className="text-sm text-muted">
            {[
              language(set.language),
              set.released_on &&
                format.dateTime(new Date(set.released_on), {
                  year: "numeric",
                  month: "short",
                  timeZone: "UTC",
                }),
              t("copies", { count: set.copies }),
            ]
              .filter(Boolean)
              .join(" · ")}
          </span>
        </span>
        <Progress have={set.have} cards={set.cards} />
      </Link>
    </li>
  );
}
