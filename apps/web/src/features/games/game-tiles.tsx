"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useMoney } from "@/features/cards/describe";
import type { Portfolio } from "@/lib/api/client";
import { gameAddress } from "./addresses";
import { GameMark, useGame } from "./game";

/** One tile for each game that has cards here, and its own page behind it. */
export function GameTiles({ portfolio }: { portfolio: Portfolio }) {
  const t = useTranslations("games");
  const games = portfolio.by_game.filter(({ key }) => key !== null);
  if (games.length === 0) return null;
  return (
    <section aria-labelledby="games-title" className="mb-10">
      <h2 id="games-title" className="label-type mb-4 text-2xl">
        {t("yours")}
      </h2>
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {games.map((part) => (
          <Tile key={part.key} part={part} currency={portfolio.currency} />
        ))}
      </ul>
    </section>
  );
}

function Tile({ part, currency }: { part: Portfolio["by_game"][number]; currency: string }) {
  const t = useTranslations("games");
  const money = useMoney();
  const game = useGame(part.key ?? "");
  return (
    <li>
      <Link
        href={gameAddress(part.key ?? "")}
        className="flex h-full items-center gap-4 rounded-xl border border-line bg-surface p-4 hover:border-control"
      >
        <GameMark game={game} />
        <span className="min-w-0 flex-1">
          <bdi className="block font-semibold break-words">{part.name}</bdi>
          <span className="text-sm text-muted">{t("copies", { count: part.copies })}</span>
        </span>
        {part.priced > 0 && <bdi className="font-semibold">{money(part.amount, currency)}</bdi>}
      </Link>
    </li>
  );
}
