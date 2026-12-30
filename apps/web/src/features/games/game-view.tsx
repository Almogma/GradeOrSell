"use client";

import { useQuery } from "@tanstack/react-query";
import { Library } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Empty } from "@/components/ui/empty";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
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
  const game = games.data?.find((item) => item.slug === slug);
  if (error || !game || !found.data)
    return (
      <>
        <PageHeader
          crumbs={[{ href: "/cards", label: t("collection") }]}
          title={<bdi>{game?.name ?? slug}</bdi>}
        />
        {error ? (
          <LoadError error={error} />
        ) : games.data && !game ? (
          <p>{t("unknown")}</p>
        ) : (
          <Skeleton className="h-96" />
        )}
      </>
    );
  const hasCards = found.data.copies > 0;
  return (
    <GameColor game={game}>
      <PageHeader
        crumbs={[{ href: "/cards", label: t("collection") }]}
        title={
          <span className="flex items-center gap-3">
            <GameMark game={game} />
            <bdi className="min-w-0 wrap-anywhere">{game.name}</bdi>
          </span>
        }
        actions={
          <>
            {hasCards && (
              <ButtonLink href={toAddress({ ...noFilters, game: slug })} variant="secondary">
                {t("allCards")}
              </ButtonLink>
            )}
            <ButtonLink href={`/cards/new?game=${slug}`}>{t("add")}</ButtonLink>
          </>
        }
      />
      {hasCards ? (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
          <PortfolioSummary portfolio={found.data} part={{ game: slug }} />
          {sets.data ? <Sets game={slug} sets={sets.data} /> : <Skeleton className="h-64" />}
          <Composition portfolio={found.data} dimensions={["by_rarity", "by_set", "by_kind"]} />
        </div>
      ) : (
        <Empty icon={Library} title={t("empty")} />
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
    <Panel
      title={t("sets", { count: sets.length })}
      actions={
        <Select
          label={t("order")}
          value={order}
          onChange={(event) => setOrder(event.target.value as SetOrder)}
        >
          {setOrders.map((name) => (
            <option key={name} value={name}>
              {t(`order_${name}`)}
            </option>
          ))}
        </Select>
      }
    >
      <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3 3xl:grid-cols-4">
        {(isOpen ? ordered : ordered.slice(0, FEW)).map((set) => (
          <SetTile key={`${set.language} ${set.code} ${set.name}`} game={game} set={set} />
        ))}
      </ul>
      {ordered.length > FEW && !isOpen && (
        <Button variant="secondary" className="mt-3" onClick={() => setOpen(true)}>
          {t("showSets", { count: ordered.length })}
        </Button>
      )}
      {sets.some(({ cards }) => cards === null) && (
        <p className="mt-3 text-xs text-muted">{t("noList")}</p>
      )}
    </Panel>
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
        className="grid h-full content-between gap-2.5 rounded-lg border border-line p-3 transition-colors hover:border-control hover:bg-raised"
      >
        <span>
          <bdi className="block text-sm font-medium wrap-anywhere">{set.name}</bdi>
          <span className="text-xs text-muted">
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
